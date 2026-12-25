"""Agents spécialisés : chacun possède un seul outil et sa propre boucle de décision."""
from dataclasses import dataclass
from datetime import date

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool

from outils.analyse import analyser_message
from outils.base_sql import interroger_base
from outils.documents import rechercher_documents
from outils.web import rechercher_web

from .config import TOURS_SPECIALISTE_MAX
from .consignes import SPECIALISTE
from .guardrails import filtrer_preuves, normaliser_citations
from .llm import appeler_llm
from .suivi import Suivi

AUCUN_RESULTAT = "AUCUN RÉSULTAT. Reformule la demande ou change de source."


@dataclass(frozen=True)
class Specialiste:
    nom: str          # nom affiché dans la trace
    role: str
    outil: BaseTool
    description: str  # lue par l'orchestrateur pour choisir à qui déléguer
    conseil: str = ""


SPECIALISTES = {
    "agent_documents": Specialiste(
        nom="Documents Agent",
        role="l'agent Documents",
        outil=rechercher_documents,
        description="Cherche dans 5 PDF : Charles Ponzi, Bernard Madoff, OneCoin, hameçonnage, faux conseiller "
        "bancaire. Pour le récit d'une affaire, son mécanisme et les conseils aux victimes.",
        conseil="- Fais une recherche par sujet si la mission en contient plusieurs.",
    ),
    "agent_sql": Specialiste(
        nom="SQL Agent",
        role="l'agent SQL, expert de SQLite",
        outil=interroger_base,
        description="Interroge une base de 9 fraudes (Ponzi, Madoff, Stanford, Petters, ZeekRewards, OneCoin, "
        "BitConnect, FTX, Terraform) et de leurs condamnations. Pour les montants, le nombre de victimes, les "
        "peines, les totaux, les moyennes et les classements.",
        conseil="- Sélectionne aussi les noms et les unités utiles pour comprendre le résultat. "
        "Les montants sont en millions de dollars : 65000 signifie 65 milliards.",
    ),
    "agent_web": Specialiste(
        nom="Web Agent",
        role="l'agent Web",
        outil=rechercher_web,
        description="Cherche sur le Web. Pour l'actualité, les faits récents et les arnaques absentes des documents "
        "et de la base SQL.",
        conseil="- Lis tous les résultats avant de répondre : le chiffre exact n'est pas toujours dans le premier.\n"
        "- Si une valeur a changé avec le temps, donne la plus récente, puis l'ancienne avec sa date.\n"
        "- Précise la date des faits quand elle est connue et préfère les sites officiels et la presse.",
    ),
    "agent_analyste": Specialiste(
        nom="Analyst Agent",
        role="l'agent Analyste, spécialiste des messages frauduleux",
        outil=analyser_message,
        description="Évalue le risque d'un message suspect (SMS, courriel, offre) copié par l'utilisateur. "
        "Recopie le message entier dans la mission. Il renvoie un score sur 100 et les signaux repérés, à donner dans la réponse. À compléter par l'agent Documents pour les conseils.",
        conseil="- Transmets à l'outil le texte exact du message, puis explique le score et chaque signal.",
    ),
}


def executer_outil(outil: BaseTool, appel: dict, acteur: str, suivi: Suivi) -> ToolMessage:
    """Exécute un outil. Une erreur devient une observation que le LLM peut lire et corriger."""
    suivi.noter(acteur, f"Appelle {outil.name}", " ; ".join(str(v) for v in appel["args"].values()))
    try:
        preuves = filtrer_preuves(outil.invoke(appel["args"]))
        observation = suivi.citer(preuves) or AUCUN_RESULTAT
        resume = f"{len(preuves)} résultat(s)" if preuves else "Aucun résultat"
        suivi.noter(acteur, resume, " ; ".join(dict.fromkeys(preuve.titre for preuve in preuves)))
    except Exception as erreur:  # l'outil peut échouer de mille façons : réseau, SQL, arguments
        observation = f"ERREUR : {erreur}. Corrige la demande ou change de source."
        suivi.noter(acteur, "Erreur", str(erreur))
    return ToolMessage(observation, tool_call_id=appel["id"])


def executer_specialiste(specialiste: Specialiste, mission: str, suivi: Suivi) -> str:
    """Boucle d'un agent spécialisé : décider, agir, observer, puis rendre compte."""
    consigne = SPECIALISTE.format(
        role=specialiste.role, conseil=specialiste.conseil, date=date.today().strftime("%d/%m/%Y")
    )
    messages = [SystemMessage(consigne), HumanMessage(mission)]
    for tour in range(1, TOURS_SPECIALISTE_MAX + 1):
        if tour == TOURS_SPECIALISTE_MAX:
            messages.append(HumanMessage("Rends maintenant ton compte rendu, sans nouvel appel d'outil."))
            reponse = appeler_llm("specialist", messages, suivi)
        else:
            # Au premier tour, l'outil est obligatoire : l'agent ne répond jamais de mémoire.
            choix = "required" if tour == 1 else "auto"
            reponse = appeler_llm("specialist", messages, suivi, [specialiste.outil], choix)
        if not reponse.tool_calls:
            break
        messages.append(reponse)
        for appel in reponse.tool_calls:
            messages.append(executer_outil(specialiste.outil, appel, specialiste.nom, suivi))
    compte_rendu = normaliser_citations(str(reponse.content))
    suivi.noter(specialiste.nom, "Rend compte", compte_rendu)
    return compte_rendu or AUCUN_RESULTAT
