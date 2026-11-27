from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Job(Base):
    """One job posting: synthetic seed data, a manual entry, or a live listing.

    Skill lists are stored as JSON. SQLite has no array type, and these lists
    are small enough that a separate skills table would add complexity without
    teaching a new retrieval idea.
    """

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    company: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    required_skills: Mapped[list[str]] = mapped_column(JSON)
    preferred_skills: Mapped[list[str]] = mapped_column(JSON, default=list)
    location: Mapped[str] = mapped_column(String(200))
    job_type: Mapped[str] = mapped_column(String(40))
    experience_years: Mapped[int] = mapped_column(Integer)
    experience_level: Mapped[str] = mapped_column(String(20))
    category: Mapped[str] = mapped_column(String(80))
    posting_date: Mapped[date] = mapped_column(Date)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(40), default="synthetic", server_default="synthetic")
    external_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    apply_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    salary_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    publisher: Mapped[str | None] = mapped_column(String(120), nullable=True)
    skills_inferred: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
