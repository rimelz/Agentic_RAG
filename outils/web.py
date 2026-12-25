"""Outil Web : recherche DuckDuckGo, sans clé d'API."""
from urllib.parse import urlparse

from ddgs import DDGS
from ddgs.exceptions import DDGSException
from langchain_core.tools import tool

from .preuve import Preuve

RESULTATS_MAX = 5


@tool
def rechercher_web(requete: str) -> list[Preuve]:
    """Recherche sur le Web. À utiliser pour l'actualité, les faits récents et les arnaques absentes
    des documents et de la base SQL.

    Args:
        requete: mots-clés précis, avec l'année si la question porte sur un fait récent.
    """
    try:
        resultats = DDGS(timeout=10).text(requete, region="fr-fr", max_results=RESULTATS_MAX)
    except DDGSException as erreur:
        # La bibliothèque lève aussi une exception quand il n'y a simplement aucun résultat.
        if "no results" in str(erreur).lower():
            return []
        raise
    return [
        Preuve("web", page["title"], urlparse(page["href"]).netloc, page["body"], page["href"])
        for page in resultats
    ]
