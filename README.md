# KLE Classifier

A Vue frontend and a FastAPI backend.

## Backend

Requires Python 3.12.

```sh
cd backend
python3 -m venv .venv          # first time only
source .venv/bin/activate
pip install -r requirements.txt   # first time only
uvicorn app.main:app --reload
```

The backend runs at http://localhost:8000. Try http://localhost:8000/api/hello.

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

This writes `backend/data/index/` (not committed). The first run downloads the embedding model (`intfloat/multilingual-e5-base`, about 1.1 GB); a build takes a few minutes on a laptop CPU. Rebuild the index whenever the KLE data is refreshed or the model is changed (`--model`).

### Evaluation

Put a labelled evaluation set in `backend/data/eval_set.csv` (not committed) with the columns `text,code,action`, see `backend/tests/fixtures/eval_set_sample.csv`. Then, from `backend/`:

```sh
python -m scripts.evaluate --suggester app.kle.keyword_baseline:suggest
```

## Frontend

Requires Node 22.18+ or 24.12+.

```sh
cd frontend
npm install    # first time only
npm run dev
```

The frontend runs at http://localhost:5173. Requests to `/api/...` are forwarded to the backend, so start the backend too.
