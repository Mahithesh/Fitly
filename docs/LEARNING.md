# Learning guide

Read this after the code runs. Each phase names the files, the idea, why that tool was chosen, what can go wrong, and questions you should be able to answer out loud.

The seeded companies are fictional. If an interviewer asks where the jobs came from, the answer is that they were written for this project and every row is marked `is_synthetic`.

## The one-minute picture

A candidate profile and a table of jobs live in SQLite. A search can match words, or it can match meaning by comparing embeddings. A third ranker mixes meaning, skill overlap, and preferred role. Gemini is allowed to call Python functions that read those same tables. After the functions return, a second Gemini call must answer from those rows only. A separate evaluator scores the three search methods with Precision@5 and Recall@5.

```text
Streamlit  --HTTP-->  FastAPI  -->  services  -->  SQLite
                              \-->  FAISS index in memory
                              \-->  Gemini, only for /agent/chat
```

Streamlit does not contain a second copy of the ranker. It calls the API. That is why the UI and the tests cannot disagree about the formula.

## Phase 1 — FastAPI, Pydantic, SQLAlchemy

Files: `backend/app/main.py`, `config.py`, `database.py`, `models/`, `schemas/`, `api/`, `seed/`.

A route is a function tied to a method and a path. Uvicorn listens on port 8000 and calls FastAPI. FastAPI checks the JSON against a Pydantic model before your function runs. A failure there is status 422, and the function does not run.

Pydantic models in `schemas/` describe the HTTP body. SQLAlchemy models in `models/` describe the tables. They are separate because the API shape and the storage shape change for different reasons. `JobCreate` has no id. `JobRead` does. The client does not get to choose the id.

SQLite keeps the database in one file, `data/jobmatch.db`. SQLAlchemy turns `Job(...)` into `INSERT`. JSON columns hold the skill lists because SQLite has no array type and the lists are short.

The seed runs only when the table is empty, so a restart does not duplicate the 32 jobs. Deleting every row and restarting loads them again.

Interview answers:

- FastAPI declares the API. Uvicorn is the server process.
- A virtual environment keeps this project's Python 3.12 and packages away from the Mac's Python 3.9.
- `GET` reads. `POST` submits a body. `PUT` replaces or updates. `DELETE` removes. `GET /health` changes nothing, so it is a GET.
- `422` means the body failed validation. `404` means the id was not in the table. `201` means a row was created.
- `response_model` is how FastAPI decides the JSON shape and the docs. An ORM object is accepted because `JobRead` sets `from_attributes=True`.

Exercise: in Swagger, send a job whose `experience_years` is `-1` and point at the field named in the 422 body.

## Phase 2 — Embeddings, cosine similarity, FAISS

Files: `backend/app/retrieval/keyword.py`, `retrieval/index.py`, `utils/text.py`.

Keyword search lowercases text, drops words like "and" and "jobs", and counts how many query tokens appear in the job. "LLMs" is folded to "llm" so the acronym matches. "large language models" does not contain that token, so keyword search only gives that job partial credit for the word "Python". That limitation is deliberate. If keyword search understood the phrase, it would be a second semantic search.

An embedding model (`all-MiniLM-L6-v2`) turns a sentence into a vector of numbers. Similar meaning points in a similar direction. Cosine similarity is the cosine of the angle between two vectors. The code asks the model to return unit-length vectors, then FAISS `IndexFlatIP` computes the inner product. For unit vectors, inner product and cosine similarity are the same number.

FAISS is an in-process library, not a separate database server. `IndexFlatIP` compares the query with every stored vector. That is the right index for 32 jobs. An approximate index would be a later optimization, and it can miss the true nearest neighbor.

The index is rebuilt from SQLite when jobs change. A copy is written to `data/jobs.faiss` so you can see an index file, but search does not load that file. Loading it could serve vectors for a job that was edited after the file was written.

The first semantic request downloads the model. Later requests reuse it inside the process.

Interview answers:

- Keyword search needs the words. Semantic search can rank a paraphrase higher and can also rank an unrelated job highly. It is not a guarantee.
- Cosine similarity is about direction. Dot product also grows when a vector is longer, which is why the vectors are normalized first.
- FAISS is not the source of truth. SQLite is. The index is a derived structure.
- MiniLM is small and CPU-friendly. A larger model can rank better and costs more time and memory. This project picks the small one so the demo runs on a laptop.

Exercise: run the same query through `POST /search/keyword` and `POST /search/semantic` and write down one job that one method ranks and the other does not. Explain the difference from the job text.

## Phase 3 — Hybrid ranking

Files: `backend/app/services/ranking.py`, `services/search.py`.

Three functions, three meanings:

- `semantic_component` is cosine similarity clipped to [0, 1].
- `skill_component` is the fraction of required skills on the profile, after lowercasing and folding a short alias list (`SKILL_ALIASES`), so "Postgres" matches "PostgreSQL".
- `role_component` uses the taxonomy in `services/roles.py`: 1.0 for the same role or an alias (Backend Engineer = Backend Developer), 0.5 for a related role (Backend and Full Stack), 0 for unrelated roles, and up to 0.5 for shared specific words when a role is not in the taxonomy.

The score is `semantic * (0.60 + 0.30 * skill + 0.10 * role)`. The query sets relevance and the profile can lower it by at most 40%, so a profile cannot drag an unrelated job above a relevant one. A part the profile cannot provide is left out and the weights are renormalized. The score is not a probability. The reason string says that on every hybrid result. `docs/RANKING_FIX_REPORT.md` explains why the formula changed from a weighted sum.

With 32 jobs, hybrid scoring looks at every job and then keeps the top results. A larger corpus would take a semantic shortlist first and re-rank only that shortlist. That shortlist can hide a great skill match that was semantically far away.

`POST /recommendations` builds a query from the profile's roles and skills, then uses the same formula. There is no second ranker.

Interview answers:

- Why not sort by skills alone? A skill list misses the work described in the posting. Why not sort by embeddings alone? The embedding does not know which skills the candidate actually has.
- What breaks skill match? Synonyms, abbreviations, and skills written at different levels of detail.
- Where do the weights come from? They are a starting experiment. They live on the settings object.

Exercise: save a profile whose only skill is `Python` and whose preferred role is `Data Analyst`. Run hybrid search for "computer vision". Read the three component scores on the top row and say which weight moved it.

## Live search — retrieve, then re-rank

Files: `backend/app/sources/jobsforce.py`, `sources/google_jobs.py`, `sources/skills.py`, `services/live_jobs.py`.

The practice set has 32 jobs, so a query for "nurse" can only return the closest tech job. Live search fixes coverage by asking real job sources first.

It runs in two stages:

1. Each source searches by keyword, in parallel. JobsForce India returns up to 20 candidates, and Google Jobs returns up to 10. Google's list includes postings first published on LinkedIn, Naukri, and Indeed. This is the recall stage. It is cheap and wide, and it is often noisy.
2. This project merges the candidates, embeds them with the query, and sorts them by cosine similarity, or by the hybrid formula. This is the precision stage. Jobs from different sources compete on the same score.

Search engines and recommender systems use this pattern too: a fast first retriever, then a slower and smarter re-ranker on a small candidate set.

Two real examples from 26 Nov 2026:

- "graphic designer": JobsForce returned 20 candidates. Its rank 17 became our rank 1, a Graphic Designer posting with a cosine of 0.64.
- "Machine learning jobs involving computer vision": JobsForce matched "computer" in postings that ask for basic computer skills, and no computer vision job was among the candidates. Our top result was a Data Scientist role from JobsForce rank 5. A re-ranker can only reorder what the first stage returned. If stage 1 misses a job, stage 2 cannot find it.

Other details worth defending:

- One search call plus one detail call per candidate, run on 6 threads. Results are cached for 15 minutes and details for an hour, so repeated demo clicks stay under the 120-requests-a-minute limit.
- Live rows are stored so skill gap, job detail, and the agent can use their ids. They are deleted after 24 hours because the provider asks callers not to keep the data long.
- A re-search updates the existing row by `(source, external_id)` instead of inserting a duplicate.
- JobsForce skills come from its `skills` and `skills_preferred` fields. Google Jobs has no skills field, so skills are matched from the text against a fixed vocabulary: names under "Qualifications" count as required, and names elsewhere count as preferred. Those jobs carry `skills_inferred=true`, and the UI labels them.
- Each source sits behind the same small interface: `PROVIDER`, `is_configured()`, and `search_jobs()` returning a `LiveBatch`. Adding a third source means writing one module and adding it to `SOURCES`.
- One failing source does not hide the others. The response lists each source as `ok`, `failed`, or `not_configured`. The API returns 502 only when every configured source fails.
- The candidates are ranked in a fresh in-memory FAISS index for each search.
- The assistant's `search_jobs` and `recommend_jobs` tools both call live search.

Interview answers:

- "Is this scraping the web?" No. JobsForce has a documented public API that allows this use. Google Jobs is reached through SerpApi, a paid API service that returns Google's job results as JSON. Every result links back to its original posting.
- "Why not call LinkedIn or Naukri directly?" Neither offers a public job search API, and both forbid scraping in their terms. Google Jobs already lists many of their postings, so the app shows them with a "via LinkedIn" or "via Naukri" label and links to the original site.
- "What happens without the SerpApi key?" Google Jobs is reported as not configured, and JobsForce results still come back. Tests prove this case.
- "Why not embed every job on the board?" That would mean downloading and embedding the whole board, keeping it fresh, and storing data the provider asks you not to keep. Re-ranking 20 candidates costs a fraction of a second.
- "Why are live jobs left out of evaluation?" Precision and recall need labeled relevant ids. Nobody labeled the live jobs, and the set changes every day.

Exercise: search "data analyst" live, and find one result whose `provider_rank` is greater than 10. Read its description and explain why the embedding ranked it higher.

## Resume upload — extract, parse, review

Files: `backend/app/resume/extract.py`, `resume/parse.py`, `api/profile.py`.

There are three steps:

1. **Extract.** pypdf reads PDF text, and python-docx reads Word paragraphs and tables. A scanned PDF is a picture of text, so it has no text to read. The API rejects it instead of guessing.
2. **Parse.** This turns text into fields. With a Gemini key, the model returns JSON that must match the `ResumeFields` Pydantic schema. Without a key, the rule-based parser splits the resume at headings such as "Education" or "Technical Skills", matches a skill vocabulary, and reads the name from the first lines.
3. **Review.** The API returns a draft and saves nothing. The person whose resume it is checks the draft before it affects any ranking.

The step to defend in an interview is grounding. An LLM can add a plausible skill the resume never mentions. After Gemini responds, `ground_skills` keeps a skill only if it appears in the resume text as whole words. Any skill it removes is reported to the user, not hidden.

Interview answers:

- "Why not save straight away?" Parsers make mistakes, and skills feed the hybrid score directly. A review step costs one click and stops a wrong skill from changing every recommendation.
- "What about privacy?" The file is never written to disk. Gemini parsing sends the text to Google, so the UI has a "Parse on this server only" switch that forces the local parser.
- "Why keep a rule-based parser if Gemini is better?" It works without a key, it costs nothing, it gives the same output every time, and the tests can check it exactly.

Exercise: upload your own resume twice, once with the local parser and once with Gemini. List the fields each method got wrong.

## Phase 4 — RAG and the agent

Files: `backend/app/agent/tools.py`, `agent/runner.py`, `schemas/agent.py`.

An LLM generates text from its prompt. It does not query SQLite unless the application gives it a tool. An agent is the loop around the model: the model requests a tool, application code validates the arguments, runs the function, and returns the result. A tool is an ordinary function. The five tools are `search_jobs` (live jobs from both sources), `get_job_details`, `analyze_skill_gap`, `recommend_jobs` (live jobs ranked for the saved profile), and `get_candidate_profile`.

Automatic tool execution is turned off. `run_agent` performs the call so the arguments pass through Pydantic and every call is stored in `tool_trace`. A bad argument or a missing job becomes an error payload. The model is expected to admit that.

The loop is the agent. The following step is RAG:

1. Keep the tool payloads. Those are the retrieved records.
2. Put only those records into a prompt.
3. Ask Gemini for JSON matching `AgentAnswer`.
4. Reject the structure if it does not validate.
5. Warn if a cited id was not in the retrieved set.

Gemini is not allowed to call tools during that final step. Grounding warnings are returned to the client.

The tool loop is tested with a fake model that requests `search_jobs`. The test checks that job 13 came from SQLite. That test does not measure Gemini's judgment. A live Gemini call needs `GEMINI_API_KEY`.

Interview answers:

- The model chooses the tool. The application executes it. Writing "I called search_jobs" inside the prompt is not tool use.
- RAG reduces invention. It does not remove it. The model can still misread a row. The citation check catches unknown ids, not a subtle wrong sentence.
- Structured output is a schema constraint on the final JSON. The trace is structured because our code built it.
- `503` means the key is missing. `502` means the provider call failed.

Exercise: with a key in `backend/.env`, ask "Which jobs match my profile?" and open the tool trace. Name the tool, the arguments, and one id that appears in both the trace and the answer.

## Phase 5 — Evaluation

Files: `backend/app/evaluation/labels.py`, `metrics.py`, `checks.py`, `runner.py`.

The labels were written by reading the 32 postings. They are not the output of the search. Precision@5 is the fraction of the top 5 that are labeled relevant, and the denominator stays 5. Recall@5 is the fraction of the labeled relevant jobs that appear in the top 5.

The headline number is a macro average: each query counts equally, even if one query has a single relevant job and another has six.

Hybrid is evaluated twice, never with the profile saved in the UI. `hybrid` gives each query a profile made only of the skills and roles the query names, because the labels judge the query alone. `hybrid_fixed_profile` uses one Python/FastAPI person (`EVALUATION_PROFILE`) for every query, to measure how far a profile that disagrees with the query moves the results. Queries with no relevant job are listed but left out of the averages.

`llm_checks.checker_self_test` runs the tools and the schema checks locally. `live_model_ran` stays false when no Gemini call was made. That false value is a result. It is not a substitute for a model score.

What these numbers do not mean:

- They do not mean the ranker is fair.
- They do not mean a high score is the job you should take.
- A live grounding check does not prove every sentence. It proves the cited ids were retrieved, the tools returned, and the JSON parsed.

Interview answers:

- Why can keyword beat semantic on a query? The relevant jobs share the exact words, and the embedding pulls in a near miss.
- Why can semantic beat keyword? The relevant posting paraphrases the query. Job 2 is the example built for "LLM" versus "large language models".
- What would you change next? More labeled queries, a second person labeling them, and an error analysis per query.

Exercise: run `POST /evaluation/run`. Pick the query with the biggest gap between keyword and semantic precision. Explain it from `why_relevant` and the retrieved ids.

## Phase 6 — Streamlit and Docker

Files: `frontend/streamlit_app.py`, `docker-compose.yml`, `docker/`.

Streamlit keeps a Python process that rebuilds the page from top to bottom on each click. Session state stores the chat transcript. The page talks to FastAPI with HTTP, so you can test the API with curl even when the UI is closed.

Docker packages the same commands into images. The backend image is large because PyTorch is installed for the embedding model. The SQLite file is stored in a volume at `./data` so it survives a container restart. `HF_HOME` points at that volume so the model download can be reused too.

Interview answers:

- Why is the UI a separate process? So the API can be tested and reused without the UI.
- Why SQLite inside the container rather than Postgres? One file is enough for this corpus. Postgres would matter for concurrent writers and managed backups.
- What is missing for a real deployment? Authentication, a real job source, a migration tool, request limits, and a model server that does not reload embeddings inside the web process.

## Measured on 26 Nov 2026, before the ranking fix

These numbers came from running `evaluate_search` on the 32 synthetic jobs and the 12 labeled queries, with the old weighted-sum formula and the fixed profile. The current numbers, on 26 queries, are in `docs/RANKING_FIX_REPORT.md`. Re-run `POST /evaluation/run` if the seed changes. Do not memorize them as permanent facts.

| System | Precision@5 | Recall@5 |
| --- | ---: | ---: |
| Keyword | 0.4667 | 0.9444 |
| Semantic | 0.4667 | 0.9653 |
| Hybrid | 0.1500 | 0.2847 |

Two queries are worth knowing by heart.

Query `q04`, "Machine learning jobs involving computer vision". Keyword returned jobs 5, 6, 7, 8, and 17. It found the vision engineer and missed the vision data scientist, job 24, because that posting does not say "machine learning". Semantic returned 5, 24, 7, 6, and 8. Recall went from 0.5 to 1.0.

Query `q01`, "Jobs involving Python and LLMs". Keyword returned 1, 3, 4, 2, and 5, so job 2 was included. Keyword did not understand "large language models". Job 2 matched the token "Python", and the tie-break put it in the top 5. Semantic returned 3, 18, 1, 4, and 20, and missed job 2. On this query the small embedding model did not put the paraphrase in the top 5.

Hybrid is lower because the evaluation profile is a Python and FastAPI candidate who prefers AI Engineer and Python Developer roles. Skill match and role match pull Python jobs up even when the query is about dashboards, vision, or MLOps. The labels measure topical relevance. Hybrid optimizes for that fixed person. The drop is a mismatch between the metric and the ranker, and it is a fair criticism of using those weights for every query.

## A walkthrough you can memorize

I built a job-matching service with a synthetic corpus of 32 postings. Keyword search is token overlap. Semantic search embeds the posting and the query with MiniLM and ranks them in FAISS by cosine similarity. Hybrid ranking multiplies that cosine by a profile factor, 0.60 + 0.30 × required-skill coverage + 0.10 × role match from a small role taxonomy, so the query decides relevance and the profile reorders within it. I evaluate all three with Precision@5 and Recall@5 against labels I wrote by hand. The assistant is a Gemini tool loop over the same database, followed by a structured answer that is checked against the ids the tools actually returned. I do not treat the score as a probability.

## Suggested order when we study this together

1. Start the API and walk one request through Swagger.
2. Read one seed job and one Pydantic model.
3. Compare one keyword result with one semantic result.
4. Change a weight in `config.py` and see the hybrid order move.
5. Read `run_agent` and the fake-model test.
6. Run the evaluator and explain one query in the table.
