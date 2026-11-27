from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.job import JobRead

DISCLAIMER = (
    "These scores are an experimental weighted sum. "
    "They are not probabilities, confidence levels, or a hiring decision."
)

FORMULA = (
    "overall = semantic_score * (semantic_weight + skill_weight * skill_match_score "
    "+ role_weight * role_preference_score), with the weights normalized to sum to 1 "
    "over the components the profile provides"
)


class SearchQuery(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=5, ge=1, le=20)


class RecommendRequest(BaseModel):
    limit: int = Field(default=5, ge=1, le=20)


class SkillGapRequest(BaseModel):
    job_id: int = Field(ge=1)


class JobMatch(BaseModel):
    job: JobRead
    keyword_score: float | None = None
    matched_terms: list[str] = Field(default_factory=list)
    semantic_similarity: float | None = None
    semantic_score: float | None = None
    skill_match_score: float | None = None
    role_preference_score: float | None = None
    overall_score: float | None = None
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    provider_rank: int | None = None
    reason: str


class SearchResponse(BaseModel):
    query: str
    method: str
    results: list[JobMatch]


class HybridResponse(BaseModel):
    query: str
    method: str = "hybrid"
    weights: dict[str, float]
    formula: str = FORMULA
    profile_name: str
    disclaimer: str = DISCLAIMER
    results: list[JobMatch]


class LiveSearchQuery(BaseModel):
    query: str = Field(min_length=1, max_length=300)
    location: str = Field(default="", max_length=100)
    limit: int = Field(default=10, ge=1, le=20)
    ranking: Literal["semantic", "hybrid"] = "semantic"


class SourceStatus(BaseModel):
    provider: str
    label: str
    status: Literal["ok", "failed", "not_configured"]
    candidates: int = 0
    total: int | None = None
    message: str | None = None
    attribution: str


class LiveSearchResponse(BaseModel):
    query: str
    rank_query: str
    location: str
    ranking: str
    sources: list[SourceStatus]
    candidates_fetched: int
    note: str
    formula: str | None = None
    disclaimer: str = DISCLAIMER
    results: list[JobMatch]


class SkillGapResponse(BaseModel):
    job_id: int
    job_title: str
    skill_match_score: float
    matched_skills: list[str]
    missing_skills: list[str]
    preferred_matched: list[str]
    preferred_missing: list[str]
    extra_candidate_skills: list[str]
    note: str
