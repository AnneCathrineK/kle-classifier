# KLE Classifier

A prototype web app that helps municipal employees find the right KLE emne (e.g. `02.34.02 Byggetilladelse`) and handlingsfacet (e.g. `P19 Godkendelser`) for a case, from a short description or an uploaded document. The backend is FastAPI, the frontend Vue.

## Quick start

You need [Docker](https://docs.docker.com/get-docker/) and the provided Hugging Face token, which has the "Make calls to Inference Providers" permission.

```sh
git clone https://github.com/AnneCathrineK/kle-classifier.git
cd kle-classifier
cp backend/.env.example backend/.env    # then paste the token after HF_TOKEN=
docker compose up --build
```

Open http://localhost:8090. The first start takes several minutes: it downloads the KLE data and the embedding model (about 1.1 GB) and builds the search index. Later starts take seconds.

Try "ansøgning om byggetilladelse til carport". Search results appear while you type, and the language model's choice 5 seconds after you stop, or at once with "Søg". Hover over an emne to see its description; click to keep it on screen.

**Don't enter real personal data while the language model is on.** The text, or the first 20,000 characters of a document, is sent to Hugging Face and one of its inference providers.

No token? Set `LLM_ENABLED=false` in `backend/.env`. You then get search results only, without an LLM recommendation or a handlingsfacet.

If you never get a handlingsfacet, the language model may not be answering, e.g. because of a missing token or no credits. `docker compose logs backend` shows why. After changing `backend/.env`, run `docker compose up -d` again.

## Environment variables

Only `HF_TOKEN` has to be filled in. Set them in `backend/.env`, except `KLE_PORT`, which is set in the shell: `KLE_PORT=9000 docker compose up`.

| Variable | Default | Purpose |
|---|---|---|
| `HF_TOKEN` | – | Hugging Face token for the LLM. Never committed. |
| `LLM_ENABLED` | `false` (`true` in `.env.example`) | Turn the LLM step on. |
| `LLM_MODEL` | `google/gemma-4-26B-A4B-it` | Any chat model on HF Inference Providers. |
| `LLM_PROVIDER` | `auto` | Or a specific provider, e.g. `deepinfra`. |
| `LLM_TIMEOUT` | `10` | Seconds before falling back to the top search result. |
| `LLM_CANDIDATES` | `30` | Search results the LLM chooses among. |
| `LOG_LEVEL` | `INFO` | Log level of the app's own messages. |
| `KLE_PORT` | `8090` | Port the app is served on. |

## Approach

The solution works in two steps. First, an embedding search finds the 30 KLE emner that are closest in meaning to the text. It compares meaning rather than exact words, so it still works when people phrase things differently from KL. Then, a language model looks at those 30, picks the one that fits best and suggests a handlingsfacet.

That setup is what's called RAG (Retrieval-Augmented Generation). The point is that the model answers from the actual KLE plan instead of relying on whatever it picked up in training. I also added a check in the code: if the model returns an emne that wasn't among the candidates, it's rejected, so the model can't make one up. And if the model is down or takes too long, the user just gets the top search result instead.

Documents are split into smaller parts, and each part is searched. The model then chooses among the best results across the whole document.

For the model I went with Gemma 4. It has 26 billion parameters, but only about 4 billion are active at a time. I picked it partly because it does well in Danish, and partly because I wanted to see whether a fairly small model could handle the task. I tested it on 20 inputs. Searching alone put the right emne first in 9 of them, but with the model added it was 15. That's encouraging, but 20 tests isn't enough to say anything for certain.

The KLE data is downloaded once as XML and converted to JSON. I didn't use PostgreSQL, since the data is small, only read and rarely changes, so a database didn't add much for the prototype.

The frontend is kept simple: a text field and a button for uploading documents. Users see several suggestions, each with KL's own description, so they can compare them and decide for themselves.

## Limitations and future work

- If the right emne isn't among the 30 search results, the model can't choose it. Combining the search with word matching would probably help.
- In several cases a handlingsfacet is not suggested, and the user can't choose one in the app. This could be improved by e.g. word matching or TF-IDF on the data before it is handed to the LLM.
- Only the first 20,000 characters of a document are used, and scanned PDFs are rejected.
- The model needs better evaluation to validate the results, and more research should go into which models are fitting for the problem.
- The model is currently hosted through Hugging Face, which is not ideal for this case. A self-hosted model or an EU cloud provider should be considered instead.
- Some of the data in the XML is not used. It should be considered which fields are relevant to include in the search and to show to the user.
- New releases of the KLE data have to be fetched manually. A system should be set up to do this regularly.
- It is not very clear to the user that an LLM is processing their input, or how confident it is. A suggestion is coloured when the model is unsure, but the colour isn't explained.
- Sensitive data should be protected, for example by stripping it from the input before it is handed to the LLM.
- I would also like to let the user choose a hovedgruppe and search only within it, and extend the list to see all emner, to make sure the most relevant one wasn't missed.

## Development

Requires Python 3.12 and Node 22.18+ or 24.12+. Run the backend and the frontend in separate terminals.

```sh
cd backend
python3 -m venv .venv                   # first time only
source .venv/bin/activate
pip install -r requirements-dev.txt     # first time only
python -m scripts.build_kle             # first time only: download the KLE data
python -m scripts.build_index           # first time only: build the search index (minutes)
uvicorn app.main:app --reload           # http://localhost:8000
```

```sh
cd frontend
npm install                             # first time only
npm run dev                             # http://localhost:5173
```

For the language model, set `LLM_ENABLED=true` in `backend/.env` and sign in with `hf auth login`.

Run the tests with `pytest` in `backend/` and `npm run test:unit` in `frontend/`.

## API

Interactive documentation: http://localhost:8000/docs (with the development setup).

| Endpoint | Returns |
|---|---|
| `POST /api/suggest` | The closest emner for a text (search only) |
| `POST /api/classify` | The language model's choice, with a handlingsfacet and alternatives |
| `POST /api/classify-document` | The same for a PDF, DOCX or TXT file (up to 10 MB) |
| `GET /api/subjects/{code}` | A KLE code's place in the hierarchy and KL's description |
