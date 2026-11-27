from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Category, ExperienceLevel, JobType


class JobCreate(BaseModel):
    """Fields a client sends to create a job. The server assigns the id."""

    title: str = Field(min_length=1, max_length=200)
    company: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1)
    required_skills: list[str] = Field(min_length=1)
    preferred_skills: list[str] = Field(default_factory=list)
    location: str = Field(min_length=1, max_length=200)
    job_type: JobType
    experience_years: int = Field(ge=0, le=50)
    experience_level: ExperienceLevel
    category: Category
    posting_date: date | None = None
    is_synthetic: bool = True


class JobUpdate(BaseModel):
    """Partial update. Only fields the client sends are changed."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    company: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1)
    required_skills: list[str] | None = Field(default=None, min_length=1)
    preferred_skills: list[str] | None = None
    location: str | None = Field(default=None, min_length=1, max_length=200)
    job_type: JobType | None = None
    experience_years: int | None = Field(default=None, ge=0, le=50)
    experience_level: ExperienceLevel | None = None
    category: Category | None = None
    posting_date: date | None = None
    is_synthetic: bool | None = None


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company: str
    description: str
    required_skills: list[str]
    preferred_skills: list[str]
    location: str
    job_type: str
    experience_years: int
    experience_level: str
    category: str
    posting_date: date
    is_synthetic: bool
    source: str = "synthetic"
    source_url: str | None = None
    apply_url: str | None = None
    salary_label: str | None = None
    publisher: str | None = None
    skills_inferred: bool = False


class JobList(BaseModel):
    total: int
    jobs: list[JobRead]
