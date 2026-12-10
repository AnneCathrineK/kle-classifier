"""Look up KLE codes with their hierarchy and description, for GET /api/subjects/{code}."""

import json
from dataclasses import dataclass
from pathlib import Path

from app.core.config import EMNEPLAN_FILE, HANDLINGSFACETTER_FILE
from app.kle.models import Handlingsfacet, KleEntry
from app.kle.subject_index import load_entries


def load_handlingsfacetter(
    path: Path = HANDLINGSFACETTER_FILE,
) -> list[Handlingsfacet]:
    with path.open(encoding="utf-8") as f:
        return [Handlingsfacet(**json.loads(line)) for line in f if line.strip()]


@dataclass(frozen=True)
class HierarchyLevel:
    code: str
    title: str


@dataclass(frozen=True)
class SubjectDetail:
    code: str
    title: str
    hierarchy: list[HierarchyLevel]  # hovedgruppe first, the code itself last
    description: str  # KL's guidance text, plain text with line breaks; may be empty


class SubjectCatalog:
    def __init__(self, entries: list[KleEntry]):
        self._entries = {e.code: e for e in entries}

    @classmethod
    def from_file(cls, path: Path = EMNEPLAN_FILE) -> "SubjectCatalog":
        return cls(load_entries(path))

    def get(self, code: str) -> SubjectDetail | None:
        entry = self._entries.get(code)
        if entry is None:
            return None

        hierarchy = []
        current: KleEntry | None = entry
        while current is not None:
            hierarchy.append(HierarchyLevel(code=current.code, title=current.title))
            current = self._entries.get(current.parent_code or "")
        hierarchy.reverse()

        return SubjectDetail(
            code=entry.code,
            title=entry.title,
            hierarchy=hierarchy,
            description=entry.guidance,
        )
