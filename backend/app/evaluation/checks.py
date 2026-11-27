"""Checks on agent output.

These checks look at ids, tool status, and schema shape. They cannot prove
that every sentence in the answer is true.
"""

import re

from pydantic import ValidationError

from app.schemas.agent import AgentAnswer

JOB_ID_PATTERN = re.compile(r"job\s*(?:id|#)\s*(\d+)", re.IGNORECASE)


def mentioned_job_ids(answer: str) -> set[int]:
    return {int(value) for value in JOB_ID_PATTERN.findall(answer)}


def unsupported_job_ids(answer: str, cited_job_ids: list[int], retrieved_job_ids: set[int]) -> list[int]:
    cited = set(cited_job_ids) | mentioned_job_ids(answer)
    return sorted(job_id for job_id in cited if job_id not in retrieved_job_ids)


def refers_to_retrieved_jobs(answer: str, cited_job_ids: list[int], retrieved_job_ids: set[int]) -> bool:
    if not retrieved_job_ids:
        return False
    cited = set(cited_job_ids) | mentioned_job_ids(answer)
    return bool(cited & retrieved_job_ids)


def structured_output_is_valid(payload: object) -> bool:
    try:
        AgentAnswer.model_validate(payload)
    except ValidationError:
        return False
    return True
