from pathlib import Path

import pytest

from scripts.evaluate import Example, evaluate, format_report, load_eval_set

FIXTURES = Path(__file__).parent / "fixtures"


def test_load_eval_set():
    examples = load_eval_set(FIXTURES / "eval_set_sample.csv")

    assert examples[0] == Example(
        text="Ansøgning om byggetilladelse til carport", code="02.34.02", action="G01"
    )
    assert examples[2].action is None


@pytest.mark.parametrize(
    ("content", "error"),
    [
        ("text,code\nhej,02.34.02\n", "missing column"),
        ("text,code,action\n,02.34.02,\n", ":2: empty text"),
        ("text,code,action\nhej,02.34,\n", "not an emne code"),
        ("text,code,action\nhej,02.34.02,konkret\n", "not like G01"),
        ("text,code,action\n", "no examples"),
    ],
)
def test_load_eval_set_rejects_bad_rows(tmp_path, content, error):
    path = tmp_path / "eval.csv"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError, match=error):
        load_eval_set(path)


def test_evaluate_scores_recall_and_top1_per_level():
    examples = [
        Example("a", "02.34.02", None),  # first suggestion exactly right
        Example("b", "02.34.05", None),  # right gruppe on top, exact code at rank 6
        Example("c", "13.01.00", None),  # wrong everywhere, exact code at rank 15
        Example("d", "99.99.99", None),  # nothing suggested
    ]
    ranked = {
        "a": ["02.34.02"],
        "b": ["02.34.02", "01", "02", "03", "04", "02.34.05"],
        "c": ["02.00.00"] * 14 + ["13.01.00"],
        "d": [],
    }

    report = evaluate(lambda text, k: ranked[text], examples)

    assert report.n == 4
    assert report.recall == {5: 0.25, 10: 0.5, 20: 0.75}
    assert report.top1 == {"hovedgruppe": 0.5, "gruppe": 0.5, "emne": 0.25}
    assert len(report.latency_ms) == 4


def test_evaluate_asks_for_20_and_ignores_extra_suggestions():
    asked = []

    def suggest(text, k):
        asked.append(k)
        return ["00.00.00"] * 25 + ["02.34.02"]

    report = evaluate(suggest, [Example("a", "02.34.02", None)])

    assert asked == [20, 20]  # untimed warm-up call, then the measured one
    assert report.recall[20] == 0.0


def test_format_report():
    report = evaluate(lambda text, k: ["02.34.02"], [Example("a", "02.34.02", None)])
    text = format_report(report)

    lines = [" ".join(line.split()) for line in text.splitlines()]
    assert "@5 100.0%" in lines
    assert "emne 100.0%" in lines
    assert any(line.startswith("p95") for line in lines)
