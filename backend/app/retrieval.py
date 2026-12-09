"""Dense search over the KLE subject index built by scripts/build_index.py.

The index vectors are L2-normalised, so cosine similarity is a dot product. With a few
thousand emner a single matrix-vector product is fast enough; no search library needed.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd

from app.kle.subject_index import INFO_FILE, META_FILE, VECS_FILE

DEFAULT_INDEX_DIR = Path(__file__).resolve().parent.parent / "data" / "index"

# Turns texts into L2-normalised vectors, one row per text.
Embed = Callable[[list[str]], np.ndarray]


@dataclass(frozen=True)
class Suggestion:
    code: str
    main_group: str
    group: str
    title: str
    score: float


class Retriever:
    def __init__(
        self, vectors: np.ndarray, meta: pd.DataFrame, embed: Embed, query_prefix: str
    ):
        if len(vectors) != len(meta):
            raise ValueError(f"{len(vectors)} vectors but {len(meta)} metadata rows")
        self.vectors = vectors
        self.embed = embed
        self.query_prefix = query_prefix

        # hierarchy is "hovedgruppe title > gruppe title > emne title".
        paths = meta["hierarchy"].str.split(" > ")
        bad = paths[paths.str.len() != 3]
        if not bad.empty:
            raise ValueError(f"unexpected hierarchy for {meta['code'][bad.index[0]]!r}")
        self.codes = meta["code"].tolist()
        self.titles = meta["title"].tolist()
        self.main_groups = paths.str[0].tolist()
        self.groups = paths.str[1].tolist()

    @classmethod
    def from_index(cls, index_dir: Path, embed: Embed | None = None) -> "Retriever":
        """Load the index files. Without `embed`, load the model named in index_info.json."""
        info = json.loads((index_dir / INFO_FILE).read_text(encoding="utf-8"))
        vectors = np.load(index_dir / VECS_FILE)
        meta = pd.read_parquet(index_dir / META_FILE)
        if vectors.shape != (info["count"], info["dimension"]):
            raise ValueError(
                f"{VECS_FILE} has shape {vectors.shape}, index_info.json says "
                f"({info['count']}, {info['dimension']}); rebuild the index"
            )
        if embed is None:
            embed = _load_model(info["model"])
        return cls(vectors, meta, embed, info["query_prefix"])

    def search(self, text: str, k: int) -> list[Suggestion]:
        return self.search_many([text], k)[0]

    def search_many(self, texts: list[str], k: int) -> list[list[Suggestion]]:
        """The k best emner for each text; all texts are embedded in one batch."""
        queries = self.embed([self.query_prefix + t for t in texts])
        return [self._top(self.vectors @ q, k) for q in queries]

    def _top(self, scores: np.ndarray, k: int) -> list[Suggestion]:
        k = min(k, len(scores))
        top = np.argpartition(-scores, k - 1)[:k]
        top = top[np.argsort(-scores[top])]
        return [
            Suggestion(
                code=self.codes[i],
                main_group=self.main_groups[i],
                group=self.groups[i],
                title=self.titles[i],
                score=round(float(scores[i]), 4),
            )
            for i in top
        ]


def _load_model(name: str) -> Embed:
    # Imported here so the app and tests don't load torch unless a real model is used.
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(name)
    return lambda texts: model.encode(
        texts, normalize_embeddings=True, convert_to_numpy=True
    )


@cache
def _default_retriever() -> Retriever:
    return Retriever.from_index(DEFAULT_INDEX_DIR)


def suggest(text: str, k: int) -> list[str]:
    """For scripts/evaluate.py: --suggester app.retrieval:suggest"""
    return [s.code for s in _default_retriever().search(text, k)]
