"""Étape 3 : découpage en chunks et métadonnées."""
from dataclasses import asdict, dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import CHUNK_OVERLAP, CHUNK_SIZE
from .loading import SourceDocument
from .parsing import Paragraph


@dataclass
class Chunk:
    chunk_id: str
    text: str
    title: str
    file: str
    section: str
    page_start: int
    page_end: int
    url: str

    def metadata(self) -> dict:
        data = asdict(self)
        del data["text"]
        return data


def group_by_section(paragraphs: list[Paragraph]) -> list[list[Paragraph]]:
    groups: list[list[Paragraph]] = []
    for paragraph in paragraphs:
        if groups and groups[-1][0].section == paragraph.section:
            groups[-1].append(paragraph)
        else:
            groups.append([paragraph])
    return groups


def join_section(group: list[Paragraph]) -> tuple[str, list[tuple[int, int]]]:
    """Assemble une section et note à quelle position commence chaque page."""
    text, offsets = "", []
    for paragraph in group:
        if text:
            # Une phrase coupée par un saut de page est recollée.
            cut = offsets[-1][1] != paragraph.page and text[-1] not in ".!?:;»"
            text += " " if cut else "\n"
        offsets.append((len(text), paragraph.page))
        text += paragraph.text
    return text, offsets


def page_at(position: int, offsets: list[tuple[int, int]]) -> int:
    return [page for start, page in offsets if start <= position][-1]


def chunk_document(document: SourceDocument, paragraphs: list[Paragraph]) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n", ". ", " ", ""],
        keep_separator="end",
        add_start_index=True,
    )
    chunks: list[Chunk] = []
    for group in group_by_section(paragraphs):
        text, offsets = join_section(group)
        for part in splitter.create_documents([text]):
            start = part.metadata["start_index"]
            content = part.page_content.strip()
            chunks.append(
                Chunk(
                    chunk_id=f"{document.file.removesuffix('.pdf')}-{len(chunks):03d}",
                    text=content,
                    title=document.title,
                    file=document.file,
                    section=group[0].section,
                    page_start=page_at(start, offsets),
                    page_end=page_at(start + len(content) - 1, offsets),
                    url=document.url,
                )
            )
    return chunks


def chunk_corpus(
    documents: list[SourceDocument], parsed: dict[str, list[Paragraph]]
) -> list[Chunk]:
    return [
        chunk for document in documents for chunk in chunk_document(document, parsed[document.file])
    ]
