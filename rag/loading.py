"""Étape 1 : chargement des fichiers du corpus."""
import json
from dataclasses import dataclass

import pymupdf

from .config import CORPUS_DIR


@dataclass
class SourceDocument:
    file: str
    title: str
    publisher: str
    license: str
    url: str
    pages: int
    size_kb: int
    pdf: pymupdf.Document


def load_documents() -> list[SourceDocument]:
    """Ouvre chaque PDF déclaré dans corpus/sources.json."""
    entries = json.loads((CORPUS_DIR / "sources.json").read_text(encoding="utf-8"))
    documents = []
    for entry in entries:
        path = CORPUS_DIR / entry["file"]
        pdf = pymupdf.open(path)
        documents.append(
            SourceDocument(
                file=entry["file"],
                title=entry["title"],
                publisher=entry["publisher"],
                license=entry["license"],
                url=entry["url"],
                pages=len(pdf),
                size_kb=round(path.stat().st_size / 1024),
                pdf=pdf,
            )
        )
    return documents
