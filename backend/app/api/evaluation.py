from fastapi import APIRouter, HTTPException, Query

from app.agent.runner import GeminiNotConfigured, run_agent
from app.api.deps import DbSession, SearchIndex
from app.evaluation.checks import refers_to_retrieved_jobs, unsupported_job_ids
from app.evaluation.runner import checker_self_test, evaluate_search

router = APIRouter(tags=["evaluation"])

LIVE_QUESTION = "Find current Python developer jobs in India. Cite each job id you use."


@router.post("/evaluation/run")
def run_evaluation(
    db: DbSession,
    index: SearchIndex,
    include_live: bool = Query(default=False),
) -> dict:
    """Compute search metrics from the labeled queries.

    Pass include_live=true to also score one Gemini answer. That call is skipped
    when the API key is missing, and no score is invented in its place.
    """
    report = evaluate_search(db)
    llm_checks: dict = {
        "live_model_ran": False,
        "skipped_reason": None,
        "checker_self_test": checker_self_test(db),
        "live": None,
    }
    if not include_live:
        llm_checks["skipped_reason"] = (
            "Live model scoring did not run. Send include_live=true to score one Gemini answer. "
            "Search metrics above were computed from the database."
        )
        report["llm_checks"] = llm_checks
        return report

    try:
        chat = run_agent(db, index, LIVE_QUESTION)
    except GeminiNotConfigured as exc:
        llm_checks["skipped_reason"] = str(exc)
        report["llm_checks"] = llm_checks
        return report
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini request failed: {exc}") from exc

    retrieved = set(chat.retrieved_job_ids)
    llm_checks["live_model_ran"] = True
    llm_checks["live"] = {
        "question": LIVE_QUESTION,
        "answer": chat.answer,
        "refers_to_retrieved_jobs": refers_to_retrieved_jobs(
            chat.answer, chat.cited_job_ids, retrieved
        ),
        "unsupported_job_ids": unsupported_job_ids(chat.answer, chat.cited_job_ids, retrieved),
        "tool_calls_succeeded": bool(chat.tool_trace) and all(step.success for step in chat.tool_trace),
        "structured_output_valid": chat.structured_output_valid,
        "tools_called": [step.name for step in chat.tool_trace],
        "cited_job_ids": chat.cited_job_ids,
        "retrieved_job_ids": chat.retrieved_job_ids,
        "grounding_warnings": chat.grounding_warnings,
        "limitation": (
            "These checks look at citations, tool status, and JSON shape. "
            "They do not prove every sentence is correct."
        ),
    }
    report["llm_checks"] = llm_checks
    return report
