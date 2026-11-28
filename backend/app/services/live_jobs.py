"""Live search: fetch candidates from every configured source, store them,
re-rank them together.

Stage 1 is each source's own keyword search, run in parallel. Stage 2 is
this project's embedding or hybrid ranking over the merged candidates.
Live rows are deleted after LIVE_RETENTION because providers ask callers
not to keep their data for long.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.candidate import CandidateProfile
from app.models.job import Job
from app.retrieval.index import EmbeddingModelUnavailable, JobIndex
from app.schemas.search import FORMULA, LiveSearchQuery, LiveSearchResponse, SourceStatus
from app.services.search import search_hybrid, search_keyword, search_semantic
from app.sources import google_jobs, jobsforce
from app.sources.common import LiveBatch, LiveSourceError

logger = logging.getLogger(__name__)

LIVE_RETENTION = timedelta(hours=24)
SOURCES = (jobsforce, google_jobs)


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def purge_stale_live_jobs(db: Session, now: datetime | None = None) -> int:
    cutoff = (now or _now()) - LIVE_RETENTION
    stale = list(
        db.scalars(
            select(Job).where(
                Job.is_synthetic.is_(False),
                Job.fetched_at.is_not(None),
                Job.fetched_at < cutoff,
            )
        )
    )
    for job in stale:
        db.delete(job)
    if stale:
        db.commit()
    return len(stale)


def store_live_jobs(db: Session, records: list[dict]) -> list[tuple[Job, int]]:
    """Insert or refresh each record by (source, external_id). Returns (job, provider rank)."""
    fetched_at = _now()
    stored: list[tuple[Job, int]] = []
    seen: set[tuple[str, str]] = set()
    for record in records:
        fields = dict(record)
        rank = int(fields.pop("provider_rank"))
        key = (fields["source"], fields["external_id"])
        if key in seen:
            continue
        seen.add(key)
        job = db.scalars(
            select(Job).where(Job.source == fields["source"], Job.external_id == fields["external_id"])
        ).first()
        if job is None:
            job = Job(**fields)
            db.add(job)
        else:
            for name, value in fields.items():
                setattr(job, name, value)
        job.fetched_at = fetched_at
        stored.append((job, rank))
    db.commit()
    return stored


def _posting_key(job: Job) -> tuple[str, ...]:
    def norm(text: str | None) -> str:
        return " ".join((text or "").lower().split())

    return (norm(job.title), norm(job.company), norm(job.location), norm(job.description)[:500])


def distinct_postings(stored: list[tuple[Job, int]]) -> list[tuple[Job, int]]:
    """Drop repeats of the same posting under different external ids.

    Google Jobs can return one posting twice with different job ids. Same
    title, company, location, and description start count as one posting;
    the copy with the better provider rank is kept.
    """
    best: dict[tuple[str, ...], tuple[Job, int]] = {}
    for job, rank in stored:
        key = _posting_key(job)
        if key not in best or rank < best[key][1]:
            best[key] = (job, rank)
    kept = {id(job) for job, _ in best.values()}
    return [(job, rank) for job, rank in stored if id(job) in kept]


def fetch_all_sources(query: str, location: str) -> tuple[list[dict], list[SourceStatus]]:
    """Ask every source in parallel. One failing source does not stop the others."""
    configured = [source for source in SOURCES if source.is_configured()]
    statuses: dict[str, SourceStatus] = {
        source.PROVIDER: SourceStatus(
            provider=source.PROVIDER,
            label=source.PROVIDER_LABEL,
            status="not_configured",
            message="No API key is set, so this source was skipped.",
            attribution=source.ATTRIBUTION,
        )
        for source in SOURCES
        if source not in configured
    }

    def run(source) -> LiveBatch | LiveSourceError:
        try:
            return source.search_jobs(query, location, source.CANDIDATES)
        except LiveSourceError as exc:
            return exc

    records: list[dict] = []
    with ThreadPoolExecutor(max_workers=max(1, len(configured))) as pool:
        outcomes = list(pool.map(run, configured))
    for source, outcome in zip(configured, outcomes):
        if isinstance(outcome, LiveSourceError):
            statuses[source.PROVIDER] = SourceStatus(
                provider=source.PROVIDER,
                label=source.PROVIDER_LABEL,
                status="failed",
                message=str(outcome),
                attribution=source.ATTRIBUTION,
            )
            continue
        records.extend(outcome.jobs)
        statuses[source.PROVIDER] = SourceStatus(
            provider=source.PROVIDER,
            label=source.PROVIDER_LABEL,
            status="ok",
            candidates=len(outcome.jobs),
            total=outcome.total,
            message=source.status_note() if hasattr(source, "status_note") else None,
            attribution=source.ATTRIBUTION,
        )

    ordered = [statuses[source.PROVIDER] for source in SOURCES]
    if configured and all(status.status != "ok" for status in ordered):
        raise LiveSourceError(
            " ".join(f"{status.label}: {status.message}" for status in ordered if status.status == "failed")
        )
    return records, ordered


def live_search(
    db: Session,
    payload: LiveSearchQuery,
    profile: CandidateProfile | None,
    rank_query: str | None = None,
) -> LiveSearchResponse:
    """Fetch with payload.query, then rank by rank_query (defaults to the same text)."""
    if payload.ranking == "hybrid" and profile is None:
        raise ValueError("Hybrid ranking needs a saved candidate profile.")
    purge_stale_live_jobs(db)
    records, statuses = fetch_all_sources(payload.query, payload.location)
    stored = distinct_postings(store_live_jobs(db, records))

    jobs = [job for job, _ in stored]
    provider_ranks = {job.id: rank for job, rank in stored}
    rank_text = rank_query or payload.query
    ranking = payload.ranking
    fallback_note = ""
    base = {
        "query": payload.query,
        "rank_query": rank_text,
        "location": payload.location,
        "ranking": ranking,
        "sources": statuses,
        "candidates_fetched": len(jobs),
    }
    if not jobs:
        return LiveSearchResponse(
            **base,
            note="No source returned open jobs for this query. Try fewer or broader words.",
            results=[],
        )

    # A fresh in-memory index for just these candidates.
    candidate_index = JobIndex(persist=False)
    try:
        if payload.ranking == "hybrid":
            settings = get_settings()
            ranked = search_hybrid(
                candidate_index,
                jobs,
                rank_text,
                payload.limit,
                profile,
                settings.semantic_weight,
                settings.skill_weight,
                settings.role_weight,
            )
            formula = FORMULA
        else:
            ranked = search_semantic(candidate_index, jobs, rank_text, payload.limit)
            formula = None
    except EmbeddingModelUnavailable as exc:
        logger.warning("Embedding model unavailable; using keyword ranking: %s", exc)
        ranked = search_keyword(jobs, rank_text, payload.limit)
        ranking = "keyword"
        base["ranking"] = ranking
        formula = None
        fallback_note = "The embedding model was unavailable, so results use keyword matching instead."

    results = []
    for hit in ranked.results:
        hit.provider_rank = provider_ranks.get(hit.job.id)
        results.append(hit)
    used = ", ".join(f"{status.label} ({status.candidates})" for status in statuses if status.status == "ok")
    note = (
        f"{len(jobs)} candidates came from {used}. They were re-ranked together here by "
        f"{ranking} score. provider_rank is each job's position at its own source."
    )
    if fallback_note:
        note = f"{note} {fallback_note}"
    return LiveSearchResponse(
        **base,
        note=note,
        formula=formula,
        results=results,
    )
