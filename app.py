"""Serveur web : python app.py, puis http://localhost:8000"""
import json
import sys
import threading
import webbrowser
from contextlib import asynccontextmanager
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agents.assistant import repondre_stream
from agents.config import CORRECTIONS_MAX, MODELES, MODELES_SECOURS, QUESTION_MAX, TOURS_MAX, TOURS_SPECIALISTE_MAX
from agents.specialistes import SPECIALISTES
from evaluation.commun import DOSSIER, RESULTATS, lire
from evaluation.synthese import donnees_graphiques, tous_les_tableaux
from outils.base_sql import SCHEMA, executer_select
from rag.config import CHUNK_OVERLAP, CHUNK_SIZE, CORPUS_DIR, ROOT, TOP_K
from rag.embeddings import get_model
from rag.indexing import index_stats
from rag.parsing import extract_raw_text
from rag.pipeline import ensure_index, prepare_corpus

ADRESSE = "http://localhost:8000"
corpus: dict = {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Au démarrage : corpus, index vectoriel et modèle d'embedding."""
    corpus["documents"], corpus["parsed"], corpus["chunks"] = prepare_corpus()
    ensure_index(corpus["chunks"])
    get_model()
    print(f"Application prête : {ADRESSE}", flush=True)
    if "--navigateur" in sys.argv:
        threading.Timer(1, webbrowser.open, [ADRESSE]).start()
    yield


app = FastAPI(title="Arnaquoscope", lifespan=lifespan)


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=QUESTION_MAX)
    architecture: Literal["multi", "unique", "classique"] = "multi"
    discussion: str = Field(min_length=1, max_length=64)


@app.post("/api/question")
def poser_question(corps: Question) -> StreamingResponse:
    """Diffuse les étapes puis la réponse, un objet JSON par ligne."""

    def evenements():
        try:
            for evenement in repondre_stream(corps.question.strip(), corps.architecture, corps.discussion):
                yield json.dumps(evenement, ensure_ascii=False) + "\n"
        except Exception as erreur:  # dernier filet : l'interface reçoit toujours une réponse
            print(f"Erreur inattendue : {erreur!r}")
            yield json.dumps({"type": "erreur", "message": "Erreur interne. Consultez la console du serveur."}) + "\n"

    return StreamingResponse(evenements(), media_type="application/x-ndjson")


@app.get("/api/base")
def lire_base() -> dict:
    """Contenu des trois tables, lu par la même connexion en lecture seule que l'agent SQL."""
    tables = {}
    for table in ("types_arnaque", "affaires", "condamnations"):
        colonnes, lignes = executer_select(f"SELECT * FROM {table}")
        tables[table] = {"colonnes": colonnes, "lignes": lignes}
    return {"schema": SCHEMA, "tables": tables}


@app.get("/api/architecture")
def lire_architecture() -> dict:
    """Lue dans le code lui-même : la page « Projet » ne peut pas être en retard sur le système."""
    return {
        "agents": [
            {"nom": agent.nom, "outil": agent.outil.name, "description": agent.description}
            for agent in SPECIALISTES.values()
        ],
        "modeles": {f"LLM {role}": modele for role, modele in MODELES.items()}
        | {f"Backup {role}": modele for role, modele in MODELES_SECOURS.items()},
        "limites": {
            "Orchestrator : tours maximum": TOURS_MAX,
            "Specialized Agent : tours maximum": TOURS_SPECIALISTE_MAX,
            "Reflection : corrections maximum": CORRECTIONS_MAX,
        },
    }


@app.get("/api/resultats")
def lire_resultats() -> dict:
    comparaison = lire(RESULTATS / "comparaison.json", [])
    if len({r["id"] for r in comparaison if "pertinence" in r}) < len(lire(DOSSIER / "questions.json")):
        comparaison = []  # évaluation en cours : une moyenne partielle serait trompeuse
    return {
        "tests": lire(RESULTATS / "tests_fonctionnels.json", []),
        "graphiques": donnees_graphiques(comparaison) if comparaison else None,
        "tableaux": list(tous_les_tableaux(comparaison).values()) if comparaison else [],
    }


@app.get("/rapport/rapport.pdf")
def lire_rapport() -> FileResponse:
    rapport = ROOT / "rapport" / "rapport.pdf"
    if not rapport.exists():
        raise HTTPException(404, "Rapport non compilé")
    return FileResponse(rapport, media_type="application/pdf")


@app.get("/api/corpus")
def get_corpus() -> dict:
    return {
        "settings": {
            "chunk_size": CHUNK_SIZE,
            "chunk_overlap": CHUNK_OVERLAP,
            "top_k": TOP_K,
            "modeles": MODELES,
        },
        "index": index_stats(),
        "documents": [
            {
                "file": document.file,
                "title": document.title,
                "publisher": document.publisher,
                "license": document.license,
                "url": document.url,
                "pages": document.pages,
                "size_kb": document.size_kb,
                "chunks": sum(chunk.file == document.file for chunk in corpus["chunks"]),
            }
            for document in corpus["documents"]
        ],
    }


@app.get("/api/text/{file}/{page}")
def get_page_text(file: str, page: int) -> dict:
    document = next((item for item in corpus["documents"] if item.file == file), None)
    if document is None or not 1 <= page <= document.pages:
        raise HTTPException(404, "Page introuvable")
    return {
        "raw": extract_raw_text(document.pdf[page - 1]),
        "clean": [
            {"section": paragraph.section, "text": paragraph.text}
            for paragraph in corpus["parsed"][file]
            if paragraph.page == page
        ],
    }


@app.get("/api/chunks/{file}")
def get_chunks(file: str) -> list[dict]:
    return [
        {"text": chunk.text, "metadata": chunk.metadata()}
        for chunk in corpus["chunks"]
        if chunk.file == file
    ]


@app.get("/")
def home() -> FileResponse:
    return FileResponse(ROOT / "web" / "index.html")


app.mount("/corpus", StaticFiles(directory=CORPUS_DIR), name="corpus")
app.mount("/web", StaticFiles(directory=ROOT / "web"), name="web")

if __name__ == "__main__":
    # Cliquer dans une console Windows bloque tout programme qui y écrit : on n'affiche que les alertes.
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
