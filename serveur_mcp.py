"""Serveur MCP (bonus) : met les outils du projet à disposition de tout client MCP.

Le client lance « python serveur_mcp.py » et dialogue avec lui par stdin et stdout.
"""
from mcp.server.mcpserver import MCPServer

from agents.suivi import Suivi
from outils.analyse import analyser_message
from outils.base_sql import interroger_base
from outils.documents import rechercher_documents
from outils.web import rechercher_web
from rag.pipeline import ensure_index, prepare_corpus

serveur = MCPServer("arnaquoscope", instructions="Outils d'enquête sur les arnaques financières.")


def publier(outil) -> None:
    """Publie un outil LangChain. Son nom, sa description et ses paramètres sont réutilisés."""
    parametre = next(iter(outil.args))  # chaque outil a un seul paramètre, un texte

    def executer(texte: str) -> str:
        return Suivi().citer(outil.invoke({parametre: texte})) or "Aucun résultat."

    serveur.add_tool(executer, name=outil.name, description=outil.description)


for outil in (rechercher_documents, interroger_base, rechercher_web, analyser_message):
    publier(outil)

if __name__ == "__main__":
    ensure_index(prepare_corpus()[2])
    serveur.run("stdio")
