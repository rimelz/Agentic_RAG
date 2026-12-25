"""Format commun à tous les outils : chaque information trouvée est une preuve citable."""
from dataclasses import dataclass


@dataclass
class Preuve:
    type: str     # "document", "sql", "web" ou "analyse"
    titre: str
    detail: str   # page et section, requête SQL ou nom de domaine
    contenu: str
    lien: str = ""
