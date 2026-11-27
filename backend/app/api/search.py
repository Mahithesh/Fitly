from fastapi import APIRouter, HTTPException

from app.api.deps import DbSession, SearchIndex
from app.config import get_settings
from app.schemas.search import (
    HybridResponse,
    LiveSearchQuery,
    LiveSearchResponse,
    RecommendRequest,
    SearchQuery,
    SearchResponse,
    SkillGapRequest,
    SkillGapResponse,
)
from app.services.jobs import get_job, practice_jobs
from app.services.live_jobs import live_search
from app.services.profiles import get_profile
from app.services.search import (
    provider_query,
    recommendation_query,
    search_hybrid,
    search_keyword,
    search_semantic,
    skill_gap,
)
from app.sources.common import LiveSourceError

router = APIRouter(tags=["search"])


def _require_profile(db):
    profile = get_profile(db)
    if profile is None:
        raise HTTPException(
            status_code=400,
            detail="Add your resume on the Profile page first.",
        )
    return profile


@router.post("/search/keyword", response_model=SearchResponse)
def keyword(payload: SearchQuery, db: DbSession) -> SearchResponse:
    """Baseline over the labeled practice jobs, the same set evaluation uses."""
    return search_keyword(practice_jobs(db), payload.query, payload.limit)


@router.post("/search/semantic", response_model=SearchResponse)
def semantic(payload: SearchQuery, db: DbSession, index: SearchIndex) -> SearchResponse:
    """Baseline over the labeled practice jobs, the same set evaluation uses."""
    return search_semantic(index, practice_jobs(db), payload.query, payload.limit)


@router.post("/search/hybrid", response_model=HybridResponse)
def hybrid(payload: SearchQuery, db: DbSession, index: SearchIndex) -> HybridResponse:
    """Baseline over the labeled practice jobs, the same set evaluation uses."""
    profile = _require_profile(db)
    settings = get_settings()
    return search_hybrid(
        index,
        practice_jobs(db),
        payload.query,
        payload.limit,
        profile,
        settings.semantic_weight,
        settings.skill_weight,
        settings.role_weight,
    )


@router.post("/search/live", response_model=LiveSearchResponse)
def live(payload: LiveSearchQuery, db: DbSession) -> LiveSearchResponse:
    """Fetch open jobs in India from every configured source, then re-rank them here.

    JobsForce India and Google Jobs each pick candidates by keyword. This
    route ranks the merged candidates by embedding similarity, or by the
    hybrid formula when ranking is "hybrid". Live rows are kept for 24 hours.
    """
    profile = get_profile(db)
    if payload.ranking == "hybrid" and profile is None:
        raise HTTPException(
            status_code=400,
            detail="Add your resume on the Profile page to sort jobs by your profile.",
        )
    try:
        return live_search(db, payload, profile)
    except LiveSourceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/recommendations", response_model=LiveSearchResponse)
def recommendations(payload: RecommendRequest, db: DbSession) -> LiveSearchResponse:
    """Live jobs for the saved profile.

    The first preferred role is sent to the job sources. The candidates are
    then ranked by the hybrid formula against the full profile text.
    """
    profile = _require_profile(db)
    query = provider_query(profile)
    if not query:
        raise HTTPException(
            status_code=400,
            detail="Add at least one skill or target role to your profile to see jobs for you.",
        )
    # No city filter: a preferred location such as "Remote" would make the
    # sources' city filters return nothing.
    request = LiveSearchQuery(query=query, limit=payload.limit, ranking="hybrid")
    try:
        return live_search(db, request, profile, rank_query=recommendation_query(profile))
    except LiveSourceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/skill-gap", response_model=SkillGapResponse)
def gap(payload: SkillGapRequest, db: DbSession) -> SkillGapResponse:
    profile = _require_profile(db)
    job = get_job(db, payload.job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"No job with id {payload.job_id}")
    return skill_gap(profile, job)
