# Arnaquoscope, version Agentic RAG

Assistant Multi-Agent sur les arnaques financières. Un Orchestrator choisit entre des documents, une base SQL et le Web, combine les résultats, fait relire sa réponse et cite ses sources.

Mini-projet Agentic IA, module Prompt Engineering & Agentic IA, 5ème année Génie Informatique DS, 2026/2027.
Réalisé par **Mohamed Aziz Mansour** et **Rimel Zouari**. Suite du projet [RAG](https://github.com/Kirazul/RAG).

![Interface](docs/interface.png)

## Lancement

Prérequis : Windows, [Python 3.12](https://www.python.org/downloads/release/python-3120/) et une [clé Groq gratuite](https://console.groq.com/keys).

```powershell
git clone https://github.com/rimelz/Agentic_RAG.git
```

Double-cliquer sur **`start.bat`**. Il installe les dépendances, demande la clé, crée la base SQL et l'index, puis ouvre http://localhost:8000. Le premier lancement télécharge environ 1 Go.

Facultatif : une clé [Aqua](https://aquadevs.com) dans `.env` (`AQUA_API_KEY`) sert de secours quand le quota Groq est épuisé.

<details><summary>Lancement manuel (Linux, macOS)</summary>

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # puis y coller la clé
python app.py
```
</details>

## Architecture

```mermaid
flowchart TD
    Q([Question]) --> G[Guardrails]
    G -- blocked --> F([Final Answer])
    G --> O{Orchestrator}
    O -- delegates --> D[Documents Agent] & S[SQL Agent] & W[Web Agent] & A[Analyst Agent]
    D --> O
    S --> O
    W --> O
    A --> O
    D -.- DB[(Chroma, 5 PDF)]
    S -.- SQ[(SQLite, 3 tables)]
    W -.- WB[(DuckDuckGo)]
    A -.- AN[(Risk Rules)]
    O -- draft --> R[Reflection]
    R -- revise --> O
    R -- approved --> F
```

L'interface propose trois modes : **Multi-Agent** (principal), **Single Agent** (architecture alternative, trois outils) et **Classic RAG** (le projet précédent).

## Résultats

11 tests fonctionnels réussis sur 11. Comparaison sur 12 questions, avec les mêmes modèles :

| Moyenne par question | Classic RAG | Single Agent | Multi-Agent |
|---|---|---|---|
| Exactitude | 49 % | 81 % | **88 %** |
| Hallucinations par réponse | 0,25 | **0,08** | 0,50 |
| Temps | **3,4 s** | 13,7 s | 22,0 s |

Le Multi-Agent est le plus complet, surtout quand il faut combiner les sources, mais il est plus lent. Analyse complète : [rapport/rapport.pdf](rapport/rapport.pdf).

## Organisation

| Dossier | Contenu |
|---|---|
| `agents/` | Graphe LangGraph, agents spécialisés, consignes, guardrails, accès aux modèles, suivi |
| `outils/` | Les quatre outils : `documents.py`, `base_sql.py`, `web.py`, `analyse.py` |
| `base_sql/` | `schema.sql`, `donnees.sql` et `creer_base.py` |
| `rag/`, `corpus/` | RAG du projet précédent et ses 5 PDF |
| `evaluation/` | Tests fonctionnels, comparaison et résultats bruts |
| `tests/` | Tests unitaires, sans LLM ni Internet |
| `rapport/` | Rapport PDF et source LaTeX |
| `web/`, `app.py` | Interface et serveur FastAPI |
| `serveur_mcp.py` | Serveur MCP |

## Cahier des charges

| Exigence | Où la trouver |
|---|---|
| Document Retrieval | `outils/documents.py` |
| SQL : génération, jointures, lecture seule | `outils/base_sql.py`, `agents/specialistes.py` |
| Web Search avec sources | `outils/web.py` |
| Sélection et enchaînement par le LLM | `creer_noeud_agent`, `apres_agent` dans `agents/graphe.py` |
| Reformulation et Reflection | `noeud_reflection` |
| État, mémoire, limites d'itération | `Etat`, `InMemorySaver`, `agents/config.py` |
| Guardrails | `agents/guardrails.py` |
| Traçabilité | `agents/suivi.py`, bloc « étapes » de l'interface |
| Bonus MCP | `serveur_mcp.py` |
| Bonus agent supplémentaire | Analyst Agent, `outils/analyse.py` |
| Bonus architecture alternative | `construire_graphe("unique")` |

## Commandes

```powershell
.venv\Scripts\activate
python -m pytest                          # tests unitaires
python -m evaluation.tests_fonctionnels   # tests fonctionnels avec les vrais modèles
python -m evaluation.comparaison          # comparaison Classic RAG / Agentic RAG
python -m evaluation.synthese             # tableaux et graphiques
python serveur_mcp.py                     # serveur MCP (stdio)
```

Les deux évaluations reprennent les résultats déjà enregistrés. Pour tout rejouer, supprimer les fichiers JSON de `evaluation/resultats/`.
