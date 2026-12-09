from pathlib import Path

import pytest

from app.documents import (
    UnreadableFile,
    UnsupportedFile,
    chunk_text,
    classify_document,
    extract_text,
)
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
