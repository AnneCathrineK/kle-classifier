from pathlib import Path

import pytest

from app.api.deps import get_actions, get_llm, get_llm_settings
from app.core.config import LLMSettings
from app.kle.parser import parse_handlingsfacetter
from app.main import app
from app.services.documents import (
    UnreadableFile,
    UnsupportedFile,
    chunk_text,
    classify_document,
    extract_text,
)
from app.services.llm import FakeLLM, LLMError
from tests.fakes import make_docx, make_pdf

FIXTURE = Path(__file__).parent / "fixtures" / "byggesag.txt"  # fictitious application
TEXT = FIXTURE.read_text(encoding="utf-8")

FILES = {
    "byggesag.txt": TEXT.encode("utf-8"),
    "byggesag.docx": make_docx(TEXT),
    "byggesag.pdf": make_pdf(TEXT),
}


@pytest.mark.parametrize("filename", FILES)
def test_extracts_the_text(filename):
    assert extract_text(filename, FILES[filename]).split() == TEXT.split()


def test_extension_is_case_insensitive():
    assert "carport" in extract_text("BYGGESAG.TXT", FILES["byggesag.txt"])


def test_txt_falls_back_to_windows_encoding():
    assert extract_text("a.txt", "Ansøgning".encode("cp1252")) == "Ansøgning"


def test_rejects_unsupported_types():
    with pytest.raises(UnsupportedFile):
        extract_text("byggesag.odt", b"...")


@pytest.mark.parametrize("filename", ["broken.pdf", "broken.docx"])
def test_broken_files_are_unreadable(filename):
    with pytest.raises(UnreadableFile):
        extract_text(filename, b"not really a document")


def test_chunks_respect_the_size_and_keep_every_word():
    chunks = chunk_text(TEXT, size=100)
    assert len(chunks) > 1
    assert all(len(c) <= 100 for c in chunks)
    assert " ".join(chunks).split() == TEXT.split()


def test_chunk_keeps_a_word_longer_than_the_size():
    assert chunk_text("kort " + "x" * 50, size=10) == ["kort", "x" * 50]


def test_classify_document_ranks_codes_over_all_chunks(retriever):
    result = classify_document(TEXT, retriever, k=2, chunk_size=200)

    assert result.chunks > 1
    assert result.truncated is False
    assert result.characters == len(TEXT)
    assert result.suggestions[0].code == "02.34.02"  # Byggetilladelse
    assert len(result.suggestions) == 2
    assert all(1 <= s.hits <= result.chunks for s in result.suggestions)


def test_classify_document_truncates_long_text(retriever):
    result = classify_document(TEXT * 10, retriever, max_chars=500, chunk_size=200)

    assert result.truncated is True
    assert result.chunks == 3


ACTIONS = parse_handlingsfacetter(
    Path(__file__).parent / "fixtures" / "handlingsfacetter_sample.xml"
)


def answer(code):
    return (
        f'{{"code": "{code}", "action": "G01", "confidence": "medium", '
        f'"reason": "Dokumentet handler om det."}}'
    )


class FailingLLM:
    def complete(self, system, prompt):
        raise LLMError("boom")


def test_without_llm_there_is_no_classification(retriever):
    assert classify_document(TEXT, retriever).classification is None


def test_llm_chooses_among_the_document_candidates(retriever):
    plain = classify_document(TEXT, retriever, k=2, chunk_size=200)
    last = plain.suggestions[-1].code  # not the search's first choice
    llm = FakeLLM(answer(last))
    result = classify_document(
        TEXT, retriever, k=2, chunk_size=200, llm=llm, actions=ACTIONS
    )

    c = result.classification
    assert (c.code, c.action, c.confidence, c.source) == (last, "G01", "medium", "llm")
    _, prompt = llm.calls[0]
    assert "Eksempelvej 1" in prompt  # the document text itself
    assert result.suggestions == plain.suggestions  # the search ranking is unchanged


def test_document_falls_back_to_the_top_search_result(retriever):
    result = classify_document(TEXT, retriever, llm=FailingLLM(), actions=ACTIONS)
    c = result.classification
    assert (c.code, c.source, c.confidence) == ("02.34.02", "search", "low")


def test_endpoint_returns_the_llm_choice(client):
    app.dependency_overrides[get_llm] = lambda: FakeLLM(answer("02.34.02"))
    app.dependency_overrides[get_actions] = lambda: ACTIONS
    app.dependency_overrides[get_llm_settings] = lambda: LLMSettings(_env_file=None)
    response = client.post(
        "/api/classify-document",
        files={"file": ("byggesag.txt", FILES["byggesag.txt"])},
    )

    assert response.status_code == 200
    assert response.json()["classification"] == {
        "code": "02.34.02",
        "main_group": "Byggeri",
        "group": "Byggesagsbehandling",
        "title": "Byggetilladelse",
        "action": "G01",
        "action_title": "Generelle sager",
        "confidence": "medium",
        "reason": "Dokumentet handler om det.",
        "source": "llm",
    }


@pytest.mark.parametrize("filename", FILES)
def test_endpoint_accepts_each_format(client, filename):
    response = client.post(
        "/api/classify-document",
        files={"file": (filename, FILES[filename])},
        data={"k": "2"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["filename"] == filename
    assert body["truncated"] is False
    assert body["chunks"] == 1
    assert body["suggestions"][0]["code"] == "02.34.02"
    assert body["classification"] is None
    assert set(body["suggestions"][0]) == {
        "code",
        "main_group",
        "group",
        "title",
        "score",
        "hits",
    }


@pytest.mark.parametrize(
    ("filename", "content", "status"),
    [
        ("byggesag.odt", b"...", 415),
        ("broken.pdf", b"not a pdf", 422),
        ("empty.txt", b"  \n ", 422),
    ],
)
def test_endpoint_errors(client, filename, content, status):
    response = client.post(
        "/api/classify-document", files={"file": (filename, content)}
    )
    assert response.status_code == status
    assert response.json()["detail"]


def test_endpoint_rejects_too_large_files(client, monkeypatch):
    monkeypatch.setattr("app.api.documents.MAX_BYTES", 10)
    response = client.post(
        "/api/classify-document",
        files={"file": ("byggesag.txt", FILES["byggesag.txt"])},
    )
    assert response.status_code == 413


def test_endpoint_without_index_returns_503(client_without_data):
    response = client_without_data.post(
        "/api/classify-document",
        files={"file": ("byggesag.txt", FILES["byggesag.txt"])},
    )
    assert response.status_code == 503
