#!/bin/sh
# Build the KLE data and search index on first start; they are kept in the data volume.
set -e

if [ ! -f data/kle_emneplan.jsonl ] || [ ! -f data/kle_handlingsfacetter.jsonl ]; then
  echo "First start: downloading the KLE data..."
  python -m scripts.build_kle
fi

# Builds the index when it is missing (first start: downloads the model, takes a few
# minutes) or was built from an older KLE file, e.g. after
# `docker compose run backend python -m scripts.build_kle --refresh`. Otherwise a no-op.
python -m scripts.build_index --if-stale

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
