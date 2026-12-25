"""RAG classique : ingestion, puis une recherche et une génération par question."""
import sys

from langchain_core.messages import HumanMessage, SystemMessage

from agents.guardrails import normaliser_citations
from agents.llm import appeler_llm
from agents.suivi import Suivi
from outils.documents import rechercher_documents

from .augmentation import NO_ANSWER, build_prompt
from .chunking import Chunk, chunk_corpus
from .embeddings import embed_chunks
from .indexing import build_index, index_stats
from .loading import SourceDocument, load_documents
from .parsing import Paragraph, parse_corpus

REFUS = "Le corpus ne contient pas d'information suffisante pour répondre à cette question."


def prepare_corpus() -> tuple[list[SourceDocument], dict[str, list[Paragraph]], list[Chunk]]:
    documents = load_documents()
    parsed = parse_corpus(documents)
    return documents, parsed, chunk_corpus(documents, parsed)


def ingest(chunks: list[Chunk]) -> None:
    build_index(chunks, embed_chunks(chunks))


def ensure_index(chunks: list[Chunk]) -> None:
    """Construit l'index s'il est absent ou s'il ne correspond plus au corpus."""
    try:
        ready = index_stats()["vectors"] == len(chunks)
    except Exception:  # la collection n'existe pas encore
        ready = False
    if not ready:
        print("Construction de l'index…", file=sys.stderr)  # stdout est réservé au protocole MCP
        ingest(chunks)


def repondre_classique(question: str, suivi: Suivi) -> dict:
    """Le système du projet précédent : toujours une seule recherche et un seul appel au LLM."""
    preuves = rechercher_documents.invoke({"requete": question})
    suivi.noter("Classic RAG", "Recherche dans les documents", f"{len(preuves)} chunks")
    system, user = build_prompt(question, suivi.citer(preuves))
    reponse = appeler_llm("main", [SystemMessage(system), HumanMessage(user)], suivi)
    texte = normaliser_citations(str(reponse.content)).strip()
    if NO_ANSWER in texte or not texte:
        return {"reponse": REFUS, "statut": "information_absente", "verifiee": False}
    # Aucune relecture ici : verifiee reste faux.
    return {"reponse": texte, "statut": "repondu", "verifiee": False}
