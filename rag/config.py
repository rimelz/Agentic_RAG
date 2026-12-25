"""Paramètres du RAG documentaire (repris du projet précédent)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = ROOT / "corpus"
INDEX_DIR = ROOT / "index"
COLLECTION = "arnaques"

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
TOP_K = 5
