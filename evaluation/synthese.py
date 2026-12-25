"""Tableaux et graphiques à partir des résultats : python -m evaluation.synthese"""
from statistics import mean

import matplotlib

matplotlib.use("Agg")  # écrit des images sans ouvrir de fenêtre
import matplotlib.pyplot as plt

from rag.config import ROOT

from .commun import RESULTATS, lire

IMAGES = ROOT / "docs"
NOMS = {"classique": "Classic RAG", "multi_documents": "Multi-Agent, documents seuls",
        "unique": "Single Agent", "multi": "Multi-Agent"}
COULEURS = {"classique": "#c98500", "unique": "#6d4aa8", "multi": "#0b8a6f", "multi_documents": "#0b8a6f"}
CATEGORIES = ["Documents", "SQL", "Web", "Combinée"]
SYSTEMES = ["classique", "unique", "multi"]
ENCRE, GRIS = "#191919", "#666666"

# (titre, valeur d'une réponse, format affiché)
MESURES = [
    ("Exactitude (%)", lambda r: 100 * r["exactitude"], "{:.0f}"),
    ("Pertinence (sur 5)", lambda r: r["pertinence"], "{:.1f}"),
    ("Hallucinations par réponse", lambda r: r["hallucinations"], "{:.2f}"),
    ("Temps moyen (s)", lambda r: r["mesures"]["duree"], "{:.1f}"),
    ("Tokens en entrée", lambda r: r["mesures"]["tokens_entree"], "{:.0f}"),
    ("Tokens en sortie", lambda r: r["mesures"]["tokens_sortie"], "{:.0f}"),
    ("Appels au LLM", lambda r: r["mesures"]["appels_llm"], "{:.1f}"),
]


# (titre, valeur d'une réponse, nombre de décimales)
COUTS = [
    ("Temps (s)", lambda r: r["mesures"]["duree"], 1),
    ("Tokens", lambda r: r["mesures"]["tokens_entree"] + r["mesures"]["tokens_sortie"], 0),
    ("Appels au LLM", lambda r: r["mesures"]["appels_llm"], 1),
]


def moyenne(resultats: list[dict], systeme: str, valeur, categorie: str | None = None) -> float:
    return mean(valeur(r) for r in resultats
                if r["systeme"] == systeme and categorie in (None, r["categorie"]))


def tableau(resultats: list[dict], systemes: list[str], categorie: str | None = None) -> list[list[str]]:
    lignes = [["Mesure (moyenne par question)", *(NOMS[s] for s in systemes)]]
    for titre, valeur, forme in MESURES:
        lignes.append([titre, *(forme.format(moyenne(resultats, s, valeur, categorie)).replace(".", ",") for s in systemes)])
    return lignes


def tableau_questions(resultats: list[dict]) -> list[list[str]]:
    """Exactitude de chaque question : montre où un système gagne ou perd."""
    notes = {(r["id"], r["systeme"]): f"{100 * r['exactitude']:.0f} %" for r in resultats}
    questions = sorted({(r["id"], r["categorie"]) for r in resultats}, key=lambda q: int(q[0][1:]))
    return [["Question", "Type", *(NOMS[s] for s in SYSTEMES)]] + [
        [numero, categorie, *(notes[numero, s] for s in SYSTEMES)] for numero, categorie in questions
    ]


def tableau_tests(tests: list[dict]) -> list[list[str]]:
    """Résultat de chaque test fonctionnel, avec les agents réellement utilisés."""
    lignes = [["Test", "Cas", "Agents sollicités", "Résultat"]]
    for test in tests:
        agents = dict.fromkeys(e["acteur"].removesuffix(" Agent") for e in test["etapes"] if e["acteur"].endswith(" Agent"))
        lignes.append([test["id"], test["cas"], ", ".join(agents) or "aucun", "Réussi" if test["reussi"] else "Échec"])
    return lignes


def en_markdown(lignes: list[list[str]]) -> str:
    entete, *corps = ["| " + " | ".join(ligne) + " |" for ligne in lignes]
    return "\n".join([entete, "|" + "---|" * len(lignes[0]), *corps])


def en_latex(lignes: list[list[str]], colonnes: str | None = None) -> str:
    entete, *corps = [" & ".join(ligne).replace("%", r"\%") + r" \\" for ligne in lignes]
    colonnes = colonnes or "l" + "r" * (len(lignes[0]) - 1)
    return "\n".join([rf"\begin{{tabular}}{{{colonnes}}}", r"\toprule", entete, r"\midrule", *corps, r"\bottomrule", r"\end{tabular}"])


def epurer(axe, titre: str) -> None:
    axe.set_title(titre, loc="left", fontsize=11, color=ENCRE, fontweight="bold")
    axe.spines[["top", "right", "left"]].set_visible(False)
    axe.spines["bottom"].set_color("#cccccc")
    axe.set_yticks([])
    axe.tick_params(axis="x", length=0, labelcolor=ENCRE)


def graphique_exactitude(resultats: list[dict]) -> None:
    figure, axe = plt.subplots(figsize=(8, 3.6))
    largeur = 0.26
    for rang, systeme in enumerate(SYSTEMES):
        valeurs = [100 * moyenne(resultats, systeme, lambda r: r["exactitude"], c) for c in CATEGORIES]
        positions = [x + (rang - 1) * (largeur + 0.02) for x in range(len(CATEGORIES))]
        barres = axe.bar(positions, valeurs, largeur, color=COULEURS[systeme], label=NOMS[systeme])
        axe.bar_label(barres, fmt="%.0f", padding=2, fontsize=9, color=GRIS)
    epurer(axe, "Exactitude par type de question (%)")
    axe.set_xticks(range(len(CATEGORIES)), CATEGORIES)
    axe.set_ylim(0, 112)
    axe.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    figure.savefig(IMAGES / "exactitude.png", dpi=200, bbox_inches="tight")
    plt.close(figure)


def graphique_cout(resultats: list[dict]) -> None:
    """Un cadre par mesure : les unités diffèrent, un axe commun serait trompeur."""
    figure, axes = plt.subplots(1, 3, figsize=(9, 3))
    for axe, (titre, valeur, decimales) in zip(axes, COUTS):
        valeurs = [moyenne(resultats, s, valeur) for s in SYSTEMES]
        barres = axe.bar(range(3), valeurs, 0.6, color=[COULEURS[s] for s in SYSTEMES])
        axe.bar_label(barres, fmt=f"%.{decimales}f", padding=2, fontsize=9, color=GRIS)
        epurer(axe, titre)
        axe.set_xticks(range(3), ["Classic\nRAG", "Single\nAgent", "Multi-\nAgent"])
        axe.margins(y=0.15)
    figure.tight_layout()
    figure.savefig(IMAGES / "cout.png", dpi=200, bbox_inches="tight")
    plt.close(figure)


def tous_les_tableaux(resultats: list[dict]) -> dict[str, tuple[str, list[list[str]]]]:
    return {
        "sources_identiques": ("Sources identiques (documents)", tableau(resultats, ["classique", "multi_documents"], "Documents")),
        "toutes_sources": ("Toutes les sources", tableau(resultats, ["classique", "unique", "multi"])),
        "par_question": ("Exactitude par question", tableau_questions(resultats)),
    }


def donnees_graphiques(resultats: list[dict]) -> dict:
    """Mêmes valeurs que les images du rapport, pour la page « Projet » de l'interface."""
    return {
        "exactitude": {
            categorie: {s: 100 * moyenne(resultats, s, lambda r: r["exactitude"], categorie) for s in SYSTEMES}
            for categorie in CATEGORIES
        },
        "cout": [
            (titre, {s: round(moyenne(resultats, s, valeur), decimales) for s in SYSTEMES}, decimales)
            for titre, valeur, decimales in COUTS
        ],
    }


def main() -> None:
    resultats = lire(RESULTATS / "comparaison.json", [])
    tableaux = tous_les_tableaux(resultats)
    for nom, (_, lignes) in tableaux.items():
        (ROOT / "rapport" / f"{nom}.tex").write_text(en_latex(lignes), encoding="utf-8")
    tests = tableau_tests(lire(RESULTATS / "tests_fonctionnels.json", []))
    (ROOT / "rapport" / "tests.tex").write_text(en_latex(tests, "llll"), encoding="utf-8")
    texte = "\n\n".join(f"## {titre}\n\n{en_markdown(lignes)}" for titre, lignes in tableaux.values())
    (RESULTATS / "tableaux.md").write_text(texte + "\n", encoding="utf-8")
    graphique_exactitude(resultats)
    graphique_cout(resultats)
    print(texte)


if __name__ == "__main__":
    main()
