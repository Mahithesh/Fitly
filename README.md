# Fitly

An AI JobMatch Agent.

Job search over live openings in India, with embedding re-ranking, a hybrid match score, and a Gemini tool-calling agent. Match scores are an experimental formula, not a hiring decision.

## Run it locally

From the project root:

```bash
source .venv/bin/activate
pip install -r backend/requirements.txt
pip install -r frontend/requirements.txt
```

The first install downloads PyTorch because sentence-transformers needs it. That download is large.

Terminal 1, API:

```bash
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

Terminal 2, UI:

```bash
streamlit run frontend/streamlit_app.py
```

Tests:

```bash
cd backend
pytest
```

The retrieval tests download `sentence-transformers/all-MiniLM-L6-v2` on the first run.

## Gemini

Copy `backend/.env.example` to `backend/.env` and set `GEMINI_API_KEY`, plus `SERPAPI_API_KEY` if you want Google Jobs. Search, ranking, and the evaluation metrics run without either key. `POST /agent/chat` returns 503 until the key is present.

The model name defaults to `gemini-3.8-flash`, which is the model named in the current `google-genai` SDK examples. Override it with `GEMINI_MODEL` if your key uses a different one.

## Docker

The image was not built in the initial setup. The first backend image is large because it installs PyTorch.

```bash
docker compose up --build
```

The API is on port 8000 and Streamlit is on port 8501.

## Job sources

`POST /search/live` asks every configured source in parallel, merges the candidates, and re-ranks them together by embedding similarity, or by the hybrid formula with `"ranking": "hybrid"`. Each result keeps `provider_rank`, its position at its own source, and `publisher`, the site that published it.

| Source | Key | Candidates per search | Notes |
|---|---|---|---|
| [JobsForce India](https://jobsforceindia.com/developers) | None | 20 | Skills come from the API. Roles are recruited for confidential clients. |
| [Google Jobs via SerpApi](https://serpapi.com/google-jobs-api) | `SERPAPI_API_KEY` | 10 | Includes postings first published on LinkedIn, Naukri, Indeed, and others. Uses one search from the SerpApi monthly quota. |

LinkedIn and Naukri are not called directly. Neither offers a public job search API, and both forbid scraping. Google Jobs lists their postings, and each card links to the original site.

Google Jobs has no skills field. Skills for those jobs are found by matching a fixed vocabulary in `app/sources/skills.py` against the posting text, and the job is flagged `skills_inferred` so the UI says so.

New Google searches are capped by `SERPAPI_DAILY_LIMIT` (default 20) and `SERPAPI_MONTHLY_LIMIT` (default 250, the free plan). The counts live in the `api_usage` table, so a restart does not reset them. A repeat of a search from the last 15 minutes is served from cache and not counted. When a cap is reached, Google Jobs reports the limit and JobsForce still answers.

If one source fails or has no key, the others still return results and the response reports each source's status. The API returns 502 only when every configured source fails.

Live rows are deleted 24 hours after they are fetched, because providers ask callers not to keep their data for long. The clients verify TLS against the operating system's trust store through `truststore`, so they also work on networks that install their own root certificate.

## Resume upload

`POST /profile/resume` takes a PDF, DOCX, or TXT file up to 5 MB and returns a draft profile. It saves nothing: the UI fills the profile form with the draft, the user corrects it, and `POST /profile` saves it. The file is read in memory and discarded.

With `GEMINI_API_KEY` set, Gemini extracts the fields as structured output, and any skill the resume text does not contain is removed and reported. Without a key, or with `method=rules`, a local parser reads section headings and matches a fixed skill vocabulary; it misses more. Scanned PDFs have no text layer and are rejected, because this project does not run OCR.

## Practice dataset

32 fictional jobs with 26 hand-labeled queries remain in the database for one purpose: Precision@5 and Recall@5 need known relevant answers, and live jobs have none. Only the evaluation page and the baseline routes `/search/keyword`, `/search/semantic`, and `/search/hybrid` use them. Search, recommendations, job detail, skill gap, and the assistant use live jobs.

## What is in the box

- FastAPI, Pydantic, SQLAlchemy, and SQLite
- Live jobs from two sources, re-ranked with MiniLM embeddings in FAISS
- Hybrid score: `semantic * (0.60 + 0.30 * skill + 0.10 * role)`, explained in `docs/RANKING_FIX_REPORT.md`
- A Gemini agent with five real tools, then a structured answer checked against the retrieved ids
- Precision@5 and Recall@5 on the labeled practice set
- A Streamlit client that calls the API

Read `docs/LEARNING.md` for the phase-by-phase explanation and the interview questions.
