from datetime import date

from app.models.job import Job


def make_job(job_id: int, title: str, skills: list[str], **extra) -> Job:
    """An unsaved Job with every field JobRead needs."""
    fields = {
        "id": job_id,
        "title": title,
        "company": "Example Co",
        "description": f"{title} role.",
        "required_skills": skills,
        "preferred_skills": [],
        "location": "Hyderabad",
        "job_type": "full-time",
        "experience_years": 1,
        "experience_level": "entry",
        "category": "Software Engineer",
        "posting_date": date(2026, 1, 1),
        "is_synthetic": True,
        "source": "synthetic",
        "skills_inferred": False,
    }
    fields.update(extra)
    return Job(**fields)
