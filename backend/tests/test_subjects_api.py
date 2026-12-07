from fastapi.testclient import TestClient

from app.kle.catalog import Crumb
from app.main import app


def test_catalog_builds_breadcrumb_from_parents(catalog):
    detail = catalog.get("02.34.02")

    assert detail.breadcrumb == [
        Crumb("02", "Byggeri"),
        Crumb("02.34", "Byggesagsbehandling"),
        Crumb("02.34.02", "Byggetilladelse"),
    ]
    assert detail.description == "Emnet dækker sager om byggetilladelse."


def test_catalog_unknown_code(catalog):
    assert catalog.get("99.99.99") is None


def test_get_subject(client):
    response = client.get("/api/subjects/02.34.02")

    assert response.status_code == 200
    assert response.json() == {
        "code": "02.34.02",
        "title": "Byggetilladelse",
        "breadcrumb": [
            {"code": "02", "title": "Byggeri"},
            {"code": "02.34", "title": "Byggesagsbehandling"},
            {"code": "02.34.02", "title": "Byggetilladelse"},
        ],
        "description": "Emnet dækker sager om byggetilladelse.",
    }


def test_get_group_has_shorter_breadcrumb(client):
    response = client.get("/api/subjects/02.34")

    assert [c["code"] for c in response.json()["breadcrumb"]] == ["02", "02.34"]


def test_subject_without_description(client):
    assert client.get("/api/subjects/02.34.00").json()["description"] == ""


def test_unknown_subject_returns_404(client):
    response = client.get("/api/subjects/99.99.99")

    assert response.status_code == 404
    assert "99.99.99" in response.json()["detail"]


def test_subjects_without_data_returns_503():
    app.state.catalog = None
    response = TestClient(app).get("/api/subjects/02.34.02")

    assert response.status_code == 503
    assert "build_kle" in response.json()["detail"]
