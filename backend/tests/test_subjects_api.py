from app.kle.catalog import HierarchyLevel


def test_catalog_builds_hierarchy_from_parents(catalog):
    detail = catalog.get("02.34.02")

    assert detail.hierarchy == [
        HierarchyLevel("02", "Byggeri"),
        HierarchyLevel("02.34", "Byggesagsbehandling"),
        HierarchyLevel("02.34.02", "Byggetilladelse"),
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
        "hierarchy": [
            {"code": "02", "title": "Byggeri"},
            {"code": "02.34", "title": "Byggesagsbehandling"},
            {"code": "02.34.02", "title": "Byggetilladelse"},
        ],
        "description": "Emnet dækker sager om byggetilladelse.",
    }


def test_get_group_has_shorter_hierarchy(client):
    response = client.get("/api/subjects/02.34")

    assert [c["code"] for c in response.json()["hierarchy"]] == ["02", "02.34"]


def test_subject_without_description(client):
    assert client.get("/api/subjects/02.34.00").json()["description"] == ""


def test_unknown_subject_returns_404(client):
    response = client.get("/api/subjects/99.99.99")

    assert response.status_code == 404
    assert "99.99.99" in response.json()["detail"]


def test_subjects_without_data_returns_503(client_without_data):
    response = client_without_data.get("/api/subjects/02.34.02")

    assert response.status_code == 503
    assert "build_kle" in response.json()["detail"]
