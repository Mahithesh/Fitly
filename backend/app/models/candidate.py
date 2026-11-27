from sqlalchemy import JSON, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CandidateProfile(Base):
    """The single saved candidate.

    The product keeps one current profile so the agent and the ranker have a
    clear person to compare against. Posting again updates that same row.
    """

    __tablename__ = "candidate_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    skills: Mapped[list[str]] = mapped_column(JSON, default=list)
    education: Mapped[str] = mapped_column(Text, default="")
    experience: Mapped[str] = mapped_column(Text, default="")
    projects: Mapped[list[str]] = mapped_column(JSON, default=list)
    preferred_roles: Mapped[list[str]] = mapped_column(JSON, default=list)
    preferred_location: Mapped[str] = mapped_column(String(200), default="")
    job_type_preference: Mapped[str] = mapped_column(String(40), default="any")
