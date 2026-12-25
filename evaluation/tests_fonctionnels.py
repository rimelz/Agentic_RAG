"""Tests fonctionnels avec les vrais modèles : python -m evaluation.tests_fonctionnels"""
import outils.web


from .commun import DOSSIER, RESULTATS, ecrire, fait_present, lire, preparer, repondre_ou_echouer


class WebEnPanne:
    """Remplace DDGS pour simuler une coupure du service de recherche."""

    def __init__(self, **_):
        raise ConnectionError("service de recherche indisponible")


def executer(test: dict) -> dict:
    """Joue un scénario et renvoie la réponse avec la liste des écarts constatés."""
    moteur = outils.web.DDGS
    if test.get("panne_web"):
        outils.web.DDGS = WebEnPanne
    try:
        discussion = f"test-{test['id']}"
        if "avant" in test:
            repondre_ou_echouer(test["avant"], discussion=discussion)
        resultat = repondre_ou_echouer(test["question"], discussion=discussion)
    finally:
        outils.web.DDGS = moteur

    acteurs = {etape["acteur"] for etape in resultat["etapes"]}
    actions = {etape["action"] for etape in resultat["etapes"]}
    ecarts = [f"{acteur} absent" for acteur in test["acteurs"] if acteur not in acteurs]
    if test["statut"] and resultat["statut"] != test["statut"]:
        ecarts.append(f"statut {resultat['statut']}")
    if "etape" in test and test["etape"] not in actions:
        ecarts.append(f"étape {test['etape']} absente")
    ecarts += [f"fait manquant : {fait}" for fait in test["attendu"] if not fait_present(fait, resultat["reponse"])]
    return {"id": test["id"], "cas": test["cas"], "reussi": not ecarts, "ecarts": ecarts, **resultat}


def main() -> None:
    preparer()
    fichier = RESULTATS / "tests_fonctionnels.json"
    resultats = lire(fichier, [])
    faits = {resultat["id"] for resultat in resultats}
    for test in lire(DOSSIER / "tests_fonctionnels.json"):
        if test["id"] not in faits:
            resultat = executer(test)
            resultats.append(resultat)
            resultats.sort(key=lambda r: int(r["id"][1:]))
            ecrire(fichier, resultats)
            print(f"{test['id']:<4} {'OK   ' if resultat['reussi'] else 'ÉCHEC'} {test['cas']} {resultat['ecarts'] or ''}", flush=True)
    print(f"{sum(r['reussi'] for r in resultats)}/{len(resultats)} tests réussis")


if __name__ == "__main__":
    main()
