"""Suggest KLE emner for a whole document (PDF, DOCX or TXT).

The text is cut at MAX_CHARS, split into chunks that fit the embedding model, and every
chunk is searched. Each emne keeps its best score over all chunks; `hits` says in how many
chunks it was among the top results.
"""

from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePath

from app.kle.models import Handlingsfacet
from app.services.classify import Classification, choose
from app.services.llm import LLMClient
from app.services.retrieval import Retriever, Suggestion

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
    classification: Classification | None = None  # None when the LLM step is off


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
    llm: LLMClient | None = None,
    actions: list[Handlingsfacet] | None = None,
    timeout: float = 10.0,
    llm_candidates: int = 30,
) -> DocumentResult:
    """Rank codes over all chunks; with an LLM, let it pick among the top candidates.

    `suggestions` and `hits` only count each chunk's top PER_CHUNK results, so they are
    the same with or without the LLM. The LLM gets the (cut) text and a longer list:
    each chunk's top `llm_candidates`, ranked by their best score.
    """
    used = text[:max_chars]
    chunks = chunk_text(used, chunk_size)
    per_chunk = max(PER_CHUNK, llm_candidates) if llm else PER_CHUNK
    best: dict[str, Suggestion] = {}
    hits: dict[str, int] = {}
    for results in retriever.search_many(chunks, per_chunk) if chunks else []:
        for rank, s in enumerate(results):
            if rank < PER_CHUNK:
                hits[s.code] = hits.get(s.code, 0) + 1
            if s.code not in best or s.score > best[s.code].score:
                best[s.code] = s
    ranked = sorted(best.values(), key=lambda s: s.score, reverse=True)
    suggestions = [s for s in ranked if s.code in hits][:k]
    classification = None
    if llm is not None and ranked:
        candidates = ranked[: max(k, llm_candidates)]
        classification = choose(used, candidates, llm, actions or [], k, timeout)
    return DocumentResult(
        characters=len(text),
        chunks=len(chunks),
        truncated=len(text) > max_chars,
        suggestions=[
            DocumentSuggestion(**vars(s), hits=hits[s.code]) for s in suggestions
        ],
        classification=classification,
    )
