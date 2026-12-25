"""Test du serveur MCP : un vrai client liste les outils, puis en appelle deux."""
import asyncio

from mcp.client import Client

from base_sql.creer_base import creer_base
from serveur_mcp import serveur


async def dialoguer() -> tuple[set[str], str, bool]:
    async with Client(serveur) as client:
        noms = {outil.name for outil in (await client.list_tools()).tools}
        lecture = await client.call_tool("interroger_base", {"texte": "SELECT nom FROM affaires WHERE id = 6"})
        ecriture = await client.call_tool("interroger_base", {"texte": "DELETE FROM affaires"})
        return noms, lecture.content[0].text, ecriture.is_error


def test_serveur_mcp():
    creer_base()
    noms, lecture, ecriture_refusee = asyncio.run(dialoguer())
    assert noms == {"rechercher_documents", "interroger_base", "rechercher_web", "analyser_message"}
    assert "OneCoin" in lecture
    assert ecriture_refusee
