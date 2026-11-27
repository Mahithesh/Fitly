"""Tools the agent can call.

Each tool reads live job sources or the database. The model does not invent
the rows. Arguments are checked with Pydantic before anything runs.
"""

from typing import Literal

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.retrieval.index import JobIndex
from app.schemas.job import JobRead
from app.schemas.profile import ProfileRead
from app.schemas.search import LiveSearchQuery, LiveSearchResponse
from app.services.jobs import get_job
from app.services.live_jobs import live_search
from app.services.profiles import get_profile
from app.services.search import provider_query, recommendation_query, skill_gap


class SearchJobsArgs(BaseModel):
    query: str = Field(min_length=1, max_length=300)
    location: str = Field(default="", max_length=100)
    limit: int = Field(default=5, ge=1, le=10)
    ranking: Literal["semantic", "hybrid"] = "semantic"


class JobIdArgs(BaseModel):
    job_id: int = Field(ge=1)


class LimitArgs(BaseModel):
    limit: int = Field(default=5, ge=1, le=10)


class EmptyArgs(BaseModel):
    pass


ARG_MODELS: dict[str, type[BaseModel]] = {
    "search_jobs": SearchJobsArgs,
    "get_job_details": JobIdArgs,
    "analyze_skill_gap": JobIdArgs,
    "recommend_jobs": LimitArgs,
    "get_candidate_profile": EmptyArgs,
}


def _plain(arguments) -> dict:
    if not arguments:
        return {}
    if isinstance(arguments, BaseModel):
        return arguments.model_dump()
    return {str(key): value for key, value in dict(arguments).items()}


class ToolExecutor:
    def __init__(self, db: Session, index: JobIndex) -> None:
        self.db = db
        self.index = index

    def run(self, name: str, arguments) -> dict:
        model = ARG_MODELS.get(name)
        if model is None:
            return {"ok": False, "error": f"Unknown tool: {name}", "job_ids": []}
        try:
            parsed = model.model_validate(_plain(arguments))
        except ValidationError as exc:
            return {"ok": False, "error": str(exc), "job_ids": []}
        try:
            handler = getattr(self, name)
            payload = handler(parsed)
        except Exception as exc:
            return {"ok": False, "error": str(exc), "job_ids": []}
        payload.setdefault("job_ids", [])
        return payload

    def search_jobs(self, args: SearchJobsArgs) -> dict:
        profile = get_profile(self.db)
        if args.ranking == "hybrid" and profile is None:
            return {"ok": False, "error": "No candidate profile is saved. Hybrid ranking needs one.", "job_ids": []}
        response = live_search(
            self.db,
            LiveSearchQuery(query=args.query, location=args.location, limit=args.limit, ranking=args.ranking),
            profile,
        )
        return _live_payload(response)

    def get_job_details(self, args: JobIdArgs) -> dict:
        job = get_job(self.db, args.job_id)
        if job is None:
            return {"ok": False, "error": f"No job with id {args.job_id}", "job_ids": []}
        return {
            "ok": True,
            "job": JobRead.model_validate(job).model_dump(mode="json"),
            "job_ids": [job.id],
        }

    def analyze_skill_gap(self, args: JobIdArgs) -> dict:
        profile = get_profile(self.db)
        if profile is None:
            return {"ok": False, "error": "No candidate profile is saved.", "job_ids": []}
        job = get_job(self.db, args.job_id)
        if job is None:
            return {"ok": False, "error": f"No job with id {args.job_id}", "job_ids": []}
        gap = skill_gap(profile, job)
        payload = {"ok": True, "skill_gap": gap.model_dump(), "job_ids": [job.id]}
        if job.skills_inferred:
            payload["skills_note"] = "This job's skills were matched from its description against a fixed list."
        return payload

    def recommend_jobs(self, args: LimitArgs) -> dict:
        profile = get_profile(self.db)
        if profile is None:
            return {"ok": False, "error": "No candidate profile is saved.", "job_ids": []}
        query = provider_query(profile)
        if not query:
            return {
                "ok": False,
                "error": "The profile has no skills and no preferred roles to recommend from.",
                "job_ids": [],
            }
        response = live_search(
            self.db,
            LiveSearchQuery(query=query, limit=args.limit, ranking="hybrid"),
            profile,
            rank_query=recommendation_query(profile),
        )
        payload = _live_payload(response)
        payload["query_sent_to_sources"] = query
        payload["disclaimer"] = response.disclaimer
        return payload

    def get_candidate_profile(self, args: EmptyArgs) -> dict:
        del args
        profile = get_profile(self.db)
        if profile is None:
            return {"ok": False, "error": "No candidate profile is saved.", "job_ids": []}
        return {
            "ok": True,
            "profile": ProfileRead.model_validate(profile).model_dump(),
            "job_ids": [],
        }

    def callables(self) -> list:
        """Plain functions for Gemini. Bound methods would expose `self`."""
        executor = self

        def search_jobs(query: str, location: str = "", limit: int = 5, ranking: str = "semantic") -> dict:
            """Fetch current open jobs in India from JobsForce India and Google Jobs, then rank them.

            Google Jobs results include postings that first appeared on sites
            such as LinkedIn and Naukri.

            Args:
                query: The role or kind of work, for example "graphic designer".
                location: Optional Indian city, for example "Pune".
                limit: Maximum number of jobs, from 1 to 10.
                ranking: semantic, or hybrid to also use the saved profile.
            """
            return executor.run(
                "search_jobs", {"query": query, "location": location, "limit": limit, "ranking": ranking}
            )

        def get_job_details(job_id: int) -> dict:
            """Return one stored job. job_id is the integer id from search results."""
            return executor.run("get_job_details", {"job_id": job_id})

        def analyze_skill_gap(job_id: int) -> dict:
            """Compare the saved candidate profile with one job's required skills."""
            return executor.run("analyze_skill_gap", {"job_id": job_id})

        def recommend_jobs(limit: int = 5) -> dict:
            """Fetch live jobs for the saved profile's first preferred role and rank them with the hybrid formula."""
            return executor.run("recommend_jobs", {"limit": limit})

        def get_candidate_profile() -> dict:
            """Return the candidate profile currently saved in the database."""
            return executor.run("get_candidate_profile", {})

        return [
            search_jobs,
            get_job_details,
            analyze_skill_gap,
            recommend_jobs,
            get_candidate_profile,
        ]


def _live_payload(response: LiveSearchResponse) -> dict:
    summaries = [_summary(hit) for hit in response.results]
    return {
        "ok": True,
        "sources": [
            {"label": status.label, "status": status.status, "candidates": status.candidates}
            for status in response.sources
        ],
        "candidates_fetched": response.candidates_fetched,
        "jobs": summaries,
        "job_ids": [row["id"] for row in summaries],
    }


def _summary(hit) -> dict:
    job = hit.job
    return {
        "id": job.id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "required_skills": job.required_skills,
        "skills_inferred": job.skills_inferred,
        "source": job.source,
        "published_on": job.publisher,
        "source_url": job.source_url,
        "salary": job.salary_label,
        "provider_rank": hit.provider_rank,
        "overall_score": hit.overall_score,
        "semantic_score": hit.semantic_score,
        "skill_match_score": hit.skill_match_score,
        "role_preference_score": hit.role_preference_score,
        "matched_skills": hit.matched_skills,
        "missing_skills": hit.missing_skills,
        "reason": hit.reason,
    }
