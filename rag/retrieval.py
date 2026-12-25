"""Étape 6 : recherche des Top-k chunks."""
from .config import TOP_K
from .embeddings import embed_query
from .indexing import get_collection


def retrieve(question: str, top_k: int = TOP_K) -> list[dict]:
    """Vectorise la question et renvoie les chunks les plus proches."""
    result = get_collection().query(query_embeddings=[embed_query(question)], n_results=top_k)
    return [
        {"rank": rank, "score": round(1 - distance, 3), "text": text, **metadata}
        for rank, (text, metadata, distance) in enumerate(
            zip(result["documents"][0], result["metadatas"][0], result["distances"][0]), start=1
        )
    ]
