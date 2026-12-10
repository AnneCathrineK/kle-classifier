# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

KLE classifier: suggests KLE emne codes for a piece of text, e.g. `02.34.02 Byggetilladelse`, using `sentence-transformers` embeddings. FastAPI backend (`backend/`) serves `POST /api/suggest`; the Vue 3 frontend (`frontend/`) is a search-as-you-type field over it.

Backend layout (`backend/app/`): `main.py` (app + lifespan), `api/` (routers, `deps.py`, shared `schemas.py`; HTTP only), `services/` (search, classification, documents, LLM client, prompts), `kle/` (KLE data: models, parser, catalog, subject index), `core/config.py` (paths and settings), `evaluation/` (suggesters for `scripts/evaluate.py`; not used by the API). Routers call services; services never import from `api/` or `evaluation/`.

## KLE data pipeline

- Source: `https://api.kle-online.dk/resources/kle/emneplan` and `/handlingsfacetter` (XML, one document each). This is a public API: download once and work from local files; never call it from the app or tests.
- `python -m scripts.build_kle` (from `backend/`) downloads to `data/raw/*.xml` only if missing (`--refresh` to re-download), then writes `data/kle_emneplan.jsonl` and `data/kle_handlingsfacetter.jsonl`. All of `data/` is git-ignored.
- `app/kle/parser.py` is pure (local file in, dataclasses from `app/kle/models.py` out). Emneplan is flattened to hovedgruppe (`02`) → gruppe (`02.34`) → emne (`02.34.02`) entries with `parent_code` links.
- Data quirks the parser handles: titles and keywords carry editorial notes in square brackets (`[=Emne]`, `[udgår 2027]`, `[jobcenter-fagsystemsag]`, one unclosed `[=Emne`); one rule strips every bracket note and none are stored. Each code's own title also reappears among its keywords and is dropped. Guidance (`VejledningTekst`) is HTML embedded in the XML.
- Deliberately simple: KLE is updated yearly, and the owner prefers re-fetching and comparing lists a few times a year over handling edge cases in code. Don't add special handling for individual tags or codes without asking.
- Tests use the small hand-written XML files in `tests/fixtures/`.

## Subject index

- `python -m scripts.build_index` (from `backend/`) builds one document per emne (`hierarchy > path > title`, then `Stikord: ...`, then guidance; ordered so the model's 512-token limit cuts guidance first), embeds it and writes `data/index/subject_vecs.npy` (float32, L2-normalised, cosine = dot product), `subject_meta.parquet` (code, title, hierarchy, document; same row order) and `index_info.json`.
- `index_info.json` is the source of truth for querying: model name, `query_prefix`/`passage_prefix` (E5 models need `query: ` / `passage: `), dimension, and a hash of the source JSONL (`source_sha256`). Don't add a separate config for the model name.
- Stale index: `subject_index.is_stale(index_dir, source)` compares that hash with the JSONL as it is now. At startup the app logs a warning when the index doesn't match `data/kle_emneplan.jsonl` (e.g. after `build_kle --refresh`) but still serves it; `build_index --if-stale` rebuilds only when the index is missing or stale (used by `docker-entrypoint.sh`). Changing the model is not detected; rebuild by hand.
- Default model `intfloat/multilingual-e5-base` (chosen for Danish quality vs. size). Document building and saving live in `app/kle/subject_index.py` and are tested without a model; only the script loads sentence-transformers.

## Suggestions (retrieval + API)

- `app/services/retrieval.py`: `Retriever.from_index(dir, embed=None)` loads the three index files and, unless an `embed` function is passed, the model named in `index_info.json`. `search(text, k)` prepends `query_prefix`, embeds, and ranks all emner by dot product (no ANN library; ~2,400 rows). `main_group`/`group` titles come from splitting `hierarchy` on `" > "` (checked at load time to be exactly 3 parts).
- No expiry filtering: the KLE file only holds valid codes, and yearly refreshes drop expired ones (owner's decision).
- Configuration: `app/core/config.py` holds every data path (`DATA_DIR`, `RAW_DIR`, `EMNEPLAN_FILE`, `HANDLINGSFACETTER_FILE`, `INDEX_DIR`, `EVAL_SET_FILE`) and the environment settings (`AppSettings` with `LOG_LEVEL`, `LLMSettings`; read from the environment or `backend/.env`, located via `BACKEND_DIR` so it works from any working directory). App code and scripts import paths from there; don't build `data/` paths from `__file__` elsewhere.
- Logging: `app/main.py` calls `logging.basicConfig` (timestamp, level, logger name) with third-party loggers at WARNING and the app's own (`app.*`) at `LOG_LEVEL` (default INFO). uvicorn keeps its own `INFO:` lines. Use `logging.getLogger(__name__)` in app modules; scripts use `print`.
- API layout: `app/main.py` only creates the app, runs the lifespan (loads catalog and retriever into `app.state` once at startup, plus one warm-up search), includes routers and serves `/api/health`. Each feature is an `APIRouter` in `app/api/<feature>.py` (prefix `/api`) with its own request/response models; models used by more than one router (`SuggestionOut`, `ClassificationOut`) live in `app/api/schemas.py`, and routers never import from each other. Response models inherit `schemas.ResponseModel` (`from_attributes=True`), so endpoints build them straight from the app's dataclasses and models (`SubjectOut.model_validate(detail)`, `SuggestResponse(suggestions=results)`) instead of copying fields. Endpoints get startup data through `app/api/deps.py` (`RetrieverDep`, `CatalogDep`), which answer 503 with a build hint when the data is missing; never read `app.state` in an endpoint. New feature → new router file + `app.include_router(...)`.
- `POST /api/suggest` (`app/api/suggest.py`): if `data/index/` is missing the app still starts and the endpoint returns 503. Request `{text, k=5}` (`k` 1–20, blank text → 422); response `{suggestions: [{code, main_group, group, title, score}]}`.
- `GET /api/subjects/{code}` (`app/api/subjects.py`) → `{code, title, breadcrumb: [{code, title}], description}` for any level (hovedgruppe first, the code itself last; `description` is the guidance text, may be empty). Served by `app/kle/catalog.py:SubjectCatalog`, loaded in lifespan from `data/kle_emneplan.jsonl` (not the index, whose metadata has no separate guidance). Unknown code → 404, missing data → 503. Test fixture `catalog` builds it from the sample XML.
- Tests never load a real model: `tests/fakes.py:fake_embed` (hashed bag of words, normalised) and `tests/conftest.py` fixtures `tiny_index_dir` (3 emner from the sample XML), `retriever`, `catalog`, `client` (injects them via `app.dependency_overrides`, cleared afterwards) and `client_without_data` (for the 503 paths). `TestClient` is used without `with`, so lifespan doesn't run and no real model is loaded.

## Documents

- `POST /api/classify-document` (`app/api/documents.py`, multipart: `file`, optional form field `k` 1–20, default 5) → `{filename, characters, chunks, truncated, suggestions: [{code, main_group, group, title, score, hits}], classification}`. `suggestions` is the search ranking; `classification` (`{code, main_group, group, title, action, action_title, confidence, reason, source}`, like `/api/classify` without alternatives) is the LLM's choice, `null` when the LLM step is off. Same deps as `/api/classify`. Errors in Danish: 415 unsupported type, 422 unreadable or no text (e.g. scanned PDF), 413 over 10 MB, 503 no index.
- `app/services/documents.py`: `extract_text(filename, data)` by extension (`.pdf` via pypdf, `.docx` via python-docx incl. table cells, `.txt` as UTF-8 with cp1252 fallback); `chunk_text` splits on whitespace into ≤1,000-character chunks; `classify_document` cuts the text at 20,000 characters, searches every chunk in one batch (`Retriever.search_many`, top 10 per chunk) and ranks codes by their best score; `hits` = chunks the code appeared in. With an LLM it searches each chunk's top `llm_candidates` (30) instead of 10 and passes the cut text plus the top 30 ranked codes to `app.services.classify:choose` (shared with `classify`; falls back to the top code with `source: "search"`). `hits` and `suggestions` still count only each chunk's top 10, so they are identical with or without the LLM. Search alone often ranks an unrelated code first for documents (e.g. 09.17.01 husdyrbrug for the carport fixture); in a 4-document test the LLM picked the right code every time, ~2 s each.
- Tests: the fictitious `tests/fixtures/byggesag.txt` is the only document fixture; `tests/fakes.py:make_docx`/`make_pdf` build the other formats from it at test time (no binary fixtures in git).

## LLM step

- `app/services/llm.py`: `LLMClient` protocol (`complete(system, prompt) -> str`), `HuggingFaceLLM` (`huggingface_hub.InferenceClient` via Inference Providers, default `google/gemma-4-26B-A4B-it` (chosen over `Qwen/Qwen3.5-9B` for its EuroEval Danish score and a side-by-side test), `temperature=0.2`, thinking turned off with `extra_body={"reasoning": {"enabled": false}}` (the HF router ignores model cards' `chat_template_kwargs`; without the switch Qwen3.5 spent the whole `max_tokens` thinking), `response_format={"type": "json_object"}` (without it Qwen3.5 often dropped the closing `}`), and any inline `<think>` block stripped; raises `LLMError` on HTTP errors incl. 402 no credits, timeouts or `finish_reason == "length"`). `LLMSettings` (in `app/core/config.py`) reads `LLM_ENABLED` (default false), `LLM_MODEL`, `LLM_PROVIDER` (default `auto`), `LLM_TIMEOUT` and `LLM_CANDIDATES` (default 30) from the environment or `backend/.env`; `create_llm()` returns `None` when disabled. Credentials come from `HF_TOKEN` or `hf auth login`; the token needs the Inference Providers permission and the account needs credits.
- `app/services/prompts.py`: `build_system(actions)` (instructions, JSON answer format `{code, action, reason}`, all handlingsfacetter; identical for every request) and `build_prompt(text, candidates)` (the text in `<tekst>` tags plus numbered retrieval candidates). Handlingsfacetter load via `app/kle/catalog.py:load_handlingsfacetter`.
- `app/services/classify.py:classify(text, retriever, llm, actions, k, timeout)` → `Classification{code, main_group, group, title, action, action_title, confidence (high/medium/low), reason, source ("llm"/"search"), alternatives}`. The LLM chooses among the top `llm_candidates` search results (`LLM_CANDIDATES`, default 30), independent of `k`; the result is always `k` entries: the choice plus the best other search results (so a choice ranked below `k` doesn't push them out). 30 was measured on a 20-text eval set: 5 → 10/20 correct, 15 → 13/20, 30 → 15/20 at about the same speed, mainly because the right code often ranks 10–30. A model answer whose `code` carries the candidate's title (`"15.20.24 Fleksjob (...)"`) is reduced to the code. The LLM call runs in a thread pool with a hard `LLM_TIMEOUT` (default 10 s); the client also gets that timeout (it doesn't retry). Any other exception from the client is logged and also falls back. The answer is trusted only if `code` is a candidate; an unknown `action` becomes `null`. Disabled, slow, failing or invalid LLM → top search result with `confidence: "low"`, `source: "search"`.
- `POST /api/classify` (`app/api/classify.py`): request `{text, k=5}` like `/api/suggest` (`k` = results returned, not candidates shown to the LLM); alternatives use `SuggestionOut`. Deps `LLMDep` (may be `None`), `LLMSettingsDep`, `ActionsDep` (empty list if data missing); only a missing index gives 503.
- Tests never call the API: `tests/fakes.py:FakeLLM`, or `HuggingFaceLLM` with a stubbed `client`.

## Evaluation

- `python -m scripts.evaluate --suggester module:function [--eval-set path]` (from `backend/`) prints recall@5/10/20, top-1 accuracy per level (hovedgruppe/gruppe/emne, by code prefix) and latency (mean/p50/p95, after one untimed warm-up call).
- A suggester is any `suggest(text: str, k: int) -> list[str]` returning emne codes, best first. Suggesters live in `app/evaluation/`: `search:suggest` is the app's embedding search (`Retriever` on `data/index/`, loaded once per process), `keyword_baseline:suggest` a word-overlap baseline that real models should beat, and `classify:suggest` the `/api/classify` pipeline (the LLM's choice first, then search order; so top-1 accuracy measures the LLM, recall barely differs from search). `classify:suggest` uses the `LLM_*` settings, exits if `LLM_ENABLED` is off (it would only measure search), costs one LLM call per example plus a warm-up, and prints each fallback to search on stderr. Use it to compare models, prompts or `LLM_CANDIDATES`.
- Eval set: `data/eval_set.csv` (git-ignored, real data never committed) with columns `text,code,action`; `code` must be an emne (`NN.NN.NN`), `action` is a handlingsfacet like `G01` or empty. `action` is validated but not scored yet, since suggesters only return emne codes. Format example: `tests/fixtures/eval_set_sample.csv`.

## How the two halves connect

- The Vite dev server (port 5173) proxies every `/api/*` request to the backend at `http://localhost:8000` (`frontend/vite.config.ts`). The frontend should call relative `/api/...` URLs; no CORS setup is needed in development.
- Therefore all backend routes must live under the `/api` prefix (routers in `backend/app/api/` set `prefix="/api"`).

## Docker

- `docker compose up --build` → `http://localhost:8090` (`KLE_PORT` to change). Only nginx (`frontend/Dockerfile`, `frontend/nginx.conf`) publishes a port; it serves the built SPA and proxies `/api/` to `backend:8000`, mirroring the Vite proxy. `client_max_body_size` is set just above the 10 MB upload limit so the backend, not nginx, answers 413.
- `backend/docker-entrypoint.sh` runs `build_kle` only if its output is missing and `build_index --if-stale` (builds when the index is missing or older than the KLE file), then uvicorn. To pick up a new KLE release in Docker: `docker compose run --rm backend python -m scripts.build_kle --refresh`, then restart the backend; the entrypoint rebuilds the index. `data/` and the Hugging Face cache are named volumes; the frontend waits for the backend healthcheck (`/api/health`, long `start_period` for the first index build).
- The backend image installs `requirements.lock.txt` with the CPU-only torch index, like CI. LLM credentials only via `HF_TOKEN` (passed through from the shell); the host's `hf auth login` token is not available in the container.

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

Vue 3 + TypeScript + Vite, with Pinia registered in `src/main.ts`. Single page: `App.vue` is the whole UI and there is no vue-router (removed as unused; add it back with a `views/` folder if a second page is needed). Node `^22.18.0 || >=24.12.0`.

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
npm run generate-api         # after changing a backend response/request model; see below
```

- API types are generated: `npm run generate-api` runs `backend/scripts/export_openapi.py` (with `backend/.venv`; no data or server needed) into `src/api-generated/openapi.json`, then `openapi-typescript` into `src/api-generated/schema.d.ts`. Both files are committed and never edited by hand (excluded from Prettier, ESLint, oxlint and the pre-commit hooks). Run it whenever a backend model in `app/api/` changes, then fix what `npm run type-check` reports. CI fails when they're out of date: the backend job compares a fresh export with `openapi.json`, the frontend job regenerates `schema.d.ts` from it and compares. `types/kle.ts` gives the generated schemas the app's names (`Suggestion` = `SuggestionOut`, `Classification` = `ClassifyResponse`, ...) and holds the frontend-only types (`SubjectRef`, `Recommendation`); import API types from there, not from `api-generated/`. Field docs come from the backend's class docstrings and `Field(description=...)`.
- `openapi-typescript` 7 declares a TypeScript 5 peer; `overrides` in `package.json` points it at the project's TypeScript 6 (it works; checked when added). Remove the override once a release supports TS 6.

- Tests live in `__tests__/` folders next to the code and run in jsdom.
- Linting runs oxlint first, then ESLint with oxlint-covered rules disabled (`eslint-plugin-oxlint`); Prettier formatting is kept out of ESLint.
- Style: Prettier with no semicolons, single quotes, 100-char lines; 2-space indent.
- Use relative imports; there is no `@/` path alias.
- UI text is Danish; code, comments and tests are English.
- Styling: design tokens (colours, `--radius`, `--font-sans`) are CSS custom properties in `src/assets/main.css`, imported once in `main.ts`. Components keep their layout in `<style scoped>` and use `var(--...)`; don't hard-code colours, add a token instead. `main.css` also holds the shared message classes `.status` (loading/empty/secondary text) and `.error`; use them instead of redefining them per component.
- Suggestion flow: `components/SuggestField.vue` (combobox; 300 ms debounce, min 3 chars; ArrowUp/Down wrap, Enter or click selects and leaves the list open, Esc closes it) → `stores/classification.ts` (Pinia setup store: suggestions, loading, error, `searchedText`, `selected`; aborts the previous request and ignores stale responses) → `api/classifier.ts` (`suggest(text, k, signal)`, turns FastAPI `{detail}` errors into `Error` messages). `SuggestionList.vue`/`SuggestionItem.vue` render the listbox; the API types keep the backend's snake_case field names.
- Details panel: the field mirrors its highlighted row (hover or arrow keys; cleared on mouse leave and blur) into `classification.previewed`; `App.vue` shows `SubjectDetails.vue` for `selected ?? previewed`: a clicked emne stays until another is clicked, and a click elsewhere, Esc, new text or an upload deselects it. Clicks inside `[data-keep-selection]` (the rows and the details panel) don't deselect. `stores/subjects.ts` caches `getSubject(code)` results per code and shares in-flight requests, so browsing the list fetches each code at most once; failed codes are retried on the next load.
- Recommendation: 5 s after the last keystroke (`RECOMMEND_DELAY_MS`; each call costs credits), or at once with the "Søg" button or Enter with no highlighted row, `SuggestField.vue` calls `stores/recommendation.ts` (`recommend(text)`, aborts the previous request; cleared when the text changes) → `api/classifier.ts:classify`. There is one list: `rows` is the search results until the answer arrives, then the LLM's choice plus its alternatives. The handlingsfacet (`ActionLabel.vue`) stands once above the rows, because it goes for every row: it follows from the text, not the emne (in an 8-text test, asking again per emne never gave a different code, only the same or none). The highlight is stored as a code, so it follows its emne when the list changes. If the request fails, the search results stay. The LLM's choice gets the warning background when its `confidence` is `"low"`; the search fallback (`source: "search"`, also when the LLM is off) doesn't, as its confidence is always low; confidence and reason are otherwise not shown. Selecting sets `classification.selected` (type `SubjectRef`), which the details panel shows.
- Document upload: `DocumentUpload.vue` (a button that opens a hidden file input, `accept=".pdf,.docx,.txt"`, disabled while loading; emits `upload`) sits inside `SuggestField.vue`, between the text field and the list → `stores/document.ts` (`upload(file)`, aborts the previous upload; `toRecommendation` turns the response into a `Recommendation`, the same form as a text's: with `classification` the LLM's choice, and the other `suggestions` as alternatives (same count as without the LLM); without it the best search code first, the rest as alternatives, `source: "search"`; `truncated` makes the upload line say that only the start was read) → `api/classifier.ts:classifyDocument` (FormData, no Content-Type header).
- Text and document share the one list in `SuggestField.vue` (`result` = the document's, otherwise the text's). Only one is active at a time: uploading clears the text, its suggestions and pending LLM call (`onUpload`); typing clears the document and cancels its upload (`onInput`).
- Tests mock the API module with `vi.mock('../../api/classifier')`. Component tests fake only `setTimeout`/`clearTimeout` (`vi.useFakeTimers({ toFake: [...] })`), because `flushPromises` needs the real `setImmediate`.

## Notes / TODO

- **Data-exchange emner may be suggested by mistake.** Groups `15.62` (Dataudveksling - beskæftigelsesområdet) and `00.75` (Dataudveksling) contain emner meant for case systems reporting to Fælleskommunalt Sags- og Dokumentindeks, not for filing by hand. KL tagged them `[jobcenter-fagsystemsag]` / `[fagsystem-emne]`, but the parser strips all tags, so e.g. `15.62.10 Kontanthjælp` now looks like an ordinary emne and can compete with `32.24.04 Hjælp til forsørgelse (kontanthjælp mv.)`. They have no keywords, so they should rarely rank first. If they show up in suggestions, exclude the two groups in the classifier (not in the parser).
- **Refresh KLE data yearly.** KLE gets a new release about once a year (current: `UdgivelsesDato` 2026-11-01). Re-run `python -m scripts.build_kle --refresh` a couple of times a year, then `python -m scripts.build_index` (the app warns at startup until you do; Docker rebuilds by itself), and compare with the previous list for added, removed or renamed codes. Codes being phased out (`[udgår YYYY]`, stripped by the parser) disappear in later releases. Note that `--refresh` currently overwrites the previous download, so copy `data/raw/` first if you want to diff.

## Repo notes

- A pre-commit hook (`.pre-commit-config.yaml`) auto-fixes lint and formatting on staged files: ruff check/format for `backend/`, oxlint + eslint for frontend code, prettier for `frontend/src/`. `pre-commit` is installed from `backend/requirements-dev.txt`; run all hooks with `pre-commit run --all-files`. CI (`.github/workflows/ci.yml`) runs the same checks without fixing, plus type-check, tests and build.

- `backend/data/*` and `*.npy` are git-ignored: datasets and embedding files are local only.
