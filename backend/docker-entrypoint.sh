#!/bin/sh
# Build the KLE data and search index on first start; they are kept in the data volume.
set -e

if [ ! -f data/kle_emneplan.jsonl ] || [ ! -f data/kle_handlingsfacetter.jsonl ]; then
  echo "First start: downloading the KLE data..."
  python -m scripts.build_kle
fi

if [ ! -f data/index/index_info.json ]; then
  echo "First start: building the search index (downloads the model, takes a few minutes)..."
  python -m scripts.build_index
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
