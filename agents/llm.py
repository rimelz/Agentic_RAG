"""Point d'accès unique aux modèles : fournisseur de secours, quota, erreurs et comptage des tokens."""
import time
from functools import lru_cache

import groq
import openai
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from .config import AQUA_API_KEY, AQUA_URL, ATTENTE_QUOTA_MAX, GROQ_API_KEY, MODELES, MODELES_SECOURS
from .suivi import Suivi

ECHECS_MAX = 3
SECOURS_SEUL = False   # vrai pendant l'évaluation : tous les systèmes utilisent les mêmes modèles
PAUSE_PAR_DEFAUT = 10  # secondes, quand le fournisseur n'indique pas combien attendre

# Les deux clients déclarent les mêmes erreurs, chacun dans son module.
ERREURS_QUOTA = (groq.RateLimitError, openai.RateLimitError)
ERREURS_CLE = (groq.AuthenticationError, openai.AuthenticationError)
ERREURS_RESEAU = (groq.APIConnectionError, openai.APIConnectionError)
ERREURS_REPONSE = (groq.BadRequestError, groq.InternalServerError, openai.BadRequestError, openai.InternalServerError)


class ErreurLLM(RuntimeError):
    """Erreur dont le message peut être montré à l'utilisateur."""


@lru_cache
def creer_modele(role: str, secours: bool = False) -> BaseChatModel:
    # max_retries=0 : les nouvelles tentatives sont gérées plus bas, pour mesurer l'attente.
    communs = {"temperature": 0, "max_retries": 0, "timeout": 60}
    if secours:
        # Aqua suit le format d'OpenAI : seule l'adresse change.
        return ChatOpenAI(model=MODELES_SECOURS[role], api_key=AQUA_API_KEY, base_url=AQUA_URL, max_tokens=1500, **communs)
    if not GROQ_API_KEY:
        raise ErreurLLM("Clé GROQ_API_KEY absente : ajoutez-la dans le fichier .env.")
    reglages = {"reasoning_effort": "low", "max_tokens": 1500}
    if role == "guardrails":
        reglages = {}  # ce classifieur ne raisonne pas et refuse ces réglages
    elif role == "reflection":
        reglages = {"reasoning_effort": "none", "max_tokens": 400}  # un verdict court suffit
    return ChatGroq(model=MODELES[role], api_key=GROQ_API_KEY, **communs, **reglages)


def appeler_llm(
    role: str,
    messages: list[BaseMessage],
    suivi: Suivi,
    outils: list | None = None,
    choix: str = "auto",
    schema: type[BaseModel] | None = None,
) -> AIMessage | BaseModel:
    """Appelle Groq, puis Aqua si Groq ne peut pas répondre."""
    if SECOURS_SEUL and role in MODELES_SECOURS:
        return essayer(role, messages, suivi, outils, choix, schema, secours=True)
    try:
        return essayer(role, messages, suivi, outils, choix, schema)
    except ErreurLLM as erreur:
        if not AQUA_API_KEY or role not in MODELES_SECOURS:
            raise
        suivi.noter("LLM", f"Modèle de secours : {MODELES_SECOURS[role]}", str(erreur))
        return essayer(role, messages, suivi, outils, choix, schema, secours=True)


def essayer(role, messages, suivi, outils, choix, schema, secours=False) -> AIMessage | BaseModel:
    """Un fournisseur. Avec `outils`, le modèle peut demander une action ; avec `schema`, il renvoie un objet."""
    modele = creer_modele(role, secours)
    if outils:
        modele = modele.bind_tools(outils, tool_choice=choix)
    if schema:
        # include_raw garde le message d'origine, qui contient le nombre de tokens.
        modele = modele.with_structured_output(schema, method="json_schema", include_raw=True)

    echecs, attendu = 0, 0.0
    while echecs < ECHECS_MAX:
        try:
            reponse = modele.invoke(messages)
            brut = reponse["raw"] if schema else reponse
            suivi.compter(brut.usage_metadata)
            if not schema:
                return reponse
            if reponse["parsed"] is not None:
                return reponse["parsed"]
            echecs += 1  # le JSON reçu ne respecte pas le schéma demandé
        except ERREURS_QUOTA as erreur:
            # Quota atteint : on attend le temps indiqué. Ce n'est pas un échec.
            pause = float(erreur.response.headers.get("retry-after", PAUSE_PAR_DEFAUT)) + 0.5
            attendu += pause
            if attendu > ATTENTE_QUOTA_MAX:
                raise ErreurLLM("Le quota gratuit est épuisé pour le moment. Réessayez plus tard.") from erreur
            time.sleep(pause)
            suivi.attente += pause
        except ERREURS_CLE as erreur:
            raise ErreurLLM("La clé d'API est refusée. Vérifiez le fichier .env.") from erreur
        except ERREURS_REPONSE:
            echecs += 1  # appel d'outil mal formé ou panne passagère du serveur
        except ERREURS_RESEAU as erreur:
            raise ErreurLLM("Le service de modèles est injoignable. Vérifiez la connexion Internet.") from erreur
    raise ErreurLLM("Le modèle n'a pas donné de réponse exploitable. Réessayez.")
