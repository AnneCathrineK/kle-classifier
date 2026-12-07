import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_suggest_returns_ranked_suggestions(client):
    response = client.post(
        "/api/suggest", json={"text": "Ansøgning om byggetilladelse", "k": 2}
    )

    assert response.status_code == 200
    suggestions = response.json()["suggestions"]
    assert len(suggestions) == 2
    assert suggestions[0] == {
        "code": "02.34.02",
        "main_group": "Byggeri",
        "group": "Byggesagsbehandling",
        "title": "Byggetilladelse",
        "score": suggestions[0]["score"],
    }
    assert suggestions[0]["score"] >= suggestions[1]["score"]


def test_suggest_defaults_to_five(client):
    response = client.post("/api/suggest", json={"text": "byggeri"})

    assert response.status_code == 200
    assert len(response.json()["suggestions"]) == 3  # only 3 emner in the tiny index


@pytest.mark.parametrize(
    "body",
    [
        {"text": ""},
        {"text": "   "},
        {"k": 5},
        {"text": "byggeri", "k": 0},
        {"text": "byggeri", "k": 21},
    ],
)
def test_suggest_rejects_invalid_input(client, body):
    assert client.post("/api/suggest", json=body).status_code == 422


def test_suggest_without_index_returns_503():
    app.state.retriever = None
    response = TestClient(app).post("/api/suggest", json={"text": "byggeri"})

    assert response.status_code == 503
    assert "build_index" in response.json()["detail"]
