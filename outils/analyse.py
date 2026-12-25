"""Outil Analyse : repère les signaux d'arnaque dans un message reçu par l'utilisateur.

Les règles sont déterministes : le même message donne toujours le même score, et chaque
point du score s'explique par un signal nommé.
"""
import re
from urllib.parse import urlparse

from langchain_core.tools import tool

from .preuve import Preuve

# Domaine officiel des organismes les plus imités.
MARQUES = {
    "ameli": "ameli.fr", "impots": "impots.gouv.fr", "laposte": "laposte.fr",
    "chronopost": "chronopost.fr", "antai": "antai.gouv.fr", "paypal": "paypal.com",
    "netflix": "netflix.com", "amazon": "amazon.fr", "edf": "edf.fr",
}
RACCOURCISSEURS = {"bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "rb.gy"}

# (signal, points, expression recherchée dans le message en minuscules)
REGLES = [
    ("Pression ou urgence", 20,
     r"urgent|immédiat|dernier rappel|sous \d+ ?h|dans les \d+ ?h|suspendu|bloqué|expire"),
    ("Demande d'informations secrètes", 30,
     r"mot de passe|code (?:de |reçu|sms|confidentiel|secret)|identifiant|numéro de carte|cryptogramme|\brib\b"),
    ("Validation demandée au nom de la banque", 30,
     r"(?:valide[rz]?|confirme[rz]?).{0,60}(?:application|appli|opération|virement)"),
    ("Paiement difficile à annuler", 20,
     r"carte cadeau|pcs|western union|mandat cash|bitcoin|\busdt\b|cryptomonnaie"),
    ("Gain garanti ou sans risque", 30,
     r"garanti|sans (?:aucun )?risque|argent facile|doublez"),
    ("Recrutement rémunéré", 20,
     r"parrain|recrute[rz]|invite[rz]? (?:vos|des|tes) (?:amis|proches)"),
]
LIEN = re.compile(r"(?:https?://|www\.)[^\s<>\"')]+", re.IGNORECASE)
RENDEMENT = re.compile(
    r"(\d+(?:[.,]\d+)?) ?%(?: \w+){0,3}? (?:par|en|chaque|/) ?(\d+)? ?(jour|semaine|mois)", re.IGNORECASE
)
JOURS = {"jour": 1, "semaine": 7, "mois": 30}


def analyser_lien(lien: str) -> str | None:
    """Renvoie la raison pour laquelle un lien est suspect, sinon None."""
    domaine = urlparse(lien if "://" in lien else f"http://{lien}").netloc.lower().split(":")[0]
    if domaine in RACCOURCISSEURS:
        return f"{domaine} masque la vraie adresse"
    if re.fullmatch(r"[\d.]+", domaine):
        return f"{domaine} est une adresse IP, pas un nom de site"
    for marque, officiel in MARQUES.items():
        if marque in domaine and domaine != officiel and not domaine.endswith(f".{officiel}"):
            return f"{domaine} imite {officiel}"
    return None


def rendement_annuel(message: str) -> float | None:
    """Convertit une promesse comme « 50 % en 90 jours » en rendement annuel composé, en %."""
    promesse = RENDEMENT.search(message)
    if not promesse:
        return None
    taux = float(promesse[1].replace(",", ".")) / 100
    duree = int(promesse[2] or 1) * JOURS[promesse[3].lower()]
    if duree == 0:
        return None
    # Au-delà de 1 000 000 %, la valeur exacte n'apporte plus rien.
    return min(((1 + min(taux, 10)) ** min(365 / duree, 365) - 1) * 100, 1_000_000)


@tool
def analyser_message(message: str) -> list[Preuve]:
    """Calcule un score de risque sur 100 pour un message suspect et liste les signaux trouvés :
    liens trompeurs, urgence, demande de codes, promesse de rendement.

    Args:
        message: le texte exact du message reçu, sans le reformuler.
    """
    signaux = [(nom, points) for nom, points, motif in REGLES if re.search(motif, message.lower())]
    for lien in LIEN.findall(message):
        raison = analyser_lien(lien)
        if raison:
            signaux.append((f"Lien trompeur : {raison}", 40))
    rendement = rendement_annuel(message)
    if rendement and rendement > 20:
        signaux.append((f"Rendement irréaliste : environ {rendement:,.0f} % par an".replace(",", " "), 40))

    score = min(100, sum(points for _, points in signaux))
    niveau = "élevé" if score >= 60 else "moyen" if score >= 30 else "faible"
    lignes = [f"Score de risque : {score}/100, niveau {niveau}"]
    lignes += [f"- {nom} (+{points})" for nom, points in signaux] or ["- Aucun signal connu détecté"]
    return [Preuve("analyse", "Analyse du message", f"risque {niveau}, {score}/100", "\n".join(lignes))]
