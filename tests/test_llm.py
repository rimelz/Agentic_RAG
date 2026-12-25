"""Tests de l'accès aux modèles : quota, fournisseur de secours et erreurs, sans appeler l'API."""
import groq
import httpx
import openai
import pytest
from langchain_core.messages import AIMessage

from agents import llm
from agents.suivi import Suivi


class FauxModele:
    """Renvoie ou lève, dans l'ordre, les éléments de `scenario`."""

    def __init__(self, scenario):
        self.scenario = scenario

    def invoke(self, _):
        element = self.scenario.pop(0)
        if isinstance(element, Exception):
            raise element
        return element


def erreur(classe, statut, attente="0"):
    requete = httpx.Request("POST", "https://api.groq.com")
    return classe("erreur", response=httpx.Response(statut, headers={"retry-after": attente}, request=requete), body=None)


def installer(monkeypatch, groq_=(), aqua=(), cle_aqua="cle"):
    modeles = {False: FauxModele(list(groq_)), True: FauxModele(list(aqua))}
    monkeypatch.setattr(llm, "creer_modele", lambda role, secours=False: modeles[secours])
    monkeypatch.setattr(llm, "AQUA_API_KEY", cle_aqua)
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)


def test_attente_courte_exclue_du_temps(monkeypatch):
    installer(monkeypatch, groq_=[erreur(groq.RateLimitError, 429, "6"), AIMessage("ok")])
    suivi = Suivi()
    assert llm.appeler_llm("main", [], suivi).content == "ok"
    assert suivi.attente == 6.5 and suivi.appels_llm == 1


def test_secours_quand_le_quota_du_jour_est_epuise(monkeypatch):
    installer(monkeypatch, groq_=[erreur(groq.RateLimitError, 429, "864")], aqua=[AIMessage("secours")])
    suivi = Suivi()
    assert llm.appeler_llm("specialist", [], suivi).content == "secours"
    assert "secours" in suivi.etapes[0]["action"]


def test_secours_apres_trois_reponses_mal_formees(monkeypatch):
    installer(monkeypatch, groq_=[erreur(groq.BadRequestError, 400)] * 3, aqua=[AIMessage("secours")])
    assert llm.appeler_llm("main", [], Suivi()).content == "secours"


def test_message_clair_si_les_deux_quotas_sont_epuises(monkeypatch):
    installer(monkeypatch, groq_=[erreur(groq.RateLimitError, 429, "864")], aqua=[erreur(openai.RateLimitError, 429, "30")] * 3)
    with pytest.raises(llm.ErreurLLM, match="quota"):
        llm.appeler_llm("specialist", [], Suivi())


def test_sans_cle_aqua_pas_de_secours(monkeypatch):
    installer(monkeypatch, groq_=[erreur(groq.RateLimitError, 429, "864")], cle_aqua="")
    with pytest.raises(llm.ErreurLLM, match="quota"):
        llm.appeler_llm("main", [], Suivi())
