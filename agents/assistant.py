"""Façade du système : une question entre, des étapes puis une réponse sortent."""
from collections.abc import Iterator
from functools import lru_cache
from uuid import uuid4

from langchain_core.messages import HumanMessage
from langgraph.errors import GraphRecursionError

from rag.pipeline import repondre_classique

from .config import ETAPES_GRAPHE_MAX
from .guardrails import numeros_cites
from .graphe import SOURCES, construire_graphe
from .llm import ErreurLLM
from .suivi import Suivi

graphe_compile = lru_cache(construire_graphe)  # chaque graphe n'est compilé qu'une fois


def executer_graphe(question: str, architecture: str, discussion: str, sources: tuple, suivi: Suivi) -> Iterator[dict]:
    """Exécute le graphe et émet les étapes au fur et à mesure. Renvoie l'état final."""
    graphe = graphe_compile(architecture, sources)
    reglages = {
        "configurable": {"thread_id": discussion},  # identifie la mémoire de la discussion
        "recursion_limit": ETAPES_GRAPHE_MAX,
        "max_concurrency": 1,  # agents l'un après l'autre : le quota gratuit est limité par minute
    }
    entree = {"question": question, "historique": [HumanMessage(question)]}
    envoyees = 0
    for _ in graphe.stream(entree, reglages, context=suivi, stream_mode="updates"):
        yield from ({"type": "etape", **etape} for etape in suivi.etapes[envoyees:])
        envoyees = len(suivi.etapes)
    return graphe.get_state(reglages).values


def repondre_stream(
    question: str, architecture: str = "multi", discussion: str | None = None, sources: tuple = SOURCES
) -> Iterator[dict]:
    """Architecture : "multi", "unique" ou "classique" (le RAG du projet précédent)."""
    suivi = Suivi()
    try:
        if architecture == "classique":
            etat = repondre_classique(question, suivi)
            yield from ({"type": "etape", **etape} for etape in suivi.etapes)
        else:
            etat = yield from executer_graphe(question, architecture, discussion or str(uuid4()), sources, suivi)
    except ErreurLLM as erreur:
        yield {"type": "erreur", "message": str(erreur), "mesures": suivi.mesures()}
        return
    except GraphRecursionError:
        yield {"type": "erreur", "message": "La question demande trop d'étapes. Simplifiez-la.", "mesures": suivi.mesures()}
        return
    yield {
        "type": "fin",
        "reponse": etat["reponse"],
        "statut": etat["statut"],
        "verifiee": etat["verifiee"],
        "sources": suivi.sources_citees(numeros_cites(etat["reponse"])),
        "mesures": suivi.mesures(),
    }


def repondre(question: str, **options) -> dict:
    """Version non diffusée, pour les tests et l'évaluation."""
    evenements = list(repondre_stream(question, **options))
    return {**evenements[-1], "question": question, "etapes": [e for e in evenements if e["type"] == "etape"]}
