# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

KLE classifier: a Vue 3 frontend (`frontend/`) and a FastAPI backend (`backend/`). Both are currently minimal hello-world scaffolds. The planned direction (from the dependencies and an earlier prototype) is suggesting KLE codes for a piece of text, e.g. `02.34.02 Garager, carporte, udhuse`, using `sentence-transformers` embeddings.

## How the two halves connect

- The Vite dev server (port 5173) proxies every `/api/*` request to the backend at `http://localhost:8000` (`frontend/vite.config.ts`). The frontend should call relative `/api/...` URLs; no CORS setup is needed in development.
- Therefore all backend routes must live under the `/api` prefix (e.g. `GET /api/hello` in `backend/app/main.py`).

## Backend (`backend/`)

Python 3.12 virtualenv at `backend/.venv` (VS Code is pointed at it via the root `.vscode/settings.json`). Activate it before running anything, or imports like `fastapi` will fail.

```sh
cd backend
source .venv/bin/activate
pip install -r requirements-dev.txt   # runtime deps + pytest, httpx, ruff
uvicorn app.main:app --reload         # serves on :8000
pytest                                # tests in backend/tests/
pytest tests/test_health.py::test_health
ruff check . && ruff format .
```

`requirements.txt` holds unpinned top-level deps; `requirements.lock.txt` is the pinned set. `pytest.ini` puts `backend/` on the import path, so tests import the app as `from app.main import app` and use FastAPI's `TestClient`.

## Frontend (`frontend/`)

Vue 3 + TypeScript + Vite, with Vue Router and Pinia registered in `src/main.ts`. Node `^22.18.0 || >=24.12.0`.

```sh
cd frontend
npm install
npm run dev                  # Vite dev server on :5173
npm run build                # vue-tsc type-check + vite build
npm run type-check
npm run test:unit            # Vitest (watch mode); add `-- --run` for a single run
npx vitest run src/__tests__/App.spec.ts      # single test file
npx vitest run -t "mounts renders properly"   # single test by name
npm run lint                 # oxlint, then eslint (both with --fix)
npm run format               # prettier on src/
```

- Tests live in `__tests__/` folders next to the code and run in jsdom.
- Linting runs oxlint first, then ESLint with oxlint-covered rules disabled (`eslint-plugin-oxlint`); Prettier formatting is kept out of ESLint.
- Style: Prettier with no semicolons, single quotes, 100-char lines; 2-space indent.
- Use relative imports; there is no `@/` path alias.

## Repo notes

- A pre-commit hook (`.pre-commit-config.yaml`) auto-fixes lint and formatting on staged files: ruff check/format for `backend/`, oxlint + eslint for frontend code, prettier for `frontend/src/`. `pre-commit` is installed from `backend/requirements-dev.txt`; run all hooks with `pre-commit run --all-files`. CI (`.github/workflows/ci.yml`) runs the same checks without fixing, plus type-check, tests and build.

- `backend/data/*` and `*.npy` are git-ignored: datasets and embedding files are local only.
