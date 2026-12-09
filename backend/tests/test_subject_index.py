import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.kle.parser import parse_emneplan
from app.kle.subject_index import (
    INFO_FILE,
    META_FILE,
    VECS_FILE,
    build_documents,
    index_info,
    is_stale,
    load_entries,
    save_index,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def entries():
    return parse_emneplan(FIXTURES / "emneplan_sample.xml")


def test_one_document_per_emne_with_hierarchy(entries):
    docs = build_documents(entries)

    assert [d.code for d in docs] == ["02.34.00", "02.34.09", "02.34.02"]
    byggetilladelse = docs[2]
    assert (
        byggetilladelse.hierarchy == "Byggeri > Byggesagsbehandling > Byggetilladelse"
    )
    assert byggetilladelse.document == (
        "Byggeri > Byggesagsbehandling > Byggetilladelse\n"
        "Stikord: Ansøgning om byggetilladelse; Sommerhuse, byggetilladelse\n"
        "Emnet dækker sager om byggetilladelse."
    )


def test_document_without_keywords_or_guidance(entries):
    doc = build_documents(entries)[0]

    assert (
        doc.document
        == "Byggeri > Byggesagsbehandling > Byggesagsbehandling i almindelighed"
    )


def test_load_entries_reads_build_kle_output(tmp_path, entries):
    path = tmp_path / "kle_emneplan.jsonl"
    path.write_text(
        "".join(json.dumps(asdict(e), ensure_ascii=False) + "\n" for e in entries),
        encoding="utf-8",
    )

    assert load_entries(path) == entries


def test_save_index_writes_aligned_files(tmp_path, entries):
    docs = build_documents(entries)
    vectors = np.eye(len(docs), 4, dtype=np.float64)
    source = tmp_path / "kle_emneplan.jsonl"
    source.write_text("{}\n", encoding="utf-8")
    info = index_info(
        model="fake-model",
        query_prefix="query: ",
        passage_prefix="passage: ",
        vectors=vectors,
        source=source,
        max_seq_length=512,
        truncated=0,
    )

    save_index(tmp_path / "index", docs, vectors, info)

    saved_vecs = np.load(tmp_path / "index" / VECS_FILE)
    meta = pd.read_parquet(tmp_path / "index" / META_FILE)
    saved_info = json.loads(
        (tmp_path / "index" / INFO_FILE).read_text(encoding="utf-8")
    )
    assert saved_vecs.dtype == np.float32
    assert saved_vecs.shape == (3, 4)
    assert meta["code"].tolist() == [d.code for d in docs]
    assert saved_info["model"] == "fake-model"
    assert saved_info["dimension"] == 4
    assert saved_info["count"] == 3


def test_save_index_rejects_mismatched_lengths(tmp_path, entries):
    docs = build_documents(entries)

    with pytest.raises(ValueError, match="3 documents but 2 vectors"):
        save_index(tmp_path, docs, np.zeros((2, 4)), {})


def _index_built_from(source: Path, out: Path, entries) -> Path:
    docs = build_documents(entries)
    vectors = np.eye(len(docs), 4)
    info = index_info(
        model="fake-model",
        query_prefix="query: ",
        passage_prefix="passage: ",
        vectors=vectors,
        source=source,
        max_seq_length=512,
        truncated=0,
    )
    save_index(out, docs, vectors, info)
    return out


def test_index_is_not_stale_for_its_own_source(tmp_path, entries):
    source = tmp_path / "kle_emneplan.jsonl"
    source.write_text('{"code": "02"}\n', encoding="utf-8")
    index_dir = _index_built_from(source, tmp_path / "index", entries)

    assert not is_stale(index_dir, source)


def test_index_is_stale_after_the_source_changes(tmp_path, entries):
    source = tmp_path / "kle_emneplan.jsonl"
    source.write_text('{"code": "02"}\n', encoding="utf-8")
    index_dir = _index_built_from(source, tmp_path / "index", entries)

    # A new KLE release adds a code.
    source.write_text('{"code": "02"}\n{"code": "03"}\n', encoding="utf-8")

    assert is_stale(index_dir, source)
