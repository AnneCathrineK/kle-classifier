from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_catalog, get_retriever
from app.kle.catalog import SubjectCatalog
from app.kle.parser import parse_emneplan
from app.kle.subject_index import build_documents, index_info, save_index
from app.main import app
from app.services.retrieval import Retriever
from tests.fakes import fake_embed

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def tiny_index_dir(tmp_path):
    """A real index on disk, built from the 3 emner in the sample XML with fake_embed."""
    source = FIXTURES / "emneplan_sample.xml"
    docs = build_documents(parse_emneplan(source))
    vectors = fake_embed(["passage: " + d.document for d in docs])
    info = index_info(
        model="fake",
        query_prefix="query: ",
        passage_prefix="passage: ",
        vectors=vectors,
        source=source,
        max_seq_length=512,
        truncated=0,
    )
    save_index(tmp_path / "index", docs, vectors, info)
    return tmp_path / "index"


@pytest.fixture
def retriever(tiny_index_dir):
    return Retriever.from_index(tiny_index_dir, embed=fake_embed)


@pytest.fixture
def catalog():
    return SubjectCatalog(parse_emneplan(FIXTURES / "emneplan_sample.xml"))


@pytest.fixture
def client(retriever, catalog):
    """API client with the sample data. Lifespan doesn't run, so no real model is loaded."""
    app.dependency_overrides[get_retriever] = lambda: retriever
    app.dependency_overrides[get_catalog] = lambda: catalog
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def client_without_data():
    """API client as if the server started without KLE data or an index."""
    app.state.retriever = None
    app.state.catalog = None
    yield TestClient(app)
    del app.state.retriever, app.state.catalog
