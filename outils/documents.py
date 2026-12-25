"""Outil Documents : le retriever du projet RAG précédent, exposé comme outil LangChain."""
from langchain_core.tools import tool

from rag.augmentation import format_pages
from rag.retrieval import retrieve

from .preuve import Preuve


@tool
def rechercher_documents(requete: str) -> list[Preuve]:
    """Recherche sémantique dans 5 PDF en français : Charles Ponzi, Bernard Madoff, OneCoin,
    hameçonnage (phishing) et fraude au faux conseiller bancaire. Donne le récit des affaires,
    leur mécanisme et les conseils aux victimes.

    Args:
        requete: une question ou des mots-clés en français, sur un seul sujet à la fois.
    """
    return [
        Preuve(
            type="document",
            titre=chunk["title"],
            detail=f"{format_pages(chunk)}, {chunk['section']}",
            contenu=chunk["text"],
            lien=f"/corpus/{chunk['file']}#page={chunk['page_start']}",
        )
        for chunk in retrieve(requete)
    ]
