"""Suivi d'une question : sources numérotées, trace des étapes et mesures."""
import time
from dataclasses import asdict, dataclass, field

from outils.preuve import Preuve


@dataclass
class Suivi:
    sources: list[Preuve] = field(default_factory=list)
    etapes: list[dict] = field(default_factory=list)
    appels_llm: int = 0
    tokens_entree: int = 0
    tokens_sortie: int = 0
    attente: float = 0.0  # secondes perdues à attendre le quota de l'API
    debut: float = field(default_factory=time.perf_counter)

    def noter(self, acteur: str, action: str, detail: str = "") -> None:
        """Ajoute une étape à la trace affichée dans l'interface."""
        self.etapes.append({"acteur": acteur, "action": action, "detail": detail})

    def citer(self, preuves: list[Preuve]) -> str:
        """Numérote les preuves et les met en forme pour le LLM. Une preuve déjà vue garde son numéro."""
        blocs = []
        for preuve in preuves:
            if preuve not in self.sources:
                self.sources.append(preuve)
            numero = self.sources.index(preuve) + 1
            blocs.append(f"[{numero}] {preuve.titre} ({preuve.detail})\n{preuve.contenu}")
        return "\n\n".join(blocs)

    def compter(self, usage: dict | None) -> None:
        self.appels_llm += 1
        self.tokens_entree += (usage or {}).get("input_tokens", 0)
        self.tokens_sortie += (usage or {}).get("output_tokens", 0)

    def mesures(self) -> dict:
        return {
            "duree": round(time.perf_counter() - self.debut - self.attente, 2),
            "attente": round(self.attente, 2),
            "appels_llm": self.appels_llm,
            "tokens_entree": self.tokens_entree,
            "tokens_sortie": self.tokens_sortie,
        }

    def sources_citees(self, numeros: set[int]) -> list[dict]:
        return [
            {"numero": numero, **asdict(preuve)}
            for numero, preuve in enumerate(self.sources, start=1)
            if numero in numeros
        ]
