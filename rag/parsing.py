"""Étape 2 : extraction et nettoyage du texte."""
import re
import statistics
from dataclasses import dataclass

import pymupdf

from .loading import SourceDocument

# Sections sans contenu utile : listes de références et de liens.
EXCLUDED_SECTIONS = {
    "Notes et références", "Annexes", "Bibliographie",
    "Articles connexes", "Liens externes", "Voir aussi",
}
NOISE = re.compile(
    r"^(\d+|V\d{6}|Licence Ouverte.*|RETROUVEZ TOUTES NOS PUBLICATIONS.*|www\.cybermalveillance.*"
    r"|Assistance gratuite en ligne sur|17Cyber\.gouv\.fr|EN PARTENARIAT AVEC.*|MINISTÈRE DE L.INTÉRIEUR|AGENCE NATIONALE DE LA SÉCURITÉ.*)$"
)


REFERENCE_MARK = re.compile(r"^\d{1,3}(, \d{1,3})*$")
HEADING_RATIO = 1.15  # un titre est au moins 15 % plus grand que le corps du texte
INFOBOX_RATIO = 0.90  # encadré Wikipédia : répète le texte, dans un ordre inexploitable


@dataclass
class Line:
    text: str
    size: float
    x0: float
    y0: float
    x1: float
    y1: float


@dataclass
class Paragraph:
    text: str
    page: int
    section: str


def extract_raw_text(page: pymupdf.Page) -> str:
    """Texte brut tel que fourni par PyMuPDF, pour comparaison."""
    return page.get_text()


def body_size(pdf: pymupdf.Document) -> float:
    """Taille de police du corps du texte (médiane pondérée par les caractères)."""
    sizes = [
        span["size"]
        for page in pdf
        for block in page.get_text("dict")["blocks"]
        for line in block.get("lines", [])
        for span in line["spans"]
        for _ in span["text"].strip()
    ]
    return statistics.median(sizes)


def is_caption(raw: dict, page_lines: list[dict]) -> bool:
    """Légende de photo : petite ligne isolée (une cellule de tableau a des voisines)."""
    return not any(
        other is not raw and abs(other["bbox"][1] - raw["bbox"][1]) < 2
        for other in page_lines
        if abs(other["spans"][0]["size"] - raw["spans"][0]["size"]) < 0.5
    )


def extract_lines(page: pymupdf.Page, body: float) -> list[Line]:
    """Reconstitue les lignes et retire appels de note, encadré et légendes."""
    lines: list[Line] = []
    blocks = [block.get("lines", []) for block in page.get_text("dict")["blocks"]]
    page_lines = [raw for block in blocks for raw in block]
    for block in blocks:
        for raw in block:
            text = "".join(span["text"] for span in raw["spans"])
            if not text.strip():
                continue
            size = max(span["size"] for span in raw["spans"] if span["text"].strip())
            if size < body * 0.85 and REFERENCE_MARK.match(text.strip()):
                continue
            if abs(size / body - INFOBOX_RATIO) < 0.01:
                continue
            if size < body * 0.85 and is_caption(raw, page_lines):
                continue
            x0, y0, x1, y1 = raw["bbox"]
            last = lines[-1] if lines else None
            same_row = last and abs(last.y0 - y0) < 3 and abs(last.y1 - y1) < 3
            if same_row and -2 <= x0 - last.x1 < 25:
                last.text += " " + text
                last.x1 = x1
            else:
                lines.append(Line(text, size, x0, y0, x1, y1))
    return lines


def is_table(lines: list[Line]) -> bool:
    """Vrai si chaque rangée contient le même nombre (> 1) de cellules courtes."""
    rows: dict[int, int] = {}
    for line in lines:
        rows[round(line.y0)] = rows.get(round(line.y0), 0) + 1
    return min(rows.values()) > 1 and len(set(rows.values())) == 1 and all(
        len(line.text) < 40 for line in lines
    )


def reading_order(lines: list[Line]) -> list[Line]:
    """Remet les blocs dans l'ordre de lecture (découpage XY récursif)."""
    if len(lines) < 2:
        return lines
    if is_table(lines):
        return sorted(lines, key=lambda line: (round(line.y0), line.x0))

    def widest_gap(start: str, end: str) -> tuple[float, float]:
        ordered = sorted(lines, key=lambda line: getattr(line, start))
        reach, best, position = getattr(ordered[0], end), 0.0, 0.0
        for line in ordered[1:]:
            gap = getattr(line, start) - reach
            if gap > best:
                best, position = gap, getattr(line, start)
            reach = max(reach, getattr(line, end))
        return best, position

    gap_x, cut_x = widest_gap("x0", "x1")
    gap_y, cut_y = widest_gap("y0", "y1")
    if gap_x > 4:
        first = [line for line in lines if line.x0 < cut_x]
        second = [line for line in lines if line.x0 >= cut_x]
    elif gap_y > 4:
        first = [line for line in lines if line.y0 < cut_y]
        second = [line for line in lines if line.y0 >= cut_y]
    else:
        return sorted(lines, key=lambda line: (round(line.y0), line.x0))
    return reading_order(first) + reading_order(second)


def clean_text(text: str) -> str:
    """Normalise les espaces, les césures et la ponctuation."""
    text = re.sub(r"[\u00a0\u202f\u2009\x1c-\x1f\t]", " ", text)
    text = text.replace("\u00ad", "").replace("’", "'")
    text = re.sub(r"([a-zà-ÿ])-\s*\n\s*([a-zà-ÿ])", r"\1\2", text)
    text = re.sub(r"-\s*\n\s*", "-", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r" \((en|de|it)\)", "", text)
    text = re.sub(r"\s+([.,)])", r"\1", text)
    text = re.sub(r"\(\s+", "(", text)
    return text.strip()


def section_name(heading: str, title: str) -> str:
    """Le titre du document ouvre l'introduction ; les capitales sont adoucies."""
    if heading.lower() in title.lower():
        return "Introduction"
    return heading.capitalize() if heading.isupper() else heading


def parse_document(document: SourceDocument) -> list[Paragraph]:
    """Transforme un PDF en paragraphes propres, avec page et section."""
    body = body_size(document.pdf)
    pages = [extract_lines(page, body) for page in document.pdf]
    paragraphs: list[Paragraph] = []
    section, heading, excluded = "Introduction", "", False

    for number, lines in enumerate(pages, start=1):
        previous_heading = False
        buffer: list[str] = []
        last: Line | None = None

        def flush() -> None:
            text = clean_text("\n".join(buffer))
            buffer.clear()
            if len(text) > 2 and not excluded:
                paragraphs.append(Paragraph(text, number, section))

        for line in reading_order(lines):
            text = clean_text(line.text)
            if NOISE.match(text):
                continue
            if line.size > body * HEADING_RATIO:
                flush()
                heading = f"{heading} {text}" if previous_heading and text.isupper() else text
                section = section_name(heading, document.title)
                excluded = section in EXCLUDED_SECTIONS
                previous_heading, last = True, None
                continue
            previous_heading = False
            if last and (line.y0 - last.y1 > 4 or line.y0 < last.y0 - 3):
                flush()
            buffer.append(line.text)
            last = line
        flush()
    return paragraphs


def parse_corpus(documents: list[SourceDocument]) -> dict[str, list[Paragraph]]:
    return {document.file: parse_document(document) for document in documents}
