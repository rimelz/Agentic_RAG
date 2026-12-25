"""Paramètres du système agentique."""
import os

from dotenv import load_dotenv

from rag.config import ROOT

# override : la clé du fichier .env passe avant une éventuelle variable de Windows.
load_dotenv(ROOT / ".env", override=True)
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
AQUA_API_KEY = os.getenv("AQUA_API_KEY", "")  # facultative : fournisseur de secours
AQUA_URL = "https://api.aquadevs.com/v1"

MODELES = {
    "main": "openai/gpt-oss-120b",   # décide des recherches et rédige la réponse
    "specialist": "openai/gpt-oss-20b",  # utilise un seul outil : une tâche simple
    "reflection": "qwen/qwen3.8-27b",     # autre famille de modèle : il ne partage pas les mêmes erreurs
    "guardrails": "meta-llama/llama-prompt-guard-2-86m",  # détecte les injections de prompt
}

# Mêmes rôles chez Aqua, utilisés quand Groq est épuisé ou injoignable.
MODELES_SECOURS = {
    "main": "gpt-oss",              # le même gpt-oss-120b
    "specialist": "gpt-oss",
    "reflection": "deepseek-v4.1-flash-1214",  # respecte le format JSON, contrairement à gpt-oss chez Aqua
    "judge": "gpt-6-luna",          # évaluation seulement ; aucun agent ne l'utilise, il ne se juge pas lui-même
}

# Limites d'itération : aucune boucle ne peut tourner sans fin.
TOURS_MAX = 4             # décisions de l'agent principal pour une question
TOURS_SPECIALISTE_MAX = 3  # appels au LLM d'un agent spécialisé pour une mission
CORRECTIONS_MAX = 1       # renvois demandés par le relecteur
ETAPES_GRAPHE_MAX = 25    # arrêt de sécurité de LangGraph

ATTENTE_QUOTA_MAX = 65    # secondes ; au-delà, le quota du jour est épuisé
MESSAGES_MEMOIRE = 6      # messages de la discussion relus par l'agent
QUESTION_MAX = 2000       # caractères
SEUIL_INJECTION = 0.9     # score de Prompt Guard à partir duquel la question est bloquée
