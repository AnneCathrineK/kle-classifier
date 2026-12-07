"""A deliberately simple baseline suggester: rank emner by shared words.

Gives the evaluation script something to run and a number for real models to beat.
Needs data/kle_emneplan.jsonl (run `python -m scripts.build_kle` first).
"""

import json
import re
from functools import cache
from pathlib import Path

EMNEPLAN = Path(__file__).resolve().parents[2] / "data" / "kle_emneplan.jsonl"
_WORD = re.compile(r"\w{3,}")


def suggest(text: str, k: int) -> list[str]:
    query = _words(text)
    scored = [(len(query & words), code) for code, words in _index()]
    scored = [(score, code) for score, code in scored if score > 0]
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [code for _, code in scored[:k]]


@cache
def _index() -> list[tuple[str, frozenset[str]]]:
    """(code, words in title + keywords) for every emne, loaded once."""
    index = []
    with EMNEPLAN.open(encoding="utf-8") as f:
        for line in f:
            entry = json.loads(line)
            if entry["level"] == "emne":
                text = " ".join([entry["title"], *entry["keywords"]])
                index.append((entry["code"], _words(text)))
    return index


def _words(text: str) -> frozenset[str]:
    return frozenset(_WORD.findall(text.lower()))
