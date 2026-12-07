"""Look up KLE codes with their breadcrumb and description, for GET /api/subjects/{code}."""

import json
from dataclasses import dataclass
from pathlib import Path

from app.kle.models import Handlingsfacet, KleEntry
from app.kle.subject_index import load_entries

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DEFAULT_EMNEPLAN = DATA_DIR / "kle_emneplan.jsonl"
DEFAULT_HANDLINGSFACETTER = DATA_DIR / "kle_handlingsfacetter.jsonl"


def load_handlingsfacetter(
    path: Path = DEFAULT_HANDLINGSFACETTER,
) -> list[Handlingsfacet]:
    with path.open(encoding="utf-8") as f:
        return [Handlingsfacet(**json.loads(line)) for line in f if line.strip()]


@dataclass(frozen=True)
class Crumb:
    code: str
    title: str


@dataclass(frozen=True)
class SubjectDetail:
    code: str
    title: str
    breadcrumb: list[Crumb]  # hovedgruppe first, the code itself last
    description: str  # KL's guidance text, plain text with line breaks; may be empty


class SubjectCatalog:
    def __init__(self, entries: list[KleEntry]):
        self._entries = {e.code: e for e in entries}

    @classmethod
    def from_file(cls, path: Path = DEFAULT_EMNEPLAN) -> "SubjectCatalog":
        return cls(load_entries(path))

    def get(self, code: str) -> SubjectDetail | None:
        entry = self._entries.get(code)
        if entry is None:
            return None

        breadcrumb = []
        current: KleEntry | None = entry
        while current is not None:
            breadcrumb.append(Crumb(code=current.code, title=current.title))
            current = self._entries.get(current.parent_code or "")
        breadcrumb.reverse()

        return SubjectDetail(
            code=entry.code,
            title=entry.title,
            breadcrumb=breadcrumb,
            description=entry.guidance,
        )
