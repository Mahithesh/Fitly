"""Keyword overlap.

A query term counts as a hit only when the same token appears in the job text.
Shared meaning without a shared token does not count. That is the difference
from semantic search.
"""

from app.models.job import Job
from app.utils.text import tokenize


def job_document(job: Job) -> str:
    skills = " ".join(job.required_skills + job.preferred_skills)
    return " ".join(
        [
            job.title,
            job.company,
            job.description,
            skills,
            job.location,
            job.category,
            job.job_type,
            job.experience_level,
        ]
    )


def keyword_overlap(query: str, document: str) -> tuple[float, list[str]]:
    query_terms = list(dict.fromkeys(tokenize(query)))
    if not query_terms:
        return 0.0, []
    document_terms = set(tokenize(document))
    matched = [term for term in query_terms if term in document_terms]
    return len(matched) / len(query_terms), matched


def keyword_search(jobs: list[Job], query: str, limit: int) -> list[tuple[Job, float, list[str]]]:
    scored: list[tuple[Job, float, list[str]]] = []
    for job in jobs:
        score, matched = keyword_overlap(query, job_document(job))
        if score <= 0:
            continue
        scored.append((job, score, matched))
    scored.sort(key=lambda item: (-item[1], item[0].id))
    return scored[:limit]
