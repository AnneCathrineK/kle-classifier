from pathlib import Path

from app.kle.catalog import load_handlingsfacetter
from app.kle.parser import parse_handlingsfacetter
from app.services.prompts import build_prompt, build_system
from app.services.retrieval import Suggestion

FIXTURES = Path(__file__).parent / "fixtures"

CANDIDATES = [
    Suggestion("02.34.02", "Byggeri", "Byggesagsbehandling", "Byggetilladelse", 0.86),
    Suggestion(
        "02.34.00", "Byggeri", "Byggesagsbehandling", "Byggesagsbehandling i al", 0.84
    ),
]


def test_system_lists_every_action():
    actions = parse_handlingsfacetter(FIXTURES / "handlingsfacetter_sample.xml")
    system = build_system(actions)
    for a in actions:
        assert f"{a.code} {a.title}" in system
    assert '{"code": "<emne code>"' in system  # format braces survive .format()


def test_prompt_has_text_and_numbered_candidates():
    prompt = build_prompt("  Ansøgning om carport  ", CANDIDATES)
    assert "<tekst>\nAnsøgning om carport\n</tekst>" in prompt
    assert "1. 02.34.02 Byggetilladelse (Byggeri > Byggesagsbehandling)" in prompt
    assert "2. 02.34.00" in prompt


def test_load_handlingsfacetter_roundtrip(tmp_path):
    import json
    from dataclasses import asdict

    actions = parse_handlingsfacetter(FIXTURES / "handlingsfacetter_sample.xml")
    path = tmp_path / "facets.jsonl"
    path.write_text(
        "".join(json.dumps(asdict(a)) + "\n" for a in actions), encoding="utf-8"
    )
    assert load_handlingsfacetter(path) == actions
