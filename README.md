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

## Frontend

Requires Node 22.18+ or 24.12+.

```sh
cd frontend
npm install    # first time only
npm run dev
```

The frontend runs at http://localhost:5173. Requests to `/api/...` are forwarded to the backend, so start the backend too.
