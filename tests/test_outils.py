"""Tests des outils, sans LLM ni Internet : python -m pytest"""
import sqlite3

import pytest

from base_sql.creer_base import creer_base
from outils.analyse import analyser_lien, analyser_message, rendement_annuel
from outils.base_sql import executer_select, interroger_base


@pytest.fixture(autouse=True, scope="module")
def base():
    creer_base()


def test_jointure_filtre_et_agregation():
    _, lignes = executer_select("""
        SELECT a.nom, COUNT(*), SUM(c.peine_mois) / 12.0
        FROM affaires a JOIN condamnations c ON c.affaire_id = a.id
        WHERE a.nom = 'OneCoin' GROUP BY a.id""")
    assert lignes == [("OneCoin", 2, 30.0)]


@pytest.mark.parametrize("requete", [
    "DELETE FROM affaires",
    "UPDATE affaires SET victimes = 0",
    "INSERT INTO types_arnaque VALUES (9, 'x', 'x')",
    "DROP TABLE condamnations",
    "ATTACH DATABASE 'autre.db' AS autre",
    "PRAGMA table_info(affaires)",
    "SELECT 1; DELETE FROM affaires",
])
def test_lecture_seule(requete):
    with pytest.raises(sqlite3.Error):
        executer_select(requete)
    assert executer_select("SELECT COUNT(*) FROM affaires")[1] == [(9,)]


def test_requete_trop_longue_interrompue():
    infinie = "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n) SELECT COUNT(*) FROM n"
    with pytest.raises(sqlite3.OperationalError, match="interrupted"):
        executer_select(infinie)


def test_resultat_vide():
    assert interroger_base.invoke({"requete_sql": "SELECT * FROM affaires WHERE nom = 'Inconnue'"}) == []


def test_cles_etrangeres_coherentes():
    _, orphelines = executer_select("""
        SELECT c.id FROM condamnations c LEFT JOIN affaires a ON a.id = c.affaire_id WHERE a.id IS NULL""")
    assert orphelines == []


@pytest.mark.parametrize("lien, suspect", [
    ("http://laposte-colis.info/suivi", True),
    ("https://www.laposte.fr/suivi", False),
    ("https://bit.ly/abc", True),
    ("http://192.168.1.5/login", True),
    ("https://www.wikipedia.org", False),
])
def test_analyse_des_liens(lien, suspect):
    assert bool(analyser_lien(lien)) is suspect


def test_rendement_de_ponzi():
    # 50 % en 90 jours, composé sur un an : 1,5 ** (365 / 90) - 1, soit environ 418 %.
    assert rendement_annuel("Un intérêt de 50 % en 90 jours") == pytest.approx(418, abs=1)
    assert rendement_annuel("Bonjour, à demain") is None


def test_score_des_messages():
    piege = "URGENT : compte bloqué. Donnez votre code confidentiel sur http://paypal-verif.com"
    assert "niveau élevé" in analyser_message.invoke({"message": piege})[0].contenu
    normal = "Salut, on se retrouve à 18 h devant la gare ?"
    assert "0/100, niveau faible" in analyser_message.invoke({"message": normal})[0].contenu
