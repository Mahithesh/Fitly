from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.candidate import CandidateProfile
from app.schemas.profile import ProfileWrite


def get_profile(db: Session) -> CandidateProfile | None:
    return db.scalars(select(CandidateProfile).order_by(CandidateProfile.id)).first()


def upsert_profile(db: Session, payload: ProfileWrite) -> CandidateProfile:
    profile = get_profile(db)
    data = payload.model_dump()
    if profile is None:
        profile = CandidateProfile(**data)
        db.add(profile)
    else:
        for field, value in data.items():
            setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return profile
