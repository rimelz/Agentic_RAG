"""Outil SQL : exécute les requêtes écrites par le LLM, en lecture seule."""
import sqlite3
import time

from langchain_core.tools import tool

from base_sql.creer_base import BASE, DOSSIER, creer_base

from .preuve import Preuve

LIGNES_MAX = 30
DUREE_MAX = 3  # secondes
SCHEMA = (DOSSIER / "schema.sql").read_text(encoding="utf-8")

ACTIONS_AUTORISEES = {
    sqlite3.SQLITE_SELECT,     # l'instruction SELECT elle-même
    sqlite3.SQLITE_READ,       # la lecture d'une colonne
    sqlite3.SQLITE_FUNCTION,   # COUNT, SUM, ROUND...
    sqlite3.SQLITE_RECURSIVE,  # WITH RECURSIVE
}


def autoriser(action: int, *_) -> int:
    """SQLite appelle cette fonction pour chaque action d'une requête, avant de l'exécuter."""
    return sqlite3.SQLITE_OK if action in ACTIONS_AUTORISEES else sqlite3.SQLITE_DENY


def ouvrir_lecture_seule() -> sqlite3.Connection:
    """Deux protections : le fichier est ouvert en mode ro et seules les lectures sont admises."""
    if not BASE.exists():
        creer_base()
    connexion = sqlite3.connect(f"{BASE.as_uri()}?mode=ro", uri=True)
    connexion.set_authorizer(autoriser)
    limite = time.monotonic() + DUREE_MAX
    # Appelée toutes les 10 000 instructions : une valeur vraie interrompt la requête.
    connexion.set_progress_handler(lambda: time.monotonic() > limite, 10_000)
    return connexion


def executer_select(requete_sql: str) -> tuple[list[str], list[tuple]]:
    connexion = ouvrir_lecture_seule()
    try:
        curseur = connexion.execute(requete_sql)
        colonnes = [colonne[0] for colonne in curseur.description or []]
        return colonnes, curseur.fetchmany(LIGNES_MAX)
    finally:
        connexion.close()


@tool(
    description=f"""Interroge une base SQLite de 9 grandes fraudes financières et de 19 condamnations.
À utiliser pour les montants, le nombre de victimes, les peines, les comptages, les totaux, les moyennes et les classements.

{SCHEMA}
Valeurs de types_arnaque.nom : 'Système de Ponzi classique', 'Système de Ponzi en cryptomonnaie', 'Fraude crypto hors Ponzi'.
Valeurs de affaires.nom : 'Charles Ponzi', 'Bernard Madoff', 'Stanford Financial', 'Petters Group', 'ZeekRewards', 'OneCoin', 'BitConnect', 'FTX', 'Terraform Labs'.
Écris une seule requête SELECT SQLite. Joins les tables par leurs clés étrangères. Une peine en années vaut peine_mois / 12.0. Un milliard vaut 1000 dans montant_millions_usd."""
)
def interroger_base(requete_sql: str) -> list[Preuve]:
    colonnes, lignes = executer_select(requete_sql)
    if not lignes or all(valeur is None for ligne in lignes for valeur in ligne):
        return []
    tableau = [" | ".join(colonnes)]
    tableau += [" | ".join(str(valeur) for valeur in ligne) for ligne in lignes]
    return [Preuve("sql", "Base SQL des fraudes", requete_sql.strip(), "\n".join(tableau))]
