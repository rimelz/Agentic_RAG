"""Étape 5 : indexation et stockage dans Chroma."""
from functools import lru_cache

import chromadb

from .chunking import Chunk
from .config import COLLECTION, EMBEDDING_MODEL, INDEX_DIR


@lru_cache(maxsize=1)
def get_client() -> chromadb.ClientAPI:
    return chromadb.PersistentClient(
        path=str(INDEX_DIR), settings=chromadb.Settings(anonymized_telemetry=False)
    )


def build_index(chunks: list[Chunk], vectors: list[list[float]]) -> None:
    """Recrée la collection : chaque ingestion repart d'un index propre."""
    client = get_client()
    if COLLECTION in [collection.name for collection in client.list_collections()]:
        client.delete_collection(COLLECTION)
    collection = client.create_collection(
        COLLECTION, embedding_function=None, configuration={"hnsw": {"space": "cosine"}}
    )
    collection.add(
        ids=[chunk.chunk_id for chunk in chunks],
        documents=[chunk.text for chunk in chunks],
        metadatas=[chunk.metadata() for chunk in chunks],
        embeddings=vectors,
    )


def get_collection() -> chromadb.Collection:
    return get_client().get_collection(COLLECTION, embedding_function=None)


def index_stats() -> dict:
    """Valeurs lues dans l'index enregistré sur le disque."""
    collection = get_collection()
    sample = collection.get(limit=1, include=["embeddings"])
    vectors = collection.get(include=["metadatas"])["metadatas"]
    per_document: dict[str, int] = {}
    for metadata in vectors:
        per_document[metadata["title"]] = per_document.get(metadata["title"], 0) + 1
    return {
        "store": f"Chroma {chromadb.__version__}",
        "collection": collection.name,
        "index_type": "HNSW",
        "space": collection.configuration["hnsw"]["space"],
        "vectors": collection.count(),
        "dimension": len(sample["embeddings"][0]),
        "model": EMBEDDING_MODEL,
        "per_document": per_document,
        "sample_id": sample["ids"][0],
        "sample_vector": [round(float(value), 4) for value in sample["embeddings"][0][:8]],
    }
