"""Outils partagés par les tests fonctionnels et la comparaison."""
import json
import re
import time
from pathlib import Path

import agents.llm
from agents.assistant import repondre
from rag.pipeline import ensure_index, prepare_corpus
from rag.retrieval import retrieve

DOSSIER = Path(__file__).parent
RESULTATS = DOSSIER / "resultats"


def preparer() -> None:
    """À appeler avant une évaluation, jamais depuis l'application."""
    # Groq limite à 100 appels par jour, trop peu pour l'évaluation : tout passe par Aqua.
    agents.llm.SECOURS_SEUL = True
    # Aqua limite à 10 appels par minute. Cette attente n'est pas comptée dans les temps mesurés.
    agents.llm.ATTENTE_QUOTA_MAX = 600
    ensure_index(prepare_corpus()[2])
    retrieve("préchauffage")  # charge le modèle d'embedding avant de mesurer les temps


def lire(chemin: Path, defaut=None):
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else defaut


def ecrire(chemin: Path, contenu) -> None:
    chemin.parent.mkdir(exist_ok=True)
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=1), encoding="utf-8")


def repondre_ou_echouer(question: str, **options) -> dict:
    """Pose une question. En cas de panne du fournisseur, la question est reposée, trois fois au plus."""
    for _ in range(3):
        resultat = repondre(question, **options)
        if resultat["type"] != "erreur":
            return resultat
        print(f"Nouvel essai : {resultat['message']}", flush=True)
        time.sleep(30)
    raise RuntimeError(f"{question} : {resultat['message']}")


def fait_present(motif: str, reponse: str) -> bool:
    """Cherche un fait attendu, sans tenir compte des citations, du gras et des espaces insécables."""
    texte = re.sub(r"\s*\[\d+\]|\*", "", reponse)
    texte = re.sub(r"[\u00a0\u202f\u2009]", " ", texte)
    return re.search(motif, texte, re.IGNORECASE) is not None
