# Fitly — AI Job Match Assistant

Fitly helps job seekers in India find relevant openings and understand how those roles align with their skills. It combines live job discovery, semantic retrieval, profile-aware ranking, resume parsing, and a tool-using AI assistant in a Streamlit application backed by a FastAPI service.

> Match scores are experimental ranking signals to help explore listings. They are not hiring decisions or predictions of interview success.

## Highlights

- **Live job discovery:** Fetches openings from JobsForce India and, when configured, Google Jobs through SerpApi. Results from available sources are merged and ranked together; a source failure does not prevent another source from responding.
- **Semantic and profile-aware ranking:** Uses `sentence-transformers/all-MiniLM-L6-v2` embeddings with FAISS for semantic similarity. The optional hybrid score combines semantic similarity, skill overlap, and role relevance (default weights: 0.60 / 0.30 / 0.10).
- **Personalized recommendations and skill gaps:** Save a candidate profile to find roles for that profile and compare its listed skills with a job's requirements.
- **Resume-to-profile workflow:** Upload PDF, DOCX, or TXT resumes (up to 5 MB) to create an editable profile draft. Parsing uses Gemini when configured or a local rules-based parser; the draft is saved only after the user reviews and submits it.
- **Tool-using assistant:** A Gemini model can call backend tools to search jobs, recommend roles, inspect job details, analyze skill gaps, and read the saved profile. The API returns its tool trace and cited job IDs.
- **Search evaluation:** Compare keyword, semantic, and hybrid search with Precision@5 and Recall@5 on a small, hand-labeled set of fictional postings.

## Application walkthrough

The Streamlit app provides five pages:

1. **Find jobs** — search current openings and sort by semantic match or profile match.
2. **For you** — get recommendations based on a saved candidate profile.
3. **Profile** — manage target roles and skills, or import a resume as a draft.
4. **Assistant** — ask for job searches, recommendations, job details, and skill comparisons.
5. **Search quality** — run the labeled evaluation set and inspect per-query results.

## Architecture

```text
┌──────────────────────────┐       HTTP        ┌──────────────────────────┐
│ Streamlit web application│ ─────────────────▶│ FastAPI application      │
│ frontend/streamlit_app.py│                    │ backend/app/             │
└──────────────────────────┘                    └────────────┬─────────────┘
                                                            │
                       ┌────────────────────────────────────┼────────────────────────┐
                       │                                    │                        │
                 Job providers                      SQLite + SQLAlchemy       Gemini API
           JobsForce India / SerpApi              profiles, jobs, usage     optional agent
                                                            │
                                            MiniLM embeddings + FAISS
```

The live search flow fetches candidate listings from configured providers, merges them, ranks the combined set, and stores results in SQLite for detail and skill-gap views. A separate fictional practice dataset backs the baseline search routes and evaluation page; it is not presented as live inventory.

### Technology

| Area | Technologies |
|---|---|
| Frontend | Python, Streamlit |
| API | Python, FastAPI, Pydantic |
| Persistence | SQLAlchemy, SQLite |
| Retrieval and ranking | Sentence Transformers (MiniLM), FAISS, NumPy |
| AI assistant and resume extraction | Google Gemini via `google-genai` (optional) |
| Job data | JobsForce India; Google Jobs via SerpApi (optional) |
| Packaging | Docker Compose |

## Run locally

Python 3.12 is recommended. The first retrieval/model use downloads MiniLM model files, and installing Sentence Transformers also installs PyTorch.

Create and activate an environment from the project root, then install both dependency sets:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
python -m pip install -r frontend/requirements.txt
```

Start the API and UI in separate terminals from the project root:

```powershell
python -m uvicorn app.main:app --reload --app-dir backend --host 127.0.0.1 --port 8000
```

```powershell
python -m streamlit run frontend/streamlit_app.py
```

Open the Streamlit URL printed in the second terminal (normally `http://localhost:8501`). The API's interactive documentation is at [http://localhost:8000/docs](http://localhost:8000/docs). The frontend defaults to `http://127.0.0.1:8000`; set `API_BASE_URL` to change it.

### Optional API keys

The app can run without external AI or SerpApi credentials. JobsForce searches and the local resume parser do not require either key. Without `GEMINI_API_KEY`, the assistant is unavailable and resume parsing uses local rules.

Set optional values in the environment or in `backend/.env`:

```dotenv
GEMINI_API_KEY=your_gemini_key
GEMINI_MODEL=gemini-3.8-flash
SERPAPI_API_KEY=your_serpapi_key
```

SerpApi enables Google Jobs as an additional source. Its configured daily and monthly limits default to 20 and 250 new searches; cached repeat searches do not consume another search. Never commit real API keys.

### Docker Compose

```bash
docker compose up --build
```

The compose configuration exposes the API on port 8000 and Streamlit on port 8501. The backend image includes the ML dependencies and can take time and disk space to build.

## API overview

FastAPI exposes interactive OpenAPI docs at `/docs`. Main routes include:

| Route | Purpose |
|---|---|
| `POST /search/live` | Search configured live job sources and rank merged results |
| `POST /recommendations` | Find and rank live jobs for the saved profile |
| `POST /skill-gap` | Compare profile skills with a selected job |
| `POST /profile/resume` | Parse a resume into an unsaved profile draft |
| `GET`, `POST`, `PUT /profile` | Read or save the candidate profile |
| `POST /agent/chat` | Run a Gemini tool-calling assistant request |
| `POST /search/keyword`, `/search/semantic`, `/search/hybrid` | Search the practice dataset for baseline comparison |
| `POST /evaluation/run` | Evaluate search approaches on labeled practice queries |
| `GET /health` | Check API availability |

## Resume-ready project description

Use only the bullets that accurately reflect your own contribution:

- Built **Fitly**, a full-stack job discovery and matching app with a Streamlit client and FastAPI backend, integrating live job sources and a persistent SQLite data layer.
- Implemented semantic retrieval with Sentence Transformers and FAISS, plus a configurable hybrid ranking formula using semantic similarity, role relevance, and skill overlap.
- Integrated a Gemini tool-calling assistant for job search and profile analysis, and a resume upload flow that creates editable candidate profile drafts.
- Added a labeled search evaluation workflow with Precision@5 and Recall@5 metrics, alongside Docker Compose configuration for local deployment.

## Project structure

```text
backend/app/       API routes, schemas, models, services, retrieval, agent, resume parsing
backend/tests/     Backend unit and integration tests
frontend/          Streamlit application and visual assets
data/              Local SQLite database and generated retrieval artifacts
docker/            Backend and frontend Dockerfiles
docs/              Learning notes, technical audit, and ranking report
docker-compose.yml Local multi-service configuration
```

## Testing

Run the backend test suite from the backend directory:

```powershell
cd backend
python -m pytest
```

Retrieval tests may download the MiniLM model on their first run. Provider and Gemini tests use test doubles; they do not validate current third-party API behavior.

## Known scope and limitations

- Live search depends on the configured providers' candidate retrieval. Semantic ranking reorders those candidates; it does not search every job listing on the web.
- Google Jobs is accessed through SerpApi. LinkedIn and Naukri are not queried directly; Google Jobs may link to listings on those sites.
- Google Jobs does not provide a skills field here, so skills are inferred from posting text and marked as inferred.
- Resume parsing does not run OCR; scanned PDFs without a text layer are not supported.
- The evaluation corpus is small and fictional. Its metrics are useful for comparing this fixed sample, not for claiming general search quality.
- The assistant requires a Gemini API key. Its match and answer quality depends on the model and the information available in job postings and the saved profile.

## Further reading

- [Learning guide](docs/LEARNING.md)
- [Technical audit](docs/TECHNICAL_AUDIT.md)
- [Ranking report](docs/RANKING_FIX_REPORT.md)
