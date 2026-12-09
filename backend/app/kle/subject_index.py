"""Subject documents and the embedding index built from them.

One document per KLE emne, combining its place in the hierarchy, its keywords and its
guidance text. scripts/build_index.py embeds the documents and saves the index with
save_index(); the files are:

    subject_vecs.npy       float32 matrix, one normalised row per emne
    subject_meta.parquet   code, title, hierarchy and document text, same row order
    index_info.json        model and settings used, so queries are embedded the same way
"""

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from app.kle.models import FacetKeyword, KleEntry

VECS_FILE = "subject_vecs.npy"
META_FILE = "subject_meta.parquet"
INFO_FILE = "index_info.json"


@dataclass(frozen=True)
class SubjectDoc:
    code: str
    title: str
    hierarchy: str  # "Byggeri > Byggesagsbehandling > Byggetilladelse"
    document: str  # the text that gets embedded


def load_entries(path: Path) -> list[KleEntry]:
    """Read data/kle_emneplan.jsonl as written by scripts/build_kle.py."""
    entries = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            row["facet_keywords"] = [FacetKeyword(**fk) for fk in row["facet_keywords"]]
            entries.append(KleEntry(**row))
    return entries


def build_documents(entries: list[KleEntry]) -> list[SubjectDoc]:
    """One document per emne. Parents must appear before their children (parser order).

    Layout: hierarchy line, then keywords, then guidance. The model reads a limited
    number of tokens, so the most specific text comes first and long guidance is what
    gets cut off.
    """
    titles = {e.code: e.title for e in entries}
    parents = {e.code: e.parent_code for e in entries}

    docs = []
    for e in entries:
        if e.level != "emne":
            continue
        path = []
        code: str | None = e.code
        while code is not None:
            path.append(titles[code])
            code = parents[code]
        hierarchy = " > ".join(reversed(path))

        parts = [hierarchy]
        if e.keywords:
            parts.append("Stikord: " + "; ".join(e.keywords))
        if e.guidance:
            parts.append(e.guidance)
        docs.append(
            SubjectDoc(
                code=e.code,
                title=e.title,
                hierarchy=hierarchy,
                document="\n".join(parts),
            )
        )
    return docs


def save_index(
    out_dir: Path,
    docs: list[SubjectDoc],
    vectors: np.ndarray,
    info: dict,
) -> None:
    if len(docs) != len(vectors):
        raise ValueError(f"{len(docs)} documents but {len(vectors)} vectors")

    out_dir.mkdir(parents=True, exist_ok=True)
    np.save(out_dir / VECS_FILE, vectors.astype(np.float32))
    pd.DataFrame(
        {
            "code": [d.code for d in docs],
            "title": [d.title for d in docs],
            "hierarchy": [d.hierarchy for d in docs],
            "document": [d.document for d in docs],
        }
    ).to_parquet(out_dir / META_FILE, index=False)
    (out_dir / INFO_FILE).write_text(
        json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def index_info(
    *,
    model: str,
    query_prefix: str,
    passage_prefix: str,
    vectors: np.ndarray,
    source: Path,
    max_seq_length: int,
    truncated: int,
) -> dict:
    return {
        "model": model,
        "query_prefix": query_prefix,
        "passage_prefix": passage_prefix,
        "dimension": int(vectors.shape[1]),
        "count": int(vectors.shape[0]),
        "normalized": True,
        "max_seq_length": max_seq_length,
        "truncated_documents": truncated,
        "source": source.name,
        "source_sha256": source_hash(source),
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }


def source_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def is_stale(index_dir: Path, source: Path) -> bool:
    """True if the index wasn't built from `source` as it is now.

    E.g. after `build_kle --refresh` brought a new KLE release: the index still holds the
    old emner until `build_index` runs again.
    """
    info = json.loads((index_dir / INFO_FILE).read_text(encoding="utf-8"))
    return info.get("source_sha256") != source_hash(source)
