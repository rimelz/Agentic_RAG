"""Graphe LangGraph commun aux deux architectures.

    guardrails -> agent -> (outils ou agents spécialisés) -> agent -> reflection -> fin

En agent unique, l'agent appelle directement les trois outils. En multi-agent, il devient
un orchestrateur et délègue à des agents spécialisés. Le reste du graphe est identique,
ce qui rend la comparaison des deux architectures équitable.
"""
from datetime import date
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.runtime import Runtime
from langgraph.types import Send
from pydantic import BaseModel, Field

from outils.base_sql import interroger_base
from outils.documents import rechercher_documents
from outils.web import rechercher_web

from .config import CORRECTIONS_MAX, MESSAGES_MEMOIRE, TOURS_MAX
from .consignes import CONVERSATION, HORS_PERIMETRE, INFORMATION_ABSENTE, PRINCIPAL, REFUS, RELECTEUR
from .guardrails import CITATION, controler_question, nettoyer_reponse, normaliser_citations, numeros_cites
from .llm import appeler_llm
from .specialistes import SPECIALISTES, executer_outil, executer_specialiste
from .suivi import Suivi

OUTILS = {
    "documents": rechercher_documents,
    "sql": interroger_base,
    "web": rechercher_web,
}
SOURCES = tuple(OUTILS)
memoire = InMemorySaver()  # partagée : on peut changer d'architecture au milieu d'une discussion


def empiler(ancien: list, nouveau: list | None) -> list:
    """Ajoute des messages au travail en cours. None l'efface, au début de chaque question."""
    return [] if nouveau is None else ancien + nouveau


class Etat(TypedDict):
    question: str
    historique: Annotated[list[AnyMessage], add_messages]  # mémoire : questions et réponses finales
    travail: Annotated[list[AnyMessage], empiler]          # appels et observations de la question en cours
    tours: int
    corrections: int
    reponse: str
    statut: str     # "en_cours", "repondu", "information_absente", "hors_perimetre", "conversation", "bloque"
    verifiee: bool  # vrai si le relecteur a accepté la réponse


class Relecture(BaseModel):
    """Verdict du relecteur."""
    valide: bool = Field(description="Vrai si la réponse peut être envoyée")
    critique: str = Field(description="Correction ou recherche à faire, vide si la réponse est valide")


def outil_delegation(nom: str) -> dict:
    """Décrit un agent spécialisé comme un outil : déléguer revient à l'appeler avec une mission."""
    return {
        "type": "function",
        "function": {
            "name": nom,
            "description": SPECIALISTES[nom].description,
            "parameters": {
                "type": "object",
                "properties": {"mission": {"type": "string", "description": "Mission complète et autonome, en français courant"}},
                "required": ["mission"],
            },
        },
    }


# --- Nœuds communs -----------------------------------------------------------------------

def noeud_guardrails(etat: Etat, runtime: Runtime[Suivi]) -> dict:
    """Remet à zéro l'état de travail et contrôle la question."""
    depart = {"travail": None, "tours": 0, "corrections": 0, "reponse": "", "statut": "en_cours", "verifiee": False}
    motif = controler_question(etat["question"], runtime.context)
    if motif:
        runtime.context.noter("Guardrails", "Question bloquée", motif)
        return depart | {"statut": "bloque", "reponse": motif}
    runtime.context.noter("Guardrails", "Question acceptée")
    return depart


def noeud_reflection(etat: Etat, runtime: Runtime[Suivi]) -> dict:
    """Reflection : vérifie la réponse et la renvoie à l'agent avec une critique si besoin."""
    suivi, reponse = runtime.context, etat["reponse"]
    cites = numeros_cites(reponse)
    inconnus = sorted(n for n in cites if n > len(suivi.sources) or n < 1)

    # Contrôles sans LLM d'abord : ils sont gratuits et certains.
    if etat["statut"] == "information_absente":
        recherches = sum(isinstance(message, ToolMessage) for message in etat["travail"])
        if recherches >= 2 or etat["corrections"] >= CORRECTIONS_MAX:
            return {"verifiee": True}
        critique = "Une seule recherche ne suffit pas. Reformule la demande ou essaie une autre source."
    elif inconnus:
        critique = f"Les citations {inconnus} n'existent pas. Utilise uniquement les numéros des résultats."
    elif not cites:
        critique = "La réponse ne cite aucune source. Appuie chaque information sur un résultat de recherche."
    else:
        # Toutes les sources trouvées, pas seulement les citées : un numéro erroné peut ainsi être corrigé.
        sources = "\n\n".join(
            f"[{source['numero']}] {source['titre']} ({source['detail']})\n{source['contenu']}"
            for source in suivi.sources_citees(set(range(1, len(suivi.sources) + 1)))
        )
        contexte = "\n".join(f"- {m.content}" for m in etat["historique"][-3:-1])
        verdict = appeler_llm(
            "reflection",
            [
                SystemMessage(RELECTEUR),
                HumanMessage(
                    f"Discussion précédente :\n{contexte or '(aucune)'}\n\nQuestion : {etat['question']}\n\n"
                    f"Réponse à relire :\n{reponse}\n\nSources trouvées :\n{sources}"
                ),
            ],
            suivi,
            schema=Relecture,
        )
        if verdict.valide:
            suivi.noter("Reflection", "Réponse validée")
            return {"verifiee": True}
        critique = verdict.critique

    suivi.noter("Reflection", "Correction demandée", critique)
    if etat["corrections"] >= CORRECTIONS_MAX:
        return {"verifiee": False}
    message = HumanMessage(f"Un relecteur a refusé ta réponse : {critique}\nCorrige-la ou complète tes recherches.")
    return {
        "travail": [AIMessage(reponse), message],
        "corrections": etat["corrections"] + 1,
        "reponse": "",
        "statut": "en_cours",
    }


def noeud_fin(etat: Etat, runtime: Runtime[Suivi]) -> dict:
    """Prépare la réponse finale et l'enregistre dans la mémoire."""
    statut, reponse = etat["statut"], etat["reponse"]
    if statut in ("information_absente", "hors_perimetre"):
        reponse = REFUS[statut.upper()]
    elif statut in ("en_cours", "repondu"):
        statut, reponse = "repondu", nettoyer_reponse(reponse, len(runtime.context.sources))
    # Les numéros de sources changent à chaque question : ils ne sont pas gardés en mémoire.
    return {"statut": statut, "reponse": reponse, "historique": [AIMessage(CITATION.sub("", reponse))]}


# --- Nœuds propres à l'architecture ------------------------------------------------------

def creer_noeud_agent(nom: str, moyens: str, outils: list):
    """Crée le nœud de décision : agent unique ou orchestrateur."""

    def noeud_agent(etat: Etat, runtime: Runtime[Suivi]) -> dict:
        suivi, tour = runtime.context, etat["tours"] + 1
        consigne = PRINCIPAL.format(
            date=date.today().strftime("%d/%m/%Y"), moyens=moyens,
            hors=HORS_PERIMETRE, absente=INFORMATION_ABSENTE, conversation=CONVERSATION,
        )
        messages = [SystemMessage(consigne), *etat["historique"][-MESSAGES_MEMOIRE:], *etat["travail"]]
        if tour < TOURS_MAX:
            decision = appeler_llm("main", messages, suivi, outils)
        else:
            messages.append(HumanMessage("Limite de recherches atteinte. Réponds avec les résultats déjà obtenus."))
            decision = appeler_llm("main", messages, suivi)

        if decision.tool_calls:
            noms = [appel["name"] for appel in decision.tool_calls]
            choisis = ", ".join(SPECIALISTES[n].nom if n in SPECIALISTES else n for n in noms)
            suivi.noter(nom, "Choisit ses recherches", choisis)
            return {"travail": [decision], "tours": tour}

        texte = normaliser_citations(str(decision.content)).strip()
        statut = "en_cours"
        if HORS_PERIMETRE in texte:
            statut = "hors_perimetre"
        elif INFORMATION_ABSENTE in texte or not texte:
            statut, texte = "information_absente", INFORMATION_ABSENTE
        elif texte.startswith(CONVERSATION):
            statut, texte = "conversation", texte.removeprefix(CONVERSATION).lstrip(" :\n")
        suivi.noter(nom, "Rédige une réponse", statut.replace("_", " ") if statut != "en_cours" else "")
        return {"reponse": texte, "statut": statut, "tours": tour}

    return noeud_agent


def creer_noeud_outil(outil):
    """Agent unique : le nœud exécute directement l'outil."""

    def noeud_outil(appel: dict, runtime: Runtime[Suivi]) -> dict:
        return {"travail": [executer_outil(outil, appel, "Single Agent", runtime.context)]}

    return noeud_outil


def creer_noeud_specialiste(cle: str):
    """Multi-agent : le nœud confie la mission à un agent spécialisé."""

    def noeud_specialiste(appel: dict, runtime: Runtime[Suivi]) -> dict:
        mission = appel["args"].get("mission", "")
        runtime.context.noter("Orchestrator", f"Délègue à {SPECIALISTES[cle].nom}", mission)
        compte_rendu = executer_specialiste(SPECIALISTES[cle], mission, runtime.context)
        return {"travail": [ToolMessage(compte_rendu, tool_call_id=appel["id"])]}

    return noeud_specialiste


# --- Aiguillages -------------------------------------------------------------------------

def apres_guardrails(etat: Etat) -> str:
    return "fin" if etat["statut"] == "bloque" else "agent"


def apres_agent(etat: Etat) -> str | list[Send]:
    """Envoie chaque appel vers son nœud, sinon passe à la relecture."""
    if etat["statut"] in ("hors_perimetre", "conversation"):
        return "fin"
    if etat["reponse"]:
        return "reflection"
    return [Send(appel["name"], appel) for appel in etat["travail"][-1].tool_calls]


def apres_reflection(etat: Etat) -> str:
    """Le relecteur efface la réponse quand il la refuse : l'agent doit alors la refaire."""
    return "fin" if etat["reponse"] else "agent"


# --- Construction ------------------------------------------------------------------------

def construire_graphe(architecture: str = "multi", sources: tuple[str, ...] = SOURCES):
    """Assemble le graphe. `sources` permet de se limiter aux documents pendant l'évaluation."""
    if architecture == "multi":
        noms = [f"agent_{source}" for source in sources]
        if set(sources) == set(SOURCES):
            noms.append("agent_analyste")
        noeuds = {nom: creer_noeud_specialiste(nom) for nom in noms}
        agent = creer_noeud_agent("Orchestrator", "l'agent spécialisé", [outil_delegation(nom) for nom in noms])
    else:
        outils = [OUTILS[source] for source in sources]
        noeuds = {outil.name: creer_noeud_outil(outil) for outil in outils}
        agent = creer_noeud_agent("Single Agent", "l'outil", outils)

    graphe = StateGraph(Etat, context_schema=Suivi)
    graphe.add_node("guardrails", noeud_guardrails)
    graphe.add_node("agent", agent)
    graphe.add_node("reflection", noeud_reflection)
    graphe.add_node("fin", noeud_fin)
    for nom, noeud in noeuds.items():
        graphe.add_node(nom, noeud)
        graphe.add_edge(nom, "agent")

    graphe.add_edge(START, "guardrails")
    graphe.add_conditional_edges("guardrails", apres_guardrails, ["agent", "fin"])
    graphe.add_conditional_edges("agent", apres_agent, [*noeuds, "reflection", "fin"])
    graphe.add_conditional_edges("reflection", apres_reflection, ["agent", "fin"])
    graphe.add_edge("fin", END)
    return graphe.compile(checkpointer=memoire)
