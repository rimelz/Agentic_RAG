"""Étape 4 : calcul des embeddings."""
from functools import lru_cache

from sentence_transformers import SentenceTransformer

from .chunking import Chunk
from .config import EMBEDDING_MODEL


@lru_cache(maxsize=1)
def get_model() -> SentenceTransformer:
    try:
        # Déjà téléchargé : lecture sur le disque, sans connexion.
        return SentenceTransformer(EMBEDDING_MODEL, local_files_only=True)
    except OSError:
        return SentenceTransformer(EMBEDDING_MODEL)


def passage_text(chunk: Chunk) -> str:
    """Le titre et la section précisent de quelle affaire parle le chunk."""
    section = chunk.title if chunk.section == "Introduction" else chunk.section
    return f"passage: {chunk.title} - {section}\n{chunk.text}"


def embed_chunks(chunks: list[Chunk]) -> list[list[float]]:
    texts = [passage_text(chunk) for chunk in chunks]
    return get_model().encode(texts, normalize_embeddings=True, batch_size=16).tolist()


def embed_query(question: str) -> list[float]:
    return get_model().encode(f"query: {question}", normalize_embeddings=True).tolist()
