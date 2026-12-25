"""Crée et alimente la base SQLite : python -m base_sql.creer_base"""
import sqlite3
from pathlib import Path

DOSSIER = Path(__file__).parent
BASE = DOSSIER / "arnaques.db"


def creer_base() -> dict[str, int]:
    """Reconstruit la base à partir des deux scripts SQL et compte les lignes par table."""
    BASE.unlink(missing_ok=True)
    connexion = sqlite3.connect(BASE)
    # SQLite ne contrôle les clés étrangères que si on le lui demande.
    connexion.execute("PRAGMA foreign_keys = ON")
    for script in ("schema.sql", "donnees.sql"):
        connexion.executescript((DOSSIER / script).read_text(encoding="utf-8"))
    connexion.commit()
    comptes = {
        table: connexion.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("types_arnaque", "affaires", "condamnations")
    }
    connexion.close()
    return comptes


if __name__ == "__main__":
    for table, nombre in creer_base().items():
        print(f"{table:<15} {nombre:>3} lignes")
