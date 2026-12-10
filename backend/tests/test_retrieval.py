import json

import pandas as pd
import pytest

from app.kle.subject_index import INFO_FILE
from app.services.retrieval import Retriever, Suggestion
from tests.fakes import fake_embed


def test_search_ranks_best_match_first(retriever):
    results = retriever.search("Ansøgning om byggetilladelse til sommerhuse", k=3)

    assert results[0].code == "02.34.02"
    assert results[0] == Suggestion(
        code="02.34.02",
        main_group="Byggeri",
        group="Byggesagsbehandling",
        title="Byggetilladelse",
        score=results[0].score,
    )
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)


def test_search_returns_at_most_k(retriever):
    assert len(retriever.search("byggeri", k=1)) == 1
    assert len(retriever.search("byggeri", k=20)) == 3  # the tiny index has 3 emner


def test_search_adds_query_prefix(tiny_index_dir):
    seen = []

    def spy(texts):
        seen.extend(texts)
        return fake_embed(texts)

    Retriever.from_index(tiny_index_dir, embed=spy).search("byggeri", k=1)

    assert seen == ["query: byggeri"]


def test_from_index_rejects_mismatched_info(tiny_index_dir):
    info_path = tiny_index_dir / INFO_FILE
    info = json.loads(info_path.read_text(encoding="utf-8"))
    info["dimension"] = 999
    info_path.write_text(json.dumps(info), encoding="utf-8")

    with pytest.raises(ValueError, match="rebuild the index"):
        Retriever.from_index(tiny_index_dir, embed=fake_embed)


def test_rejects_hierarchy_that_is_not_three_levels():
    meta = pd.DataFrame(
        {"code": ["01.02.03"], "title": ["A > B"], "hierarchy": ["X > Y > A > B"]}
    )

    with pytest.raises(ValueError, match="01.02.03"):
        Retriever(fake_embed(["x"]), meta, fake_embed, "query: ")
