"""Build the KLE subject embedding index.

Run from backend/ after `python -m scripts.build_kle`:
    python -m scripts.build_index
    python -m scripts.build_index --model intfloat/multilingual-e5-small

Writes data/index/subject_vecs.npy, subject_meta.parquet and index_info.json.
The model is downloaded from Hugging Face the first time and cached afterwards.
"""

import argparse
import time
from pathlib import Path

from app.core.config import EMNEPLAN_FILE, INDEX_DIR
from app.kle.subject_index import (
    INFO_FILE,
    build_documents,
    index_info,
    is_stale,
    load_entries,
    save_index,
)

DEFAULT_MODEL = "intfloat/multilingual-e5-base"
# E5 models expect these prefixes; queries must use "query: " to match.
QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--source", type=Path, default=EMNEPLAN_FILE)
    parser.add_argument("--out", type=Path, default=INDEX_DIR)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument(
        "--if-stale",
        action="store_true",
        help="only build if the index is missing or was built from another version "
        "of --source (used by docker-entrypoint.sh)",
    )
    args = parser.parse_args()
    if not args.source.exists():
        parser.error(
            f"{args.source} not found; run `python -m scripts.build_kle` first"
        )

    if args.if_stale and (args.out / INFO_FILE).exists():
        if not is_stale(args.out, args.source):
            print(f"Index in {args.out} is up to date with {args.source.name}")
            return
        print(f"Index was built from another version of {args.source.name}; rebuilding")

    docs = build_documents(load_entries(args.source))
    print(f"Built {len(docs)} subject documents from {args.source.name}")

    # Imported here so --help and argument errors don't wait for torch to load.
    from sentence_transformers import SentenceTransformer

    print(f"Loading {args.model} ...")
    model = SentenceTransformer(args.model)
    texts = [PASSAGE_PREFIX + d.document for d in docs]

    token_counts = [
        len(ids) for ids in model.tokenizer(texts, verbose=False)["input_ids"]
    ]
    truncated = sum(n > model.max_seq_length for n in token_counts)
    print(
        f"{truncated} of {len(texts)} documents exceed {model.max_seq_length} tokens "
        "and will be cut short (guidance text is last, so it is cut first)"
    )

    start = time.perf_counter()
    vectors = model.encode(
        texts,
        batch_size=args.batch_size,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=True,
    )
    print(f"Embedded in {time.perf_counter() - start:.0f} s")

    info = index_info(
        model=args.model,
        query_prefix=QUERY_PREFIX,
        passage_prefix=PASSAGE_PREFIX,
        vectors=vectors,
        source=args.source,
        max_seq_length=model.max_seq_length,
        truncated=truncated,
    )
    save_index(args.out, docs, vectors, info)
    print(f"Saved index ({info['count']} x {info['dimension']}) to {args.out}")


if __name__ == "__main__":
    main()
