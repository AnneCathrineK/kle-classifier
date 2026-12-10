# KLE Classifier

A Vue frontend and a FastAPI backend.

## Run with Docker

```sh
docker compose up --build    # http://localhost:8090 (another port: KLE_PORT=9000 docker compose up)
```

The first start downloads the KLE data and the embedding model and builds the search index, which takes several minutes on CPU. Both are kept in the `kle-data` and `model-cache` volumes, so later starts take seconds. To refresh the KLE data, remove the volume: `docker compose down -v`.

The LLM step reads its `LLM_*` settings from `backend/.env`. Inside the container your `hf auth login` token isn't available: set `HF_TOKEN` in your shell before `docker compose up`. Without a token, `/api/classify` falls back to the top search result.

## Backend

Requires Python 3.12.

```sh
cd backend
python3 -m venv .venv          # first time only
source .venv/bin/activate
pip install -r requirements.txt   # first time only
uvicorn app.main:app --reload
```

The backend runs at http://localhost:8000. Check it with http://localhost:8000/api/health.

### KLE data

Download and parse the KLE data from [api.kle-online.dk](https://api.kle-online.dk/) (first time only, run from `backend/`):

```sh
python -m scripts.build_kle
```

The files are saved in `backend/data/`, which is not committed. Add `--refresh` to download a new KLE release.

### Subject index

Embed every KLE emne for search (run from `backend/` after the step above):

```sh
python -m scripts.build_index
```

This writes `backend/data/index/` (not committed). The first run downloads the embedding model (`intfloat/multilingual-e5-base`, about 1.1 GB); a build takes a few minutes on a laptop CPU. Rebuild the index whenever the KLE data is refreshed or the model is changed (`--model`), then restart the backend.

### Suggestions

With the index built, the backend loads it at startup (about 10 seconds) and suggests KLE emner for a text:

```sh
curl -X POST http://localhost:8000/api/suggest \
  -H 'Content-Type: application/json' \
  -d '{"text": "Ansøgning om byggetilladelse til carport", "k": 5}'
```

Each suggestion has `code`, `main_group`, `group`, `title` and `score`. Without an index the backend still starts, but `/api/suggest` answers 503.

### Classification

`POST /api/classify` (same body as `/api/suggest`) returns one emne with a handlingsfacet, a confidence, a reason and the next best search results as `alternatives` (`k` results in total). A language model (default `google/gemma-4-26B-A4B-it` via Hugging Face Inference Providers, billed to your HF credits) picks among the search results when enabled in `backend/.env`:

```sh
LLM_ENABLED=true
LLM_MODEL=google/gemma-4-26B-A4B-it   # any chat model served by Inference Providers
LLM_PROVIDER=auto                     # or a specific provider, e.g. deepinfra
LLM_TIMEOUT=10                        # seconds; after that the top search result is returned
LLM_CANDIDATES=30                     # search results the model chooses among
```

Sign in with `hf auth login` (or set `HF_TOKEN`); the token needs the "Make calls to Inference Providers" permission. Without the LLM, or when it is slow or fails, the answer is the top search result with `"source": "search"`.

### Documents

`POST /api/classify-document` takes a PDF, DOCX or TXT file (up to 10 MB) and returns the most relevant KLE emner for the whole document (`suggestions`) and, when the LLM step is enabled, the model's choice among the top 30 with a handlingsfacet, confidence and reason (`classification`, otherwise `null`):

```sh
curl -F file=@backend/tests/fixtures/byggesag.txt -F k=5 http://localhost:8000/api/classify-document
```

Only the first 20,000 characters are used (`truncated: true` says so). Scanned PDFs without a text layer are rejected.

### Evaluation

Put a labelled evaluation set in `backend/data/eval_set.csv` (not committed) with the columns `text,code,action`, see `backend/tests/fixtures/eval_set_sample.csv`. Then, from `backend/`:

```sh
python -m scripts.evaluate --suggester app.evaluation.search:suggest           # embedding search
python -m scripts.evaluate --suggester app.evaluation.keyword_baseline:suggest  # simple baseline
python -m scripts.evaluate --suggester app.evaluation.classify:suggest          # search + LLM choice
```

The last one needs `LLM_ENABLED=true` and makes one LLM call per example (billed to your Hugging Face credits); its top-1 accuracy is the LLM's.

## Frontend

Requires Node 22.18+ or 24.12+.

```sh
cd frontend
npm install    # first time only
npm run dev
```

The frontend runs at http://localhost:5173. Requests to `/api/...` are forwarded to the backend, so start the backend too.
