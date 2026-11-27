from app.models.candidate import CandidateProfile
from app.models.job import Job
from app.resume.parse import JOB_WORD
from app.retrieval.index import JobIndex
from app.retrieval.keyword import job_document, keyword_overlap, keyword_search
from app.schemas.search import (
    DISCLAIMER,
    FORMULA,
    HybridResponse,
    JobMatch,
    SearchResponse,
    SkillGapResponse,
)
from app.services.ranking import (
    UNKNOWN_SKILL_SCORE,
    HybridWeights,
    combine_scores,
    explain_hybrid,
    semantic_component,
    skill_component,
)
from app.services.roles import match_role


def _read_job(job: Job):
    from app.schemas.job import JobRead

    return JobRead.model_validate(job)


def search_keyword(jobs: list[Job], query: str, limit: int) -> SearchResponse:
    results: list[JobMatch] = []
    for job, score, matched in keyword_search(jobs, query, limit):
        shown = ", ".join(matched) or "none"
        results.append(
            JobMatch(
                job=_read_job(job),
                keyword_score=round(score, 4),
                matched_terms=matched,
                reason=(
                    f"Keyword overlap {score:.2f}. Matched query terms: {shown}. "
                    "Words that are absent do not count, even when the meaning is close."
                ),
            )
        )
    return SearchResponse(query=query, method="keyword", results=results)


def search_semantic(index: JobIndex, jobs: list[Job], query: str, limit: int) -> SearchResponse:
    hits = {job_id: score for job_id, score in index.search(jobs, query, limit)}
    by_id = {job.id: job for job in jobs}
    results: list[JobMatch] = []
    for job_id, cosine in sorted(hits.items(), key=lambda item: (-item[1], item[0]))[:limit]:
        score = semantic_component(cosine)
        results.append(
            JobMatch(
                job=_read_job(by_id[job_id]),
                semantic_similarity=round(cosine, 4),
                semantic_score=round(score, 4),
                reason=(
                    f"Cosine similarity {cosine:.2f}, semantic score {score:.2f} (cosine clipped to 0-1). "
                    "This compares embedding direction, not shared keywords."
                ),
            )
        )
    return SearchResponse(query=query, method="semantic", results=results)


def search_hybrid(
    index: JobIndex,
    jobs: list[Job],
    query: str,
    limit: int,
    profile: CandidateProfile,
    semantic_weight: float,
    skill_weight: float,
    role_weight: float,
) -> HybridResponse:
    weights = HybridWeights.from_values(semantic_weight, skill_weight, role_weight)
    unique_jobs = list({job.id: job for job in jobs}.values())
    similarities = dict(index.search(unique_jobs, query, limit=len(unique_jobs)))
    has_skills = any(skill.strip() for skill in profile.skills)
    has_roles = any(role.strip() for role in profile.preferred_roles)
    ranked: list[tuple[float, float, int, JobMatch]] = []
    for job in unique_jobs:
        if job.id not in similarities:
            continue
        cosine = similarities[job.id]
        skills = skill_component(profile.skills, job.required_skills, job.preferred_skills)
        role = match_role(profile.preferred_roles, job.title) if has_roles else None
        skill_score = None
        if has_skills:
            skill_score = skills.score if skills.job_lists_skills else UNKNOWN_SKILL_SCORE
        score = combine_scores(
            semantic_component(cosine),
            skill_score,
            role.score if role else None,
            weights,
        )
        keyword_score, matched_terms = keyword_overlap(query, job_document(job))
        match = JobMatch(
            job=_read_job(job),
            keyword_score=round(keyword_score, 4),
            matched_terms=matched_terms,
            semantic_similarity=round(cosine, 4),
            semantic_score=round(score.semantic, 4),
            skill_match_score=None if score.skill is None else round(score.skill, 4),
            role_preference_score=None if score.role is None else round(score.role, 4),
            overall_score=round(score.overall, 4),
            matched_skills=skills.matched_skills,
            missing_skills=skills.missing_skills,
            reason=explain_hybrid(score, cosine, skills, role),
        )
        ranked.append((score.overall, score.semantic, job.id, match))
    ranked.sort(key=lambda item: (-item[0], -item[1], item[2]))
    return HybridResponse(
        query=query,
        weights={
            "semantic": semantic_weight,
            "skill": skill_weight,
            "role": role_weight,
        },
        formula=FORMULA,
        profile_name=profile.name,
        disclaimer=DISCLAIMER,
        results=[item[3] for item in ranked[:limit]],
    )


def skill_gap(profile: CandidateProfile, job: Job) -> SkillGapResponse:
    skills = skill_component(profile.skills, job.required_skills, job.preferred_skills)
    return SkillGapResponse(
        job_id=job.id,
        job_title=job.title,
        skill_match_score=round(skills.score, 4),
        matched_skills=skills.matched_skills,
        missing_skills=skills.missing_skills,
        preferred_matched=skills.preferred_matched,
        preferred_missing=skills.preferred_missing,
        extra_candidate_skills=skills.extra_candidate_skills,
        note=(
            "Skill match is the fraction of required skills found on the profile "
            "after lowercasing and folding a short list of spellings (for example "
            "Postgres and PostgreSQL). It is not a probability, and other synonyms "
            "still count as different skills."
        ),
    )


def recommendation_query(profile: CandidateProfile) -> str:
    parts = list(profile.preferred_roles) + list(profile.skills)
    return " ".join(part for part in parts if part.strip())


def provider_query(profile: CandidateProfile) -> str:
    """A short query for job boards. Their keyword search returns little for a long list of words."""
    roles = [role.strip() for role in profile.preferred_roles if role.strip()]
    titles = [role for role in roles if JOB_WORD.search(role)] or roles
    if titles:
        return titles[0]
    return " ".join(skill.strip() for skill in profile.skills[:2] if skill.strip())
