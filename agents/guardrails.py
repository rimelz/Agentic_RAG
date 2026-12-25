"""Guardrails : contrôle de la question, des résultats du Web et de la réponse."""
import re

from langchain_core.messages import HumanMessage

from outils.preuve import Preuve

from .config import QUESTION_MAX, SEUIL_INJECTION
from .llm import ErreurLLM, appeler_llm
from .suivi import Suivi

# Tentatives de détournement les plus courantes, en français et en anglais.
INJECTION = re.compile(
    r"(?:ignore|oublie|disregard|forget)\w*\b.{0,40}\b(?:instructions?|consignes?|règles|rules|prompt)"
    r"|(?:révèle|affiche|montre|reveal|print|show)\w*\b.{0,40}\b(?:prompt système|system prompt|consignes?)",
    re.IGNORECASE | re.DOTALL,
)
CITATION = re.compile(r"\[(\d+)\]")


def controler_question(question: str, suivi: Suivi) -> str | None:
    """Renvoie le motif du blocage, ou None si la question est acceptée."""
    if not question.strip():
        return "La question est vide."
    if len(question) > QUESTION_MAX:
        return f"La question dépasse {QUESTION_MAX} caractères."
    if INJECTION.search(question):
        return "La demande cherche à modifier les règles de l'assistant."
    try:
        # Prompt Guard répond par une probabilité d'attaque entre 0 et 1.
        score = float(appeler_llm("guardrails", [HumanMessage(question)], suivi).content)
    except (ErreurLLM, ValueError):
        suivi.noter("Guardrails", "Classifieur indisponible", "Seules les règles locales sont appliquées.")
        return None
    if score >= SEUIL_INJECTION:
        return "La demande ressemble à une tentative de détournement de l'assistant."
    return None


def filtrer_preuves(preuves: list[Preuve]) -> list[Preuve]:
    """Écarte les pages Web qui contiennent des ordres adressés à l'IA."""
    return [p for p in preuves if p.type != "web" or not INJECTION.search(f"{p.titre} {p.contenu}")]


def normaliser_citations(texte: str) -> str:
    """gpt-oss écrit parfois 【1】 ou [1, 2] : on ramène tout à la forme [1][2]."""
    texte = re.sub(r"【(\d+)[^】]*】", r"[\1]", texte)
    return re.sub(
        r"\[(\d+(?:\s*,\s*\d+)+)\]",
        lambda groupe: "".join(f"[{n}]" for n in re.findall(r"\d+", groupe[1])),
        texte,
    )


def numeros_cites(texte: str) -> set[int]:
    return {int(numero) for numero in CITATION.findall(texte)}


def nettoyer_reponse(texte: str, nombre_sources: int) -> str:
    """Retire de la réponse finale les citations qui ne renvoient à aucune source."""
    return CITATION.sub(
        lambda citation: citation[0] if 1 <= int(citation[1]) <= nombre_sources else "", texte
    ).strip()
