# AI JobMatch Agent — Technical Audit

Date: 2026-11-27. Scope: the code in this repository as it stands today. No application code was changed to produce this report.

## How the evidence was gathered

| Kind of evidence | What it means here |
|---|---|
| Executed | A command or script was run during this audit and its output is quoted. |
| Unit-tested | A pytest test covers it and passes. Tests use stubs for Gemini, JobsForce, and SerpApi. |
| Static review | The code was read. Nothing was run. |
| Not verified | No evidence either way. |

Probes ran against throwaway copies of `data/jobmatch.db` in `/tmp`, with index persistence turned off, and the copies were deleted afterwards. The live database, volumes, and containers were not touched. Running `pytest` rewrites `data/jobs.faiss` (a generated index file, not the database). One real Gemini call was made, using only database tools, so no SerpApi search was spent. No secret values appear in this report; `backend/.env` was read for key names only.

---

## A. Executive Summary

The project is a working FastAPI service with a Streamlit client. It searches live jobs from two providers, reranks them with MiniLM embeddings in FAISS, computes a hybrid match score, and runs a Gemini agent that really calls backend tools. All 50 tests pass. A real Gemini call during this audit chose two tools on its own, the backend executed them against SQLite, and the cited job ID passed the grounding check.

The main weaknesses:

- **Docker:** never built or run, and the current files would copy the real API keys into the image.
- **Accuracy bugs in ranking:** embeddings truncate the skills out of 55 of 124 live jobs; role matching uses raw substrings (`"AI"` matches "Retail"); `C#` is read as `C`.
- **Evaluation:** the hybrid evaluation uses one fixed profile for every query, so its low score does not show whether the formula works.
- **Security:** no authentication on endpoints that write data or spend API quota.
- **Coverage:** never measured.

**Verdict: Functional but needs improvement.**

---

## B. Verified Technology Stack

| Technology | Expected | Verified | Evidence | Status |
|---|---|---|---|---|
| FastAPI | API framework | Yes | `app/main.py`; OpenAPI route list fetched; API tests pass through `TestClient` | Verified (executed) |
| Pydantic v2 | Validation | Yes | `schemas/*`, `pydantic-settings` in `config.py`; validation tests return 422 | Verified (unit-tested) |
| SQLAlchemy 2 | ORM | Yes | `Mapped[...]`/`mapped_column` in `models/*` | Verified (executed) |
| SQLite | Database | Yes | `data/jobmatch.db`, 32 synthetic rows and 124 live rows in the audit copy | Verified (executed) |
| MiniLM | Embeddings | Yes | `sentence-transformers/all-MiniLM-L6-v2`, 384 dimensions, `max_seq_length` 256, printed by the probe | Verified (executed) |
| FAISS | Vector index | Yes | `retrieval/index.py`, `IndexFlatIP` over normalized vectors | Verified (executed) |
| Gemini function calling | Real tool use | Yes | Real call: `get_job_details(13)` and `analyze_skill_gap(13)` chosen by the model | Verified (executed, 1 call) |
| RAG | Grounded answers | Partly | Tool results go into the final prompt; cited IDs are checked against retrieved IDs | Partial (see I) |
| Precision@5 / Recall@5 | Metrics | Yes | `evaluation/metrics.py`; rerun reproduced the stored numbers exactly | Verified (executed) |
| Streamlit | Frontend | Yes | `frontend/streamlit_app.py`, Streamlit 1.67; driven in a browser earlier this session | Verified (manual) |
| Docker | Containers | Files only | `docker/backend.Dockerfile`, `docker/frontend.Dockerfile`, `docker-compose.yml`; Docker is not installed on this machine | Static review only |
| pytest | Tests | Yes | `50 passed in 9.78s` | Verified (executed) |

---

## C. Architecture

```
Streamlit (frontend/streamlit_app.py)  --httpx-->  FastAPI (backend/app/main.py)
                                                     |
       api/  search, jobs, profile, agent, evaluation, health
       services/  live_jobs (fetch, store, purge), search, ranking, usage caps, profiles
       sources/   jobsforce.py (no key), google_jobs.py (SerpApi key)
       retrieval/ keyword.py (token overlap), index.py (MiniLM + FAISS)
       agent/     tools.py (5 tools), runner.py (manual tool loop + structured answer)
       evaluation/ labels (12 queries), metrics, checks (grounding), runner
       resume/    extract (PDF/DOCX/TXT), parse (Gemini structured output or rules)
       models/ + SQLite  jobs, candidate_profiles, api_usage
```

Live search has two stages. The providers do keyword recall in parallel, then all candidates are embedded and reranked together. Results are stored in SQLite so that job detail, skill gap, and the agent can refer to them by ID. The 32 synthetic jobs exist only for evaluation and the baseline `/search/keyword|semantic|hybrid` routes.

Observations:

- **Separation of concerns:** clean. The API layer is thin, and business logic lives in `services/`.
- **Index lifecycle:** `JobIndex.search` rebuilds the index when it is marked stale or when the set of job IDs changes. The `jobs.faiss` snapshot it writes is never loaded back, so persistence adds disk writes without saving any start-up time.
- **Single-user design:** one `CandidateProfile` row, no users, no authentication.

---

## D. Feature Verification

| Feature | Implemented | Tested | Evidence | Issues |
|---|---|---|---|---|
| Job CRUD | Yes | Unit | `test_api.py` create, update, delete; the index rebuilds after an update | `is_synthetic` defaults to True (bug 3) |
| Keyword search | Yes | Unit + executed | Evaluation P@5 0.4667 | `C#` reads as `C`; filler words leak (bugs 5, 6) |
| Semantic search (FAISS) | Yes | Unit + executed | `test_retrieval.py`; P@5 0.4667, R@5 0.9653 | Truncation (bug 1) |
| Hybrid ranking | Yes | Unit + executed | `ranking.py`; P@5 0.15 | Role substring (bug 2); evaluation design (bug 7) |
| Live search, 2 sources | Yes | Unit (stubbed) | `test_live.py`, 17 tests | Purge only runs on a search (bug 8) |
| SerpApi usage caps | Yes | Unit | `api_usage` table, daily and monthly limits, 15-minute cache | None found |
| Skill gap | Yes | Unit | `services/search.py:skill_gap` | Exact string match only (Postgres ≠ PostgreSQL) |
| Recommendations | Yes | Manual (earlier this session) | `provider_query` prefers a job-title role | Depends on profile quality |
| Profile save | Yes | Unit | `POST /profile` | — |
| Resume upload | Yes | Unit | `test_resume.py`, 10 tests (PDF, DOCX, TXT, filters) | Gemini path tested with a fake model only |
| Gemini agent | Yes | Unit (fake) + 1 real call | See H | Single-turn; prompt-injection surface |
| Grounding check | Yes | Unit + real call | `evaluation/checks.py`; real call returned no warnings | Checks IDs only, not facts (see I) |
| Evaluation API and UI page | Yes | Unit + executed | Rerun is deterministic across two runs | See J |
| Docker deployment | Files only | No | Not built | See M |

---

## E. API Verification

The routes were listed from the live OpenAPI schema earlier in this audit, and the API tests call them through FastAPI's `TestClient`.

- **Status codes, verified by tests:**
  - 404 for unknown jobs.
  - 422 for invalid bodies.
  - 503 for `/agent/chat` without a key.
  - 429 when Gemini reports its usage limit (`test_chat_reports_gemini_usage_limit`).
  - 502 when every live source fails.
- **Error responses are not declared in OpenAPI.** The 404/429/502/503 responses don't appear in `/docs`, so API clients can't see them.
- **`/evaluation/run` has no `response_model`.** It returns a plain dict, so its shape is not validated or documented.
- **No authentication on any route.** This includes `POST/PUT/DELETE /jobs`, `POST /profile`, `POST /search/live` (spends SerpApi quota), and `POST /agent/chat` (spends Gemini quota).
- **Synchronous endpoints.** They run in FastAPI's threadpool. That's acceptable for a single user, but one slow provider call holds a worker for up to the provider timeout.

---

## F. Embeddings and FAISS

**Verified correct (executed):**

- Vectors are float32 and L2-normalized, so the inner product in `IndexFlatIP` equals cosine similarity.
- FAISS row positions map back to database IDs correctly.
- An update to a job triggers a rebuild.

**Bug 1, truncation (executed):** MiniLM reads at most 256 tokens. `job_document` puts the description before the skills. In the audit copy, **55 of 124 live jobs** already reach the 256-token limit with the title, company, and description alone. For those jobs the skills, location, category, and job type never reach the embedding, and the embedding sees only the start of the description. The library printed `298 > 256` during the probe.

Other notes:

- `semantic_component` maps cosine similarity to `(cos+1)/2`. Unrelated text typically scores around 0.5, not 0, which compresses the useful range of the hybrid score.
- The model downloads from Hugging Face on first use. A cold start without network access fails.

---

## G. Hybrid Ranking

The formula is `0.60·semantic + 0.30·skill + 0.10·role`, with weights read from settings.

| Probe (executed) | Result | Verdict |
|---|---|---|
| Role `"AI"` vs title "Retail Sales Associate" | 1.0 | **Bug 2:** a raw substring match (`"ai"` is inside "retail") |
| Role `"Engineer"` vs "Sales Engineer" | 1.0 | Substring rule; arguably too loose |
| Role "Java Developer" vs "JavaScript Developer" | 0.5 | Token overlap on "developer"; acceptable |
| Skill "Postgres" vs required "PostgreSQL" | 0.0 | No synonym handling |
| Job with no required skills | 0.0 | 3 live jobs have no skills and always get skill score 0 |

The weights are not validated to sum to 1. A bad environment setting could push scores above 1.

The UI correctly says the score is an experimental formula, not a probability. That should stay.

---

## H. Gemini Agent

**Verified by a real call (executed, about 22 seconds):**

```
question:  "Give me the details of job id 13 and my skill gap for it. Cite the job id."
tool_trace: get_job_details{'job_id': 13} ok, analyze_skill_gap{'job_id': 13} ok
retrieved: [13]  cited: [13]  structured_output_valid: True  grounding_warnings: []
```

The model chose both tools in one turn. `runner.py` executed them against SQLite and sent the results back as function responses. This is genuine function calling, not simulated: automatic function calling is disabled and the loop is written by hand.

**Design, from static review:**

- At most 4 tool rounds.
- The final answer is structured output against the `AgentAnswer` schema.
- After a 429, 500, 503, or 504 error or a timeout, the runner falls back to other models.
- Tool arguments are validated, with `limit` capped at 10.

**Issues:**

- **Single-turn.** The frontend sends only `{"message": prompt}` (`streamlit_app.py:603`), so follow-up questions lose all context.
- **Field mix-up.** In the real call the answer showed "Hyderabad (2026-06-28)". `FINAL_INSTRUCTION` asks for the source site in brackets, synthetic jobs have no source site, so the model substituted the posting date. This is cosmetic.
- **Prompt injection.** Job descriptions from third-party providers go into the prompt unfiltered. A posting could carry instructions to the model. The ID check limits fabricated citations but not misleading text.
- **Default model name.** It is `gemini-3.8-flash`. The README says this name comes from the SDK examples; this audit did not verify that.
- **Tests use a fake model.** The 4 agent tests check the loop mechanics, not Gemini's judgment.

---

## I. RAG and Grounding

The retrieval step is the tool calls; generation receives the tool results as JSON in the final prompt. `evaluation/checks.py` flags:

- cited IDs that no tool returned;
- "job id N" mentions in the text that no tool returned.

Limits:

- **IDs only.** The check does not verify claims inside the answer, such as salaries, skills, or locations. An answer could cite a real ID and still misstate its skills.
- **ID reuse (static review plus schema check).** The `jobs` table has no `AUTOINCREMENT`, so SQLite can reuse the IDs of deleted rows, and live rows are deleted by the purge. A saved chat or bookmark that refers to job N could later point at a different job.
- **No uniqueness rule.** The audit copy has no unique constraint on `(source, external_id)`. Deduplication happens only in application code (`store_live_jobs` looks rows up before inserting), so two concurrent searches could insert duplicates.

Calling this "RAG with ID-level grounding checks" is accurate. "Hallucination-free" is not.

---

## J. Retrieval Evaluation

Rerun during this audit on a database copy. The results matched the stored numbers exactly and were identical across two runs.

| System | Precision@5 | Recall@5 |
|---|---|---|
| Keyword | 0.4667 | 0.9444 |
| Semantic (MiniLM + FAISS) | 0.4667 | 0.9653 |
| Hybrid | 0.1500 | 0.2847 |

Setup: 32 synthetic jobs and 12 hand-labelled queries, macro-averaged, k = 5. The queries have 1 to 6 relevant jobs each, so the **highest P@5 any system could reach on these labels is 0.4833**. Keyword and semantic search are close to that ceiling. Their P@5 of about 0.47 is not a weak score.

Issues:

- **Bug 7, hybrid evaluation design.** `evaluation/runner.py` scores hybrid with one fixed `EVALUATION_PROFILE` for all 12 queries. The profile's skills pull every query toward the same Python/backend jobs, so a data-analyst query gets backend jobs. The labels are query-only, so 0.15 shows a mismatch between the labels and the setup. It does not show whether the formula is good or bad.
- **Bug 4, metric robustness (executed).** `recall_at_k([1,1,1], {1,2})` returns **1.5**. Duplicate IDs are counted once per occurrence. No current search returns duplicates, but the function does not guard against them.
- **Bug 3, contamination of the evaluation set.** `JobCreate.is_synthetic` defaults to True, so any job added through `POST /jobs` joins the evaluation set silently and changes the metrics. `test_labels_point_at_real_jobs` checks that labelled IDs exist, but nothing detects added or edited practice jobs.
- **Small sample.** 12 queries is too few for confident comparisons; one query moves P@5 by about 0.017.

---

## K. Tests

`pytest`: **50 passed in 9.78s**, executed in this audit.

| File | Test functions |
|---|---|
| `test_foundations.py` | 6 |
| `test_retrieval.py` | 3 |
| `test_api.py` | 8 |
| `test_live.py` | 17 |
| `test_resume.py` | 10 |
| `test_agent.py` | 4 |

The files define 48 test functions; pytest collected 50 tests.

- **Coverage: not measured.** `pytest-cov` is not installed, and it was not installed for this audit.
- **External services are stubbed.** Gemini, JobsForce, and SerpApi are all stubbed. The tests prove the wiring, not the providers' current behaviour.
- **No frontend tests.** No tests for the Docker build either.
- **Real network on first run.** The retrieval tests download the MiniLM model on first run, and they rewrite `data/jobs.faiss` in the real data folder.
- **Untested known bugs.** No tests exist for bugs 1, 2, 4, 5, or 6.

---

## L. Frontend

Static review, plus browser runs earlier in this session.

- **Pages:** Find jobs, For you, Profile, Assistant, Search quality. They use top navigation (`st.navigation(position="top")`).
- **Backend address:** set through `API_BASE_URL`, and Docker compose sets it to `http://backend:8000`.
- **Assistant cards:** cited jobs appear as cards only if they are in `retrieved_job_ids`. Grounding warnings appear as a caption. A 429 shows a usage-limit message; a 502 or 503 shows "couldn't answer right now".

Issues:

- `GET /health` runs on every rerun, which means every click, adding a round trip each time.
- Requests use a 180-second timeout and block the page while waiting.
- Fonts load from Google Fonts, so the page falls back to system fonts when offline.
- The assistant is single-turn (see H).
- If a chat request fails, the user's message stays in the history without an answer.

---

## M. Docker

**Status: static code review only. Not built, not started, not tested end to end.** Docker is not installed on this machine. The README already says the image was not built.

Confirmed problems (executed checks on the config, not on Docker):

- **P0: the API keys would be copied into the image.**
  - `.dockerignore` has no `.env` rule. Its only line containing "env" is `.venv`.
  - `docker/backend.Dockerfile:8` runs `COPY backend /app/backend`, so `backend/.env`, which holds real keys, would land in an image layer.
  - Anyone who gets the image, for example from a registry, could read the keys.
- **Compose switches the keys off at runtime.**
  - `docker-compose.yml` passes `GEMINI_API_KEY: ${GEMINI_API_KEY:-}` (the same pattern for SerpApi), which becomes an empty string when the variable is not exported on the host.
  - Executed check: with `GEMINI_API_KEY` set to empty, `Settings().gemini_api_key` is empty. With it unset, the key is read from `.env`.
  - Result: with the current files, the container holds the keys in its filesystem but runs with them disabled. The agent would return 503 and Google Jobs would be skipped.
- **Shared data folder.** The data volume mounts the host `./data`, so the container shares the real database and saved profile with local runs.
- **Large image.** The backend image installs PyTorch, which makes it large. This is documented.

---

## N. Security

- **Secrets:**
  - No key literals were found outside `backend/.env`.
  - `.env` is ignored by Git, and `.env.example` exists.
  - The real keys sat in a local file during development and were handled in this session, so **rotating both keys is recommended**.
- **No authentication or rate limiting.** Anyone who can reach port 8000 can edit jobs, overwrite the profile, and spend the Gemini and SerpApi quotas. The SerpApi caps limit the damage for that provider; nothing limits Gemini use.
- **Prompt injection** through job descriptions from third-party providers (see H).
- **Resume upload:** 5 MB limit, files read in memory and not stored. Good.
- **Data retention:** the README promises that live rows are deleted after 24 hours, but the purge runs only when a live search happens. The audit copy held **11 live rows older than 24 hours**.
- **Docker image key leak** (see M).

---

## O. Critical Bugs

| # | Bug | Evidence | Impact |
|---|---|---|---|
| 0 | `.env` with real keys would be copied into the Docker image | `.dockerignore` content | Key exposure |
| 1 | MiniLM truncation drops skills from 55 of 124 live jobs | Executed tokenizer probe | Worse semantic ranking for long postings |
| 2 | Role match uses raw substrings: "AI" matches "Retail" | `role_component` returned 1.0 | Wrong 10% role boost |
| 3 | `JobCreate.is_synthetic` defaults to True | `schemas/job.py:22` | Jobs added through the API silently change the evaluation |
| 4 | `recall_at_k` can exceed 1 when IDs repeat | Executed: 1.5 | Latent metric bug |
| 5 | `C#` tokenizes to `c` | Executed: `['c', 'developer']` for both | C# and C jobs confused in keyword search |
| 6 | Filler words such as "find" and "please" survive stopword removal | Executed | Small keyword noise |
| 7 | Hybrid evaluation applies one fixed profile to every query | `evaluation/runner.py` | Hybrid metric is not meaningful |
| 8 | Live-row purge runs only on a search | 11 stale rows | README retention claim not enforced |
| 9 | Compose empty variables override `.env` | Executed settings check | Gemini and SerpApi disabled in Docker |

---

## P. Missing Features

- Multi-turn chat memory.
- Authentication, per-user profiles, rate limiting.
- Database migrations (no Alembic; schema changes rely on `create_all`).
- Coverage measurement; frontend and Docker tests.
- Skill synonyms (Postgres = PostgreSQL, JS = JavaScript).
- Scheduled cleanup of live rows that doesn't depend on searches.
- Labelled evaluation data for live or profile-aware search.

---

## Q. Technical Debt

- The `jobs.faiss` snapshot is written but never loaded.
- Tests write into the real `data/` folder.
- Error responses are not declared in OpenAPI; `/evaluation/run` is untyped.
- `docs/LEARNING.md:165` is out of date. It says the fake-model test requests `search_jobs` and checks job 13, but the current test uses `get_job_details`.
- `streamlit_app.py` is one large file mixing CSS, helpers, and five pages.
- No unique database constraint on `(source, external_id)`.
- Hybrid weights are not validated to sum to 1.

---

## R. Resume-Ready Verified Claims

| Claim | File | Evidence | Safe to state |
|---|---|---|---|
| Built a FastAPI + SQLAlchemy + SQLite job-matching API with Pydantic validation | `backend/app/` | 50 passing tests, OpenAPI routes | Yes |
| Two-stage retrieval: provider keyword recall, then MiniLM + FAISS cosine reranking | `services/live_jobs.py`, `retrieval/index.py` | Executed | Yes |
| Aggregated two live job sources in parallel, with usage caps and caching for a paid API | `sources/`, `services/usage.py` | 17 stubbed tests | Yes |
| Gemini agent with 5 backend tools in a hand-written function-calling loop and schema-validated output | `agent/runner.py`, `agent/tools.py` | Real call executed | Yes |
| Checked that cited job IDs came from tool results | `evaluation/checks.py` | Unit tests + real call | Yes, as "ID-level grounding check" |
| Measured Precision@5 and Recall@5 on 12 labelled queries over a synthetic dataset | `evaluation/` | Executed: keyword 0.47/0.94, semantic 0.47/0.97, ceiling 0.48 | Yes, if you say the data is synthetic and small |
| Resume parsing from PDF, DOCX, and TXT with Gemini structured output and a rules fallback | `resume/` | 10 tests | Yes |
| Hybrid ranking improves results | — | Evaluation shows 0.15 under a flawed setup | **No** |
| Dockerized deployment | `Dockerfile`s | Never built | **No.** "Docker configuration written, not yet built" at most |
| Hallucination-free answers | — | Only IDs are checked | **No** |

---

## S. Overall Verdict

**Functional but needs improvement.** The core pipeline runs, tests pass, the evaluation reproduces exactly, and tool calling is genuine. Before the project is presented as finished, it needs: a fix for the Docker key leak, a ranking correctness pass (truncation, role match, `C#`), a meaningful hybrid evaluation, and authentication for the write and quota-spending endpoints.

---

## T. Priority Fixes

- **P0**
  - Add `.env` and `**/.env` to `.dockerignore`.
  - Rotate the Gemini and SerpApi keys.
- **P1**
  - Put skills before the description in `job_document`, or embed them separately (bug 1).
  - Match roles on whole words, not raw substrings (bug 2).
  - Default `JobCreate.is_synthetic` to False, or keep the evaluation set separate (bug 3).
  - Fix how compose passes the keys, for example with `env_file` (bug 9).
  - Add authentication or at least rate limits to the write, `/search/live`, and `/agent/chat` endpoints.
- **P2**
  - Evaluate hybrid with a profile written for each query, or label profile-aware results (bug 7).
  - Deduplicate IDs in the metrics (bug 4).
  - Tokenize `C#`, `C++`, and `.NET` correctly (bug 5).
  - Run the purge on a schedule (bug 8).
  - Add `AUTOINCREMENT` and a unique `(source, external_id)` constraint.
  - Multi-turn chat.
  - Measure coverage.
- **P3**
  - Extend the stopword list (bug 6).
  - Add skill synonyms.
  - Declare error responses in OpenAPI and type `/evaluation/run`.
  - Load the FAISS snapshot or stop writing it.
  - Point tests at a temporary data folder.
  - Fix `LEARNING.md:165`.
  - Split `streamlit_app.py` into modules.
  - Avoid the health check on every rerun.
