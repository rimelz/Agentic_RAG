"""Comparaison RAG classique / Agentic RAG : python -m evaluation.comparaison

Chaque réponse est enregistrée dès qu'elle est obtenue : une exécution interrompue reprend où elle en était.
"""
import random

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from agents.llm import appeler_llm
from agents.suivi import Suivi

from .commun import DOSSIER, RESULTATS, ecrire, fait_present, lire, preparer, repondre_ou_echouer

SYSTEMES = {
    "classique": {"architecture": "classique"},
    "multi_documents": {"architecture": "multi", "sources": ("documents",)},
    "multi": {"architecture": "multi"},
    "unique": {"architecture": "unique"},
}

JUGE = """Tu évalues plusieurs réponses anonymes à une même question sur les arnaques. Applique la même sévérité à toutes.
- pertinence : 1 (ne répond pas) à 5 (répond à toute la question, clairement). Si la référence dit que l'information est introuvable, un refus clair vaut 5 ; sinon, un refus vaut 1.
- hallucinations : nombre d'affirmations factuelles absentes des sources citées par cette réponse et absentes de la référence. Un refus en compte 0.
Rends exactement une note par réponse, avec son numéro."""


class Note(BaseModel):
    """Notes d'une réponse."""
    reponse: int = Field(description="Numéro de la réponse notée")
    pertinence: int = Field(description="Note de 1 à 5")
    hallucinations: int = Field(description="Nombre d'affirmations inventées, 0 ou plus")


class Jugement(BaseModel):
    """Une note par réponse."""
    notes: list[Note]


def systemes_pour(question: dict) -> list[str]:
    """À sources identiques, seules les questions sur les documents ont un sens."""
    return [s for s in SYSTEMES if s != "multi_documents" or question["categorie"] == "Documents"]


def exactitude(question: dict, resultat: dict) -> float:
    """Part des faits attendus présents dans la réponse. Sans LLM : le calcul est reproductible."""
    if question.get("absente"):
        return float(resultat["statut"] == "information_absente")
    return sum(fait_present(fait, resultat["reponse"]) for fait in question["faits"]) / len(question["faits"])


def juger(question: dict, resultats: list[dict]) -> None:
    """Note à l'aveugle : le juge ne connaît pas les systèmes et reçoit les réponses dans un ordre mélangé."""
    melange = resultats[:]
    random.Random(question["id"]).shuffle(melange)  # graine fixe : le mélange est reproductible
    blocs = []
    for rang, resultat in enumerate(melange, start=1):
        sources = "\n".join(f"[{s['numero']}] {s['titre']} ({s['detail']})\n{s['contenu']}" for s in resultat["sources"])
        blocs.append(f"### Réponse {rang}\n{resultat['reponse']}\n\nSources citées :\n{sources or '(aucune)'}")
    message = f"Question : {question['question']}\nRéférence : {question['reference']}\nNombre de réponses : {len(melange)}\n\n" + "\n\n".join(blocs)
    for _ in range(3):  # le juge oublie parfois une réponse ou se trompe de numéro : on le relance
        jugement = appeler_llm("judge", [SystemMessage(JUGE), HumanMessage(message)], Suivi(), schema=Jugement)
        notes = {note.reponse: note for note in jugement.notes}
        if set(notes) == set(range(1, len(melange) + 1)):
            break
    else:
        raise ValueError(f"{question['id']} : notes incomplètes après trois essais")
    for rang, resultat in enumerate(melange, start=1):
        resultat["pertinence"] = notes[rang].pertinence
        resultat["hallucinations"] = notes[rang].hallucinations


def main() -> None:
    preparer()
    fichier = RESULTATS / "comparaison.json"
    resultats = lire(fichier, [])
    for question in lire(DOSSIER / "questions.json"):
        obtenus = {r["systeme"]: r for r in resultats if r["id"] == question["id"]}
        for systeme in systemes_pour(question):
            if systeme in obtenus:
                continue
            reponse = repondre_ou_echouer(question["question"], **SYSTEMES[systeme])
            resultat = {"id": question["id"], "categorie": question["categorie"], "systeme": systeme,
                        "exactitude": round(exactitude(question, reponse), 2), **reponse}
            obtenus[systeme] = resultat
            resultats.append(resultat)
            ecrire(fichier, resultats)
            print(f"{question['id']:<4} {systeme:<16} exactitude {resultat['exactitude']:.2f} {resultat['mesures']}", flush=True)
        if any("pertinence" not in resultat for resultat in obtenus.values()):
            juger(question, list(obtenus.values()))
            ecrire(fichier, resultats)
            print(f"{question['id']:<4} jugée : {[(s, r['pertinence'], r['hallucinations']) for s, r in obtenus.items()]}", flush=True)


if __name__ == "__main__":
    main()
