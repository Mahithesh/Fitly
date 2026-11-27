"""Run search evaluation against the database.

The numbers in the response are computed here. They are not stored constants.
"""

from sqlalchemy.orm import Session

from app.config import get_settings
from app.evaluation.checks import (
    refers_to_retrieved_jobs,
    structured_output_is_valid,
    unsupported_job_ids,
)
from app.evaluation.labels import EVALUATION_PROFILE, LABELED_QUERIES, LabeledQuery, query_profile
from app.evaluation.metrics import macro_average, precision_at_k, recall_at_k
from app.models.candidate import CandidateProfile
from app.models.job import Job
from app.retrieval.index import JobIndex
from app.seed.jobs import SEED_JOBS
from app.services.jobs import all_jobs
from app.services.search import search_hybrid, search_keyword, search_semantic

K = 5


def _ids(response) -> list[int]:
    return [hit.job.id for hit in response.results]


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


def _system_report(name: str, per_query: list[dict]) -> dict:
    judged = [row for row in per_query if row["relevant_count"] > 0]
    return {
        "system": name,
        "precision_at_5": round(macro_average([row["precision_at_5"] for row in judged]), 4),
        "recall_at_5": round(macro_average([row["recall_at_5"] for row in judged]), 4),
        "queries_averaged": len(judged),
        "queries": per_query,
    }


def evaluation_jobs(db: Session) -> tuple[list[Job], list[str]]:
    """The seed jobs the labels were written against, plus any integrity warnings.

    Jobs added later through POST /jobs are also synthetic, but nobody judged
    them, so they are left out instead of silently changing the metrics.
    """
    seed = {item["id"]: item for item in SEED_JOBS}
    synthetic = [job for job in all_jobs(db) if job.is_synthetic]
    jobs = [job for job in synthetic if job.id in seed]
    warnings: list[str] = []
    missing = sorted(set(seed) - {job.id for job in jobs})
    if missing:
        warnings.append(f"Seed jobs missing from the database: {missing}. Their labels cannot be met.")
    edited = sorted(job.id for job in jobs if job.title != seed[job.id]["title"])
    if edited:
        warnings.append(f"Seed jobs whose title was edited after labeling: {edited}.")
    extra = len(synthetic) - len(jobs)
    if extra:
        warnings.append(f"{extra} synthetic job(s) added after seeding were left out of evaluation.")
    for item in LABELED_QUERIES:
        unknown = sorted(item.relevant_ids - set(seed))
        if unknown:
            warnings.append(f"{item.query_id} labels ids that are not seed jobs: {unknown}.")
    return jobs, warnings


def _row(item: LabeledQuery, retrieved: list[int]) -> dict:
    relevant = set(item.relevant_ids)
    return {
        "query_id": item.query_id,
        "query": item.text,
        "kind": item.kind,
        "why_relevant": item.why_relevant,
        "relevant_ids": sorted(relevant),
        "relevant_count": len(relevant),
        "retrieved_ids": retrieved,
        "precision_at_5": round(precision_at_k(retrieved, relevant, K), 4),
        "recall_at_5": _round(recall_at_k(retrieved, relevant, K)),
    }


def evaluate_search(db: Session) -> dict:
    # Labels refer to the seed ids. Live jobs have no labels, so they
    # would only add unjudged results to the top 5.
    jobs, warnings = evaluation_jobs(db)
    index = JobIndex(persist=False)
    settings = get_settings()
    weights = (settings.semantic_weight, settings.skill_weight, settings.role_weight)
    fixed_profile = CandidateProfile(**EVALUATION_PROFILE)
    rows: dict[str, list[dict]] = {"keyword": [], "semantic": [], "hybrid": [], "hybrid_fixed_profile": []}
    profiles: dict[str, dict] = {}

    for item in LABELED_QUERIES:
        profile_fields = query_profile(item.text)
        profiles[item.query_id] = {
            "skills": profile_fields["skills"],
            "preferred_roles": profile_fields["preferred_roles"],
        }
        retrieved = {
            "keyword": _ids(search_keyword(jobs, item.text, limit=K)),
            "semantic": _ids(search_semantic(index, jobs, item.text, limit=K)),
            "hybrid": _ids(search_hybrid(index, jobs, item.text, K, CandidateProfile(**profile_fields), *weights)),
            "hybrid_fixed_profile": _ids(search_hybrid(index, jobs, item.text, K, fixed_profile, *weights)),
        }
        for name, ids in retrieved.items():
            rows[name].append(_row(item, ids))

    return {
        "k": K,
        "job_count": len(jobs),
        "query_count": len(LABELED_QUERIES),
        "queries_with_relevant_jobs": sum(1 for item in LABELED_QUERIES if item.relevant_ids),
        "relevant_labels_total": sum(len(item.relevant_ids) for item in LABELED_QUERIES),
        "averaging": "macro",
        "label_warnings": warnings,
        "hybrid_profile": "Built per query from the skills and roles the query names.",
        "hybrid_query_profiles": profiles,
        "fixed_profile": EVALUATION_PROFILE,
        "disclaimer": (
            "Precision and recall describe agreement with the hand-made labels on a small development set "
            "of synthetic jobs. They are not a representative benchmark and do not measure whether a "
            "candidate would receive an offer."
        ),
        "notes": [
            "Only the 32 seed practice jobs are evaluated. Live jobs from JobsForce India and "
            "Google Jobs have no relevance labels and change daily.",
            "Precision@5 divides by 5 even when fewer than 5 jobs are returned.",
            "Recall@5 divides by the number of labeled relevant jobs, not by 5.",
            "Queries with no relevant job are listed but left out of both averages.",
            "Keyword search counts shared tokens. It does not understand synonyms.",
            "Semantic search ranks by cosine similarity of MiniLM embeddings through FAISS.",
            "hybrid gives each query a profile made only of the skills and roles it names. "
            "hybrid_fixed_profile uses one Python/FastAPI candidate for every query, to show how far "
            "a profile that disagrees with the query moves the results.",
            "The hybrid formula is an experiment: semantic * (0.60 + 0.30 skill + 0.10 role).",
        ],
        "keyword": _system_report("keyword", rows["keyword"]),
        "semantic": _system_report("semantic", rows["semantic"]),
        "hybrid": _system_report("hybrid", rows["hybrid"]),
        "hybrid_fixed_profile": _system_report("hybrid_fixed_profile", rows["hybrid_fixed_profile"]),
    }


def checker_self_test(db: Session) -> dict:
    """Show that the grounding and schema checks behave on known inputs.

    This is a test of the checker. It is not a score for Gemini. It runs only
    the tools that read the database, so it makes no calls to job sources.
    """
    from app.agent.tools import ToolExecutor

    executor = ToolExecutor(db, JobIndex(persist=False))
    tool_results = {
        "get_candidate_profile": executor.run("get_candidate_profile", {}),
        "get_job_details": executor.run("get_job_details", {"job_id": 13}),
        "analyze_skill_gap": executor.run("analyze_skill_gap", {"job_id": 13}),
        "invalid_arguments": executor.run("search_jobs", {"query": "", "limit": 3}),
        "missing_job": executor.run("get_job_details", {"job_id": 99999}),
    }
    retrieved = set(tool_results["get_job_details"].get("job_ids", []))
    accepted = structured_output_is_valid({"answer": "Job 13 uses FastAPI.", "cited_job_ids": [13]})
    rejected = not structured_output_is_valid({"cited_job_ids": [13]})
    grounded = refers_to_retrieved_jobs("See job id 13.", [13], retrieved or {13})
    flagged = unsupported_job_ids("See job id 99999.", [99999], retrieved)
    return {
        "description": "Local checks against the database and the schema. Not a live model score.",
        "tool_success": {
            name: bool(payload.get("ok"))
            for name, payload in tool_results.items()
            if name not in {"invalid_arguments", "missing_job"}
        },
        "invalid_arguments_rejected": tool_results["invalid_arguments"].get("ok") is False,
        "missing_job_reported": tool_results["missing_job"].get("ok") is False,
        "structured_output_accepts_valid_payload": accepted,
        "structured_output_rejects_invalid_payload": rejected,
        "grounding_checker_accepts_retrieved_id": grounded,
        "grounding_checker_flags_unknown_ids": flagged,
    }
