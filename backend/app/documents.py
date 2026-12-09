"""Suggest KLE emner for a whole document (PDF, DOCX or TXT).

The text is cut at MAX_CHARS, split into chunks that fit the embedding model, and every
chunk is searched. Each emne keeps its best score over all chunks; `hits` says in how many
chunks it was among the top results.
"""

from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePath

from app.retrieval import Retriever, Suggestion

SUPPORTED = (".pdf", ".docx", ".txt")
MAX_CHARS = 20_000  # about 20 chunks; the rest of a long document is ignored
CHUNK_CHARS = 1_000  # about 300 tokens, well under the model's 512-token limit
PER_CHUNK = 10  # candidates taken from each chunk before ranking


class UnsupportedFile(ValueError):
    pass


class UnreadableFile(ValueError):
    pass


@dataclass(frozen=True)
class DocumentSuggestion(Suggestion):
    hits: int  # chunks in which this emne was among the top PER_CHUNK


@dataclass(frozen=True)
class DocumentResult:
    characters: int  # length of the extracted text, before truncation
    chunks: int
    truncated: bool
    suggestions: list[DocumentSuggestion]


def extract_text(filename: str, data: bytes) -> str:
    suffix = PurePath(filename).suffix.lower()
    if suffix not in SUPPORTED:
        raise UnsupportedFile(suffix)
    try:
        if suffix == ".pdf":
            return _pdf_text(data)
        if suffix == ".docx":
            return _docx_text(data)
        return _txt_text(data)
    # Any parser error means the file is broken or not what its name says.
    except Exception as e:
        raise UnreadableFile(str(e)) from e


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    pages = PdfReader(BytesIO(data)).pages
    return "\n\n".join(page.extract_text() or "" for page in pages)


def _docx_text(data: bytes) -> str:
    from docx import Document

    doc = Document(BytesIO(data))
    paragraphs = [p.text for p in doc.paragraphs]
    cells = [c.text for table in doc.tables for row in table.rows for c in row.cells]
    return "\n".join(paragraphs + cells)


def _txt_text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")  # older Danish Windows files


def chunk_text(text: str, size: int = CHUNK_CHARS) -> list[str]:
    """Split on whitespace into chunks of at most `size` characters (long words stay whole)."""
    chunks: list[str] = []
    current: list[str] = []
    length = 0
    for word in text.split():
        if current and length + 1 + len(word) > size:
            chunks.append(" ".join(current))
            current, length = [], 0
        length += len(word) + (1 if current else 0)
        current.append(word)
    if current:
        chunks.append(" ".join(current))
    return chunks


def classify_document(
    text: str,
    retriever: Retriever,
    k: int = 5,
    max_chars: int = MAX_CHARS,
    chunk_size: int = CHUNK_CHARS,
) -> DocumentResult:
    chunks = chunk_text(text[:max_chars], chunk_size)
    best: dict[str, Suggestion] = {}
    hits: dict[str, int] = {}
    for results in retriever.search_many(chunks, PER_CHUNK) if chunks else []:
        for s in results:
            hits[s.code] = hits.get(s.code, 0) + 1
            if s.code not in best or s.score > best[s.code].score:
                best[s.code] = s
    ranked = sorted(best.values(), key=lambda s: s.score, reverse=True)[:k]
    return DocumentResult(
        characters=len(text),
        chunks=len(chunks),
        truncated=len(text) > max_chars,
        suggestions=[DocumentSuggestion(**vars(s), hits=hits[s.code]) for s in ranked],
    )
