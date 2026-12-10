# CLAUDE.md

Guidance for Claude Code in this repository. Only what the code doesn't show: rules, decisions and pitfalls. Keep it short; field lists and flows belong in the code. Setup, API overview and user documentation are in `README.md`.

## Project

Suggests KLE emner (`02.34.02 Byggetilladelse`) and a handlingsfacet (`P19`) for a Danish case text or document. Embedding search finds candidates; an optional LLM picks one. FastAPI in `backend/`, Vue 3 in `frontend/`.

## Commands

Backend, from `backend/` with `.venv` activated (Python 3.12):

```sh
uvicorn app.main:app --reload                 # :8000
pytest                                        # one test: pytest tests/test_health.py::test_health
ruff check . && ruff format .
python -m scripts.build_kle                   # KLE data; --refresh downloads again
python -m scripts.build_index                 # search index
python -m scripts.evaluate --suggester app.evaluation.search:suggest
```

Frontend, from `frontend/`:

```sh
npm run dev                                   # :5173, proxies /api to :8000
npx vitest run                                # one file: npx vitest run src/__tests__/App.spec.ts
npm run type-check
npm run lint                                  # oxlint, then eslint, both with --fix
npm run format
npm run generate-api                          # after changing a model in backend/app/api/
```

A pre-commit hook fixes lint and formatting on staged files. CI runs the same checks plus tests, type-check and build, and fails if the generated API files are out of date.

## Backend (`backend/app/`)

- `api/` (HTTP only), `services/` (search, classification, documents, LLM), `kle/` (KLE data and index), `core/config.py` (paths and settings), `evaluation/` (suggesters for `scripts/evaluate.py`). Routers call services and never import from each other; services never import from `api/` or `evaluation/`.
- A new feature is a new router file with prefix `/api` (the Vite and nginx proxies forward only that). Models used by several routers go in `api/schemas.py`. Response models inherit `ResponseModel` and are built straight from the app's objects, not by copying fields.
- Endpoints get startup data through `api/deps.py`, never from `app.state`. The app starts without data; the endpoints then answer 503.
- Data paths and settings come from `core/config.py`; don't build `data/` paths elsewhere.
- Error messages shown to users are in Danish.
- `requirements.txt` holds the top-level dependencies, `requirements.lock.txt` the pinned set that CI and Docker install. Update both.

### KLE data and index

- api.kle-online.dk is a public API: download once and work from the local files. Never call it from the app or tests.
- Deliberately simple: the owner prefers re-fetching KLE a few times a year and comparing lists over handling edge cases in code. Don't add special handling of single tags or codes, or expiry filtering, without asking.
- The parser strips every note in square brackets from titles and keywords (`[=Emne]`, `[udgår 2027]`).
- `index_info.json` says which model and prefixes the index was built with, and queries follow it. Don't add a separate setting for the embedding model.
- The app warns at startup if the KLE file has changed since the index was built. A changed model isn't detected; rebuild by hand.
- `facet_keywords` (KLE keywords that point to a handlingsfacet) are parsed but not used yet. Kept on purpose: they may help the LLM choose a handlingsfacet.

### LLM step

- Off unless `LLM_ENABLED=true`. Runs on Hugging Face Inference Providers and costs credits, so keep test runs small.
- Model: `google/gemma-4-26B-A4B-it`, chosen over `Qwen/Qwen3.5-9B` for its EuroEval Danish score and a side-by-side test.
- It chooses among 30 search results because the right code often ranks 10–30. On 20 texts: 5 candidates → 10 correct, 15 → 13, 30 → 15, at about the same speed. `k` is only the number of results returned.
- The answer is used only if the code is one of the candidates. If the LLM is off, slow, fails or answers something invalid, the top search result is returned with `source: "search"`. The user always gets an answer.
- The handlingsfacet follows from the text, not the emne. On 8 texts, asking again per emne never gave a different one, only the same or none. It gave none at all for 5 of the 8; the prompt allows null.
- For documents, search alone often ranks an unrelated code first; the LLM picked the right one in 4 of 4 test documents.

### Tests

Tests never load a real model or call an API. Use the fixtures in `tests/conftest.py` and the fakes in `tests/fakes.py` (`fake_embed`, `FakeLLM`, `make_docx`, `make_pdf`). `TestClient` is used without `with`, so the lifespan doesn't run. All fixtures are fictitious; real case data is never committed (`backend/data/` is git-ignored).

## Frontend (`frontend/src/`)

- UI text is Danish; code, comments and tests are English.
- `SuggestField.vue` owns the text field, the upload and the one result list. Text and document are never active together: starting one clears the other.
- The LLM is called 5 s after the last keystroke (`RECOMMEND_DELAY_MS`), since each call costs credits.
- Details show the clicked emne, otherwise the highlighted one. A click outside `[data-keep-selection]` deselects.
- Only an unsure LLM choice gets the warning colour. The search fallback always has `confidence: "low"`, so check `source` too.
- Import API types from `types/kle.ts`, never from `api-generated/`, which is generated and not edited by hand.
- Colours and other design tokens are in `assets/main.css`. Don't hard-code colours; add a token. Use the shared `.status` and `.error` classes for messages.
- Things that can't be clicked shouldn't look like buttons (owner's feedback).
- Relative imports; there is no `@/` alias. There is no router either, as the app is one page.
- Tests mock `api/classifier`. Fake only `setTimeout`/`clearTimeout`, because `flushPromises` needs the real `setImmediate`.
- `overrides` in `package.json` lets `openapi-typescript` 7 use TypeScript 6. Remove it once a release supports TS 6.

## Docker

- Only nginx publishes a port. Its upload limit is just above the backend's 10 MB, so the backend gives the error message.
- The entrypoint downloads the KLE data if it's missing and rebuilds the index if it's missing or outdated. Data and models are in volumes; `docker compose down -v` deletes both.
- The container can't see the host's `hf auth login`; `HF_TOKEN` comes from `backend/.env`.

## Known issues

- **Data-exchange emner may be suggested by mistake.** Groups `15.62` and `00.75` are for case systems, not for filing by hand, but look like ordinary emner once their tags are stripped (`15.62.10 Kontanthjælp` competes with `32.24.04`). If they show up, exclude the two groups in the search, not in the parser.
- **Short texts can miss obvious emner.** "Der er set rotter i baghaven." doesn't find `09.13.01 Rottebekæmpelse` in the top 30. Combining the search with word matching would probably help.
- **`build_kle --refresh` overwrites the previous download.** Copy `data/raw/` first to compare releases.
