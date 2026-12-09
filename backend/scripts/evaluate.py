"""Evaluate a KLE suggest function against a labelled evaluation set.

Run from backend/:
    python -m scripts.evaluate --suggester app.evaluation.search:suggest
    python -m scripts.evaluate --suggester app.evaluation.keyword_baseline:suggest
    python -m scripts.evaluate --suggester my.module:suggest --eval-set data/eval_set.csv

A suggester is any function `suggest(text: str, k: int) -> list[str]` that returns
KLE emne codes (e.g. "02.34.02"), best match first.

The evaluation set is a CSV file with a header row:
    text,code,action
    "Ansøgning om byggetilladelse til carport",02.34.02,G01

- text:   the text to classify
- code:   the correct KLE emne code (NN.NN.NN)
- action: the correct handlingsfacet (e.g. G01), or empty; validated but not scored yet

Real evaluation data lives in data/ (git-ignored). See tests/fixtures/eval_set_sample.csv.
"""

import argparse
import csv
import importlib
import re
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.core.config import EVAL_SET_FILE

Suggest = Callable[[str, int], list[str]]

RECALL_KS = (5, 10, 20)
# How many characters of an emne code identify each level: "02" / "02.34" / "02.34.02".
LEVELS = {"hovedgruppe": 2, "gruppe": 5, "emne": 8}

_EMNE_CODE = re.compile(r"^\d{2}\.\d{2}\.\d{2}$")
_ACTION_CODE = re.compile(r"^[A-Z]\d{2}$")


@dataclass(frozen=True)
class Example:
    text: str
    code: str
    action: str | None


@dataclass(frozen=True)
class Report:
    n: int
    recall: dict[int, float]  # k -> share of examples with the right code in the top k
    top1: dict[
        str, float
    ]  # level -> share where the first suggestion is right at that level
    latency_ms: list[float]  # one measurement per example


def load_eval_set(path: Path) -> list[Example]:
    """Read and validate the CSV. Raises ValueError naming the first bad row."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = {"text", "code", "action"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path}: missing column(s): {', '.join(sorted(missing))}")

        examples = []
        for line, row in enumerate(reader, start=2):  # line 1 is the header
            text = (row["text"] or "").strip()
            code = (row["code"] or "").strip()
            action = (row["action"] or "").strip() or None
            if not text:
                raise ValueError(f"{path}:{line}: empty text")
            if not _EMNE_CODE.match(code):
                raise ValueError(
                    f"{path}:{line}: code {code!r} is not an emne code (NN.NN.NN)"
                )
            if action and not _ACTION_CODE.match(action):
                raise ValueError(f"{path}:{line}: action {action!r} is not like G01")
            examples.append(Example(text=text, code=code, action=action))

    if not examples:
        raise ValueError(f"{path}: no examples")
    return examples


def evaluate(suggest: Suggest, examples: list[Example]) -> Report:
    k_max = max(RECALL_KS)
    hits = {k: 0 for k in RECALL_KS}
    top1 = {level: 0 for level in LEVELS}
    latency_ms = []

    # One untimed call first, so loading data or a model doesn't count as latency.
    suggest(examples[0].text, k_max)

    for ex in examples:
        start = time.perf_counter()
        suggestions = suggest(ex.text, k_max)[:k_max]
        latency_ms.append((time.perf_counter() - start) * 1000)

        for k in RECALL_KS:
            hits[k] += ex.code in suggestions[:k]
        if suggestions:
            for level, length in LEVELS.items():
                top1[level] += suggestions[0][:length] == ex.code[:length]

    n = len(examples)
    return Report(
        n=n,
        recall={k: hits[k] / n for k in RECALL_KS},
        top1={level: top1[level] / n for level in LEVELS},
        latency_ms=latency_ms,
    )


def format_report(report: Report) -> str:
    lat = sorted(report.latency_ms)
    p95 = lat[min(len(lat) - 1, round(0.95 * (len(lat) - 1)))]
    lines = [f"Examples: {report.n}", "", "Recall"]
    lines += [f"  @{k:<3} {report.recall[k]:6.1%}" for k in RECALL_KS]
    lines += ["", "Top-1 accuracy"]
    lines += [f"  {level:<12} {report.top1[level]:6.1%}" for level in LEVELS]
    lines += [
        "",
        "Latency per call",
        f"  mean  {statistics.mean(lat):8.1f} ms",
        f"  p50   {statistics.median(lat):8.1f} ms",
        f"  p95   {p95:8.1f} ms",
    ]
    return "\n".join(lines)


def load_suggester(spec: str) -> Suggest:
    """Import "package.module:function"."""
    module_name, _, func_name = spec.partition(":")
    if not func_name:
        raise ValueError(f"--suggester must look like module:function, got {spec!r}")
    return getattr(importlib.import_module(module_name), func_name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--suggester", required=True, help="module:function to evaluate"
    )
    parser.add_argument("--eval-set", type=Path, default=EVAL_SET_FILE)
    args = parser.parse_args()
    if not args.eval_set.exists():
        parser.error(
            f"{args.eval_set} not found. Create it with the columns text,code,action "
            "(example: tests/fixtures/eval_set_sample.csv) or pass --eval-set."
        )

    suggest = load_suggester(args.suggester)
    examples = load_eval_set(args.eval_set)
    print(f"Suggester: {args.suggester}\nEval set:  {args.eval_set}\n")
    print(format_report(evaluate(suggest, examples)))


if __name__ == "__main__":
    main()
