# Ranking and Retrieval Fix Report

Date: 2026-11-27. All numbers below were produced by commands run on this date. Nothing here is estimated.

## Summary

- **The original 0.15 problem is fixed.** With one fixed Python/FastAPI profile applied to every query, hybrid Precision@5 went from **0.176 to 0.448**, and Recall@5 from **0.290 to 0.863**, on 25 judged queries. On the original 12 queries it went from **0.150 to 0.400**. A profile can no longer push unrelated jobs above relevant ones.
- **Truncation of skills is fixed.** Skills fell outside MiniLM's 256-token window in **55 of 124** live jobs before, and in **0** after.
- **Role matching now uses a taxonomy.** It handles aliases, related roles and rejection of unrelated roles. The false positives (`"AI"` matching "Retail", "engineer" matching any engineer) are gone.
- **Overall semantic and hybrid metrics improved slightly, not on every query.**
  - Semantic P@5 went from 0.456 to 0.480 over all judged queries.
  - On the original 12 queries alone, semantic fell from 0.467 to 0.433, because two queries got worse.
  - Hybrid with a query-derived profile (0.472) does not beat plain semantic search (0.480) on these query-only labels.
- **Tests:** 110 run, 110 passed (50 existing, 60 new).

The evaluation set is a small development set: 32 synthetic jobs and 26 queries. It catches regressions. It is not a benchmark, and none of these numbers show that the system is production-ready.

---

## 1. Root causes identified

| # | Problem | Where | Evidence |
|---|---|---|---|
| 1 | Semantic score rescaled with `(cos+1)/2`, which squeezes the useful range | `services/ranking.py` `semantic_component` | Relevant jobs average cosine 0.578, irrelevant 0.271. After the rescale: 0.789 vs 0.635, a gap of 0.15, or 0.09 after the 0.60 weight. |
| 2 | Additive hybrid formula lets the profile outvote the query | `ranking.py` `combine_scores`, `services/search.py` `search_hybrid` | Query "Data analyst roles using SQL and dashboards" with the fixed profile: top 5 were 7, 19, 30, 18, 16, with no data analyst job |
| 3 | Role match on raw substrings and generic words | `ranking.py` `role_component` | `"AI"` vs "Retail Sales Associate" scored 1.0. "AI Engineer" vs "Machine Learning Engineer" scored 0.5 because of the word "engineer". "Backend Engineer" vs "Backend Developer" scored only 0.5. |
| 4 | Embedding text put company and description before skills; MiniLM silently truncates at 256 tokens | `retrieval/keyword.py` `job_document`, used by `retrieval/index.py` `JobIndex._rebuild` | Skills outside the window for 55 of 124 live jobs |
| 5 | Exact-string skill matching; jobs with no skills always score 0 | `ranking.py` `skill_component` | "Postgres" vs "PostgreSQL" = 0. The skill vocabulary writes "Golang" while the seed writes "Go". 3 live jobs have no skills. |
| 6 | The same posting is ranked twice | `services/live_jobs.py` `live_search` | Google Jobs rows 197 and 203: same title, company, location and 4,621-character description, different `external_id` |
| 7 | Evaluation design | `evaluation/runner.py`, `evaluation/labels.py` | One fixed profile for every query; every `is_synthetic` row evaluated, including jobs added via `POST /jobs`; no label-integrity checks; no synonym, combination or unrelated queries |
| 8 | Duplicate IDs inflate recall | `evaluation/metrics.py` | `recall_at_k([1,1,1], {1,2})` returned 1.5 |
| 9 | Keyword tokenizer | `utils/text.py` `tokenize` | `"C#"` became `"c"`; "find" and "please" were kept as query terms |
| 10 | Small robustness gaps | `retrieval/index.py`, `services/search.py` | No guard for empty queries or duplicate job IDs; ties broken only by ID; weights not validated; index signature depended on list order, causing needless rebuilds |

**Verified correct and left unchanged:**

- FAISS position-to-ID mapping (`_ids` is built in the same sorted order as the vectors).
- Vector normalization: `normalize_embeddings=True`, float32, so the inner product equals cosine.
- `IndexFlatIP` with dimension 384.
- Index rebuild after `POST`/`PUT`/`DELETE /jobs` (`mark_stale`).
- Ranking order: live search fetches, then ranks; there are no post-ranking filters.

## 2. Files changed

| File | Change |
|---|---|
| `backend/app/services/roles.py` | **New.** Role taxonomy, normalization, `match_role`, `roles_in` |
| `backend/app/services/ranking.py` | Clipped semantic score, skill aliases, `HybridWeights`, new `combine_scores`, explanation |
| `backend/app/services/search.py` | `search_hybrid` uses the new scoring, removes duplicate IDs, has a deterministic tie-break, handles missing components; updated skill-gap note and semantic reason text |
| `backend/app/retrieval/index.py` | `embedding_text`, `token_count`, `build_stats`, truncation logging, guards for empty queries and duplicate IDs, signature independent of order |
| `backend/app/services/live_jobs.py` | `distinct_postings` before ranking |
| `backend/app/utils/text.py` | `C#` and `.NET` tokens kept; 14 filler words added to stopwords |
| `backend/app/evaluation/metrics.py` | Duplicate-safe hits; `None` recall for queries with no relevant jobs; averages skip `None` |
| `backend/app/evaluation/labels.py` | 14 new hand-labelled queries, `kind` field, `query_profile` |
| `backend/app/evaluation/runner.py` | Seed-only job set, label-integrity warnings, two hybrid runs, relevant-job counts |
| `backend/app/schemas/search.py` | `FORMULA` text |
| `frontend/streamlit_app.py` | Search quality page: shows the fourth run and label warnings, reads counts from the response, shorter metric labels |
| `backend/tests/test_roles.py`, `test_ranking.py`, `test_embeddings.py`, `factories.py` | **New** tests |
| `backend/tests/test_foundations.py`, `test_retrieval.py` | Updated two assertions for the new formula and labels; added one evaluation test |
| `README.md`, `docs/LEARNING.md` | Formula and label-count text |

No database model, API route, request schema or dependency was added or removed.

## 3. Bugs fixed

1. **Role substring false positives.** "AI" vs "Retail Sales Associate" now scores 0.0 (was 1.0).
2. **Generic-word role credit.** "AI Engineer" vs "Machine Learning Engineer" is now *related* (0.5) because the taxonomy says so, not because of the word "engineer". "Engineer" vs "Sales Engineer" is 0.0.
3. **Skills lost to truncation.** 55 → 0 live jobs.
4. **Profile overriding the query.** Fixed-profile P@5 went from 0.176 to 0.448.
5. **Score inflation for unrelated jobs.** For "Registered nurse for night shifts" the best job, Data Analyst, has cosine 0.24. It used to show as 0.62 ("62% match"); it now shows 0.24 semantic and 0.18 overall.
6. **Duplicate postings** are ranked once; the copy with the better provider rank is kept. In a live check ("python developer", 30 candidates) there were no duplicates in the results.
7. **Recall above 1** with duplicate IDs. It now reaches at most 1.0.
8. **Jobs added via `POST /jobs`** no longer enter the evaluation set. A warning reports them.
9. **`C#` vs `C`** are now different tokens.
10. **Skill spellings.** Postgres = PostgreSQL, JS = JavaScript, Golang = Go, K8s = Kubernetes, and about 30 other pairs in `SKILL_ALIASES`.

## 4. Role matching

Matching takes four steps:

1. **Normalize:** lowercase, turn punctuation into spaces, collapse whitespace. "Full-Stack" becomes "full stack".
2. **Drop seniority words** (junior, senior, lead, intern, and so on) and qualifiers after a comma, dash or bracket. "Senior Backend Developer, Payments" becomes "backend developer".
3. **Map each side to canonical role IDs** by longest alias phrase, matching whole words and without overlaps.
4. **Score the pair:**

| Case | Score | Example |
|---|---|---|
| Same normalized title | 1.0 `exact` | "Software Engineer" vs "Senior Software Engineer, Distributed Systems" |
| Same canonical role | 1.0 `alias` | "Backend Engineer" vs "Backend Developer"; "ML Engineer" vs "Machine Learning Engineer, Computer Vision" |
| Related canonical roles | 0.5 `related` | "Software Engineer" vs "Backend Developer"; "Data Scientist" vs "Data Analyst" |
| Both known, unrelated | 0.0 | "Java Developer" vs "JavaScript Developer"; "Data Analyst" vs "Backend Developer" |
| One side unknown | up to 0.5 `partial` | Share of specific (non-generic) words. "Machine Learning" vs "Machine Learning Engineer" = 0.5 |

The taxonomy has 21 canonical roles across software, data, ML/AI, infrastructure, QA, design and product. Each lists its aliases and related roles in one dictionary, `ROLE_TAXONOMY`, so adding a role means editing data, not adding conditionals. Relations are symmetric and checked at import time. All 32 seed titles map to a role (tested).

## 5. Embedding preprocessing

**Approach chosen:** put critical fields first and let the description fill the rest. This is the simplest option that guarantees the skills are embedded. Chunking and averaging would dilute the title and skills with boilerplate such as benefits and EEO text, and it would multiply encoding cost.

```
{title}. Skills: {required + preferred, deduplicated}. {category}, {level} level, {job type}. Location: {location}. {description}
```

- **Company is left out.** Names like "JobsForce India (recruiting for a confidential client)" carry no information about the work.
- **"unspecified" values are skipped.**
- **Lengths are measured with the model's own tokenizer.** `token_count` uses `model.tokenizer`, including special tokens; `max_seq_length` is 256.
- **Truncation is no longer silent.** `JobIndex.build_stats` records documents, the token limit, the number truncated and the longest length, and a log line reports truncation. On the 124 live jobs: 74 still exceed 256 tokens, but only their description tails are cut. The longest header (title through location) is 74 tokens.
- **Queries are embedded unchanged.** That is the asymmetric setup MiniLM was trained for. A query over 256 tokens is logged and still returns results (tested).
- **Keyword search is unchanged.** It still uses the full `job_document`, with no token limit.

## 6. FAISS changes

- The index type is still `IndexFlatIP` with dimension 384 over L2-normalized float32 vectors. Tests check the dimension, unit norm, and that index scores equal the dot product of separately encoded vectors (within 1e-5).
- Duplicate job IDs in the input are indexed once.
- The rebuild signature is the sorted ID list, so the same jobs in a different order no longer trigger a rebuild. Rebuilds are deterministic (tested: same IDs and the same scores within 1e-6 after `mark_stale`).
- **Compatibility:** the database schema is unchanged. Indexes are built in memory from the database at the first search after startup. `data/jobs.faiss` is a snapshot that is never loaded back, so there is nothing to migrate. Restarting the API is enough.

## 7. Hybrid ranking

### Final formula

```
semantic = clip(cosine, 0, 1)
skill    = matched required skills / required skills        (aliases folded)
role     = taxonomy score (1.0 / 0.5 / partial / 0)

overall  = semantic × (w_sem + w_skill × skill + w_role × role)
           with (w_sem, w_skill, w_role) = (0.60, 0.30, 0.10), normalized to sum to 1
```

### Why it changed

The additive form `0.6·sem + 0.3·skill + 0.1·role` gives a job with no topical match up to 0.40 just for matching the profile. On this corpus that was more than the semantic gap between relevant and irrelevant jobs, which explains the 0.15. In the multiplicative form, the query sets relevance and the profile scales it between 60% and 100%:

- **A relevant job can lose at most 40%.**
- **An unrelated job can never gain more than its own semantic score.** Hybrid ≤ semantic is tested.

### Weights

The numbers 0.60, 0.30 and 0.10 were kept; their meaning changed. No experiment was run to tune them, and they are not claimed to be optimal. They stay configurable (`SEMANTIC_WEIGHT`, `SKILL_WEIGHT`, `ROLE_WEIGHT`). `HybridWeights.from_values` rejects negative or non-finite values and a zero semantic weight, and normalizes the rest.

### Missing data

- **The profile has no skills or no roles:** that component is dropped for every job and the remaining weights are renormalized. With neither, hybrid equals semantic.
- **The job lists no skills:** skill = 0.5 (`UNKNOWN_SKILL_SCORE`), marked in the explanation. This midpoint means "no evidence either way". It is a judgment call, not a measured value.
- **NaN or out-of-range inputs** are clamped to [0, 1].

### Order and explanations

- **Ties** are broken by overall score, then semantic score, then job ID.
- **Each result's `reason`** shows the full arithmetic, the matched and missing skills, and the role-match kind.

### Worked example

Query "Data analyst roles using SQL and dashboards". Profile: skills Python, SQL, FastAPI, Git; target roles AI Engineer, Python Developer. This is the fixed evaluation profile. The cosines are from the current embedding text; the "old formula" column applies the old arithmetic to those same cosines, so it isolates the formula change.

| Job | Cosine | Skill | Role | Old formula | New formula |
|---|---|---|---|---|---|
| 26 Data Analyst | 0.626 | 0.50 (has SQL, Python; lacks Pandas, Tableau) | 0.0 | 0.6·(1.626/2) + 0.3·0.5 + 0.1·0 = **0.638** | 0.626 × (0.60 + 0.15 + 0) = **0.470** (rank 1) |
| 7 ML Engineer, Recommendations | 0.362 | 0.67 (has Python, SQL; lacks Recommender systems) | 0.5 | 0.6·(1.362/2) + 0.3·0.67 + 0.1·0.5 = **0.659** | 0.362 × (0.60 + 0.20 + 0.05) = **0.308** (rank 7) |

The role score is 0.5 in both versions, for different reasons. The old code gave it for the shared word "engineer". The new taxonomy gives it because AI Engineer and Machine Learning Engineer are listed as related.

Under the old formula, job 7 beats the data analyst job. Under the new one, 26 and 25 rank first. Job 7's better profile fit can't make up for having about half the topical relevance.

## 8. Evaluation dataset

- **26 queries over the 32 synthetic seed jobs** (`evaluation/labels.py`). 25 have at least one relevant job, with **69 relevance labels** in total. One query (q26, "Registered nurse for night shifts") has none on purpose: it is listed, precision is 0, and it is left out of averages because recall is undefined.
- **Query kinds:**
  - 14 topic queries: the original 12 plus "Python backend developer" and "Machine learning engineer".
  - 4 skill combinations: AI engineer + Python + FastAPI; software engineer + SQL; data analyst + Tableau; Java + Kafka.
  - 5 synonym queries: React frontend developer, entry-level software developer, ML engineer for NLP, artificial intelligence engineer, server-side developer.
  - 2 ambiguous queries: backend with cloud experience; engineer jobs in Hyderabad.
  - 1 unrelated query (the nurse query).
- **Labels** were written by reading each posting's title, skills and description. Each has a `why_relevant` note, and no search output was used to choose them. They are one person's judgment. q20 and q25 are explicitly ambiguous, and their notes say which reading was used.
- **Hybrid profiles:** `hybrid` uses a profile built mechanically from the query: vocabulary skills found by `skills_in` and taxonomy roles found by `roles_in`. Nothing is hand-picked per query. `hybrid_fixed_profile` is the old setup, kept as a robustness check.
- **Integrity:** only seed IDs are evaluated. Missing or retitled seed jobs, extra synthetic jobs, and labels pointing outside the seed all produce `label_warnings`. There were none in this run.

## 9. Before-and-after metrics

**How the baseline was produced.** The project is not a git repository, so `backend/app` was copied to `/tmp/jm_baseline` before any change. The same script ran the old copy and the new code on fresh seeded databases, with the same 26 queries and the same profiles, and both result sets were scored with the same duplicate-safe metric code. The baseline reproduces the earlier published numbers on q01–q12 exactly: keyword 0.4667/0.9444, semantic 0.4667/0.9653, fixed-profile hybrid 0.1500/0.2847.

Macro averages at k = 5:

| System | Queries | Baseline P@5 | Updated P@5 | Baseline R@5 | Updated R@5 |
|---|---|---|---|---|---|
| Keyword | all 25 judged | 0.4720 | 0.4720 | 0.8900 | 0.8900 |
| Semantic | all 25 judged | 0.4560 | **0.4800** | 0.8800 | **0.9200** |
| Hybrid, query profile | all 25 judged | 0.4480 | **0.4720** | 0.8767 | **0.9133** |
| Hybrid, fixed profile | all 25 judged | 0.1760 | **0.4480** | 0.2900 | **0.8633** |
| Semantic | original q01–q12 | 0.4667 | 0.4333 | 0.9653 | 0.9306 |
| Hybrid, fixed profile | original q01–q12 | 0.1500 | 0.4000 | 0.2847 | 0.8889 |
| Semantic | new q13–q25 | 0.4462 | 0.5231 | 0.8013 | 0.9103 |

The highest P@5 any system can reach on the 25 judged queries is 0.528, because 22 of them have fewer than 5 relevant jobs. No keyword top 5 changed on any query. Only q20 contains a new stopword ("experience"), and no query contains `C#`. The tokenizer fix is covered by unit tests, not by this set.

## 10. Per-query results

Each cell is P@5 / R@5, baseline → updated. "n" is the number of relevant jobs.

| Query | n | Semantic | Hybrid (query profile) | Hybrid (fixed profile) |
|---|---|---|---|---|
| q01 Python and LLMs | 4 | 0.60/0.75 → **0.40/0.50** ▼ | 0.20/0.25 → 0.40/0.50 | 0.00/0.00 → 0.40/0.50 |
| q02 Entry-level AI + RAG | 1 | 0.20/1.00 → 0.20/1.00 | same | same |
| q03 Backend, APIs and databases | 6 | 1.00/0.83 → **0.80/0.67** ▼ | 1.00/0.83 → **0.80/0.67** ▼ | 0.60/0.50 → 0.80/0.67 |
| q04 ML + computer vision | 2 | 0.40/1.00 → 0.40/1.00 | same | 0.20/0.50 → 0.40/1.00 |
| q05 Full stack JS internships | 1 | 0.20/1.00 → 0.20/1.00 | same | 0.00/0.00 → 0.20/1.00 |
| q06 Data analyst, SQL, dashboards | 3 | 0.60/1.00 → 0.60/1.00 | same | 0.00/0.00 → 0.60/1.00 |
| q07 Senior production LLM | 1 | 0.20/1.00 → 0.20/1.00 | same | 0.00/0.00 → 0.20/1.00 |
| q08 Python backend + FastAPI | 3 | 0.60/1.00 → 0.60/1.00 | same | 0.40/0.67 → 0.60/1.00 |
| q09 Entry data science/analytics | 2 | 0.40/1.00 → 0.40/1.00 | same | 0.00/0.00 → 0.40/1.00 |
| q10 React interfaces and APIs | 4 | 0.80/1.00 → 0.80/1.00 | same | 0.20/0.25 → 0.40/0.50 |
| q11 MLOps | 1 | 0.20/1.00 → 0.20/1.00 | same | 0.00/0.00 → 0.20/1.00 |
| q12 NLP text classification | 2 | 0.40/1.00 → 0.40/1.00 | same | 0.20/0.50 → 0.40/1.00 |
| q13 Python backend developer | 4 | 0.80/1.00 → 0.80/1.00 | 0.60/0.75 → 0.80/1.00 | 0.40/0.50 → 0.80/1.00 |
| q14 Machine learning engineer | 4 | 0.60/0.75 → 0.80/1.00 | 0.60/0.75 → 0.80/1.00 | 0.20/0.25 → 0.60/0.75 |
| q15 AI engineer + Python + FastAPI | 2 | 0.40/1.00 → 0.40/1.00 | same | 0.00/0.00 → 0.40/1.00 |
| q16 React frontend developer | 4 | 0.80/1.00 → 0.80/1.00 | same | 0.20/0.25 → 0.80/1.00 |
| q17 Software engineer + SQL | 2 | 0.20/0.50 → 0.40/1.00 | 0.40/1.00 → 0.40/1.00 | 0.20/0.50 → 0.40/1.00 |
| q18 Data analyst + Tableau | 2 | 0.40/1.00 → 0.40/1.00 | same | 0.00/0.00 → 0.40/1.00 |
| q19 Entry-level software developer | 6 | 0.60/0.50 → 0.80/0.67 | 0.40/0.33 → 0.60/0.50 | 0.80/0.67 → 1.00/0.83 |
| q20 Backend + cloud (ambiguous) | 2 | 0.20/0.50 → 0.20/0.50 | same | 0.00/0.00 → 0.00/0.00 |
| q21 Java + Kafka | 2 | 0.40/1.00 → 0.40/1.00 | same | 0.00/0.00 → 0.40/1.00 |
| q22 ML engineer for NLP | 1 | 0.20/1.00 → 0.20/1.00 | same | 0.00/0.00 → 0.20/1.00 |
| q23 AI engineer, LLM agents | 1 | 0.20/1.00 → 0.20/1.00 | same | 0.20/1.00 → 0.20/1.00 |
| q24 Server-side REST APIs | 6 | 0.60/0.50 → 0.80/0.67 | 1.00/0.83 → **0.80/0.67** ▼ | 0.40/0.33 → 0.80/0.67 |
| q25 Engineer jobs in Hyderabad (ambiguous) | 3 | 0.40/0.67 → 0.60/1.00 | 0.40/0.67 → 0.60/1.00 | 0.20/0.33 → 0.40/0.67 |
| q26 Registered nurse (unrelated) | 0 | 0.00/– → 0.00/– | same | same |

### Queries where ranking got worse (▼)

- **q01 semantic** (returned 3, 18, 19, 4, 17). Jobs 1 and 2 (AI engineers, LLM) dropped below Python developer jobs. The new text starts with "Python Developer. Skills: Python, …", which puts Python up front for those jobs, while the query's "LLMs" token matches weakly in MiniLM.
- **q03 semantic and hybrid** (16, 13, 14, 15, 29). Job 10, "Software Engineer, APIs", was replaced by job 29, a full stack role with REST and PostgreSQL.
- **q24 hybrid** (14, 16, 13, 15, 29). Same pattern: job 10 lost its place to job 29.

All three come from the new embedding text, not from the formula. Re-tuning the text against these 26 labels would be overfitting to the evaluation set, so it was not done. q01 and q03 are the first cases to look at if the embedding text changes again.

## 11. Tests executed

```
cd backend && ../.venv/bin/python -m pytest -q        ->  110 passed in 13.65s
pytest tests/test_roles.py tests/test_ranking.py tests/test_embeddings.py  ->  59 passed
```

| File | Tests | Covers |
|---|---|---|
| `test_roles.py` (new) | 27 | exact (case, punctuation, seniority, qualifiers), aliases, related, unrelated, unknown-role fallback, empty preferences, best of several roles, taxonomy integrity |
| `test_ranking.py` (new) | 23 | formula, clipping, bounds, missing components, invalid values, weight validation, skill aliases and duplicates, profile can't lift unrelated jobs, reorder within relevance, ties, duplicate jobs, duplicate postings, `C#`/`.NET`, stopwords, P@5/R@5, no results, fewer than 5, duplicates, no relevant jobs, k = 0, macro average |
| `test_embeddings.py` (new) | 9 | 384 dimensions, unit norm, index score = cosine, FAISS ID mapping, rebuild determinism, long description, long query, empty query or list, duplicate documents |
| `test_retrieval.py` | +1 | evaluation ignores jobs added after seeding; unrelated query has `None` recall |
| Existing 50 | 50 | unchanged except the two assertions noted in section 2 |

**Also verified by hand:**

- API over HTTP on a copy of the real database: `/search/keyword`, `/search/semantic`, `/search/hybrid`, `/skill-gap`, `/evaluation/run`, and 422 for an empty query, all correct.
- One live `/search/live` hybrid search ("python developer"): both sources returned results, 30 candidates, no duplicate postings, all scores on the new scale. This used one SerpApi search, recorded in the throwaway database copy, not in the real usage counter.
- Streamlit, in headless Chrome against that API:
  - The search page with "Best for my profile" rendered 20 cards with no error blocks.
  - The Search quality page rendered four metrics (0.47, 0.48, 0.47, 0.45) with no error blocks.
- The evaluation gives identical results on two consecutive runs.
- The editor reports no lint errors for the changed files. Ruff and pyflakes are not installed and were not run.

**Not tested:** the Gemini agent with a real model during this change (the 4 agent tests use a fake model; the tool output fields it reads are unchanged), and Docker.

## 12. Tests passed and failed

110 passed, 0 failed, 0 skipped. Two intermediate failures came from my own changes and were fixed before the final run: a result tuple index in `search_hybrid`, and a missing `skills_inferred` default in the test factory.

## 13. Remaining limitations

- **No experiment supports the weights.** The data has no profile-aware relevance labels, so the profile part of hybrid can't be validated. Hybrid does not beat semantic on query-only labels.
- **The dataset is small.** 26 queries on 32 short synthetic postings, labelled by one person. One query moves P@5 by 0.04, so differences under about 0.05 are not meaningful.
- **Live job tails are cut.** 74 of 124 live descriptions still lose their tail past 256 tokens. Requirements written late in a long posting are not embedded unless the skill extractor caught them.
- **The taxonomy and aliases are hand-written.** They cover common software, data and AI roles. Titles outside them fall back to word overlap, capped at 0.5.
- **The 0.5 for jobs with no skills is a convention, not a measurement.**
- **Shown percentages are lower.** Match percentages now track cosine: strong matches show about 45–60%, where the old scale showed 75–85%. The scores are still not probabilities.
- **Bad weight settings fail late.** A zero or negative semantic weight raises an error at request time (HTTP 500), not at startup.
- **Your saved profile limits role matching.** Its target roles are fields of study ("Artificial Intelligence", "Machine Learning", "Full-Stack Development") plus "AI Intern". Only "AI Intern" gives partial credit; editing them to job titles would make role matching useful.
- **Duplicates are only detected exactly.** Same title, company, location and description start; reworded reposts are not caught.

## 14. Rebuilding the FAISS index

No manual step is needed. Indexes live in memory and are built from the database:

1. Restart the API (`uvicorn app.main:app …`). The first search builds the practice-job index with the new embedding text. Each live search builds its own candidate index.
2. To force a rebuild without a restart, call any job write (`POST`/`PUT`/`DELETE /jobs`), which marks the index stale. Code can also call `JobIndex.mark_stale()`.
3. `data/jobs.faiss` and `data/job_ids.npy` are overwritten on the next rebuild. They are snapshots for inspection only and are never loaded, so deleting them is safe.
4. To check a build: `JobIndex.build_stats` shows `documents`, `token_limit`, `truncated` and `longest`.

## 15. How the ranking pipeline works

1. **Recall.**
   - Live search: JobsForce and Google Jobs each run their own keyword search, in parallel.
   - Practice routes: all 32 seed jobs are candidates.
2. **Store and remove duplicates.** Live rows are inserted or updated by `(source, external_id)`. Then `distinct_postings` drops repeats of the same posting.
3. **Embed.** Each candidate becomes `embedding_text` (title, skills, facts, location, description), is encoded by MiniLM, normalized, and added to an `IndexFlatIP`.
4. **Semantic score.** The query is encoded the same way, and FAISS returns the cosine for every candidate. `semantic = clip(cosine, 0, 1)`.
5. **Profile fit (hybrid only).**
   - Skill coverage over the job's required skills, with aliases folded.
   - Taxonomy role match between the target roles and the title.
   - Missing parts are dropped and the weights renormalized.
6. **Combine.** `overall = semantic × (0.60 + 0.30·skill + 0.10·role)`. Results are sorted by overall, then semantic, then ID, and truncated to `limit`.
7. **Explain.** Each result carries its component scores, matched and missing skills, and a `reason` string with the arithmetic, and the label "not a probability".

The response shapes are unchanged. `semantic_score` keeps its name but now holds the clipped cosine. `skill_match_score` and `role_preference_score` can be `null` when the profile does not provide that part. The frontend and agent tools already handle `null`.
