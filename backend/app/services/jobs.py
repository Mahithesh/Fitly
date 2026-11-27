from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.job import Job
from app.schemas.job import JobCreate, JobUpdate


def list_jobs(
    db: Session,
    limit: int,
    offset: int,
    category: str | None,
    origin: str | None = None,
) -> tuple[list[Job], int]:
    query = select(Job).order_by(Job.id)
    count_query = select(Job)
    if category:
        query = query.where(Job.category == category)
        count_query = count_query.where(Job.category == category)
    if origin in {"live", "practice"}:
        condition = Job.is_synthetic.is_(origin == "practice")
        query = query.where(condition)
        count_query = count_query.where(condition)
    jobs = list(db.scalars(query.offset(offset).limit(limit)))
    total = len(list(db.scalars(count_query)))
    return jobs, total


def all_jobs(db: Session) -> list[Job]:
    return list(db.scalars(select(Job).order_by(Job.id)))


def practice_jobs(db: Session) -> list[Job]:
    """The labeled synthetic set. Evaluation and the baseline routes use only these."""
    return list(db.scalars(select(Job).where(Job.is_synthetic.is_(True)).order_by(Job.id)))


def get_job(db: Session, job_id: int) -> Job | None:
    return db.get(Job, job_id)


def create_job(db: Session, payload: JobCreate) -> Job:
    from datetime import date

    data = payload.model_dump()
    if data["posting_date"] is None:
        data["posting_date"] = date.today()
    data["source"] = "synthetic" if data["is_synthetic"] else "manual"
    job = Job(**data)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def update_job(db: Session, job: Job, payload: JobUpdate) -> Job:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(job, field, value)
    db.commit()
    db.refresh(job)
    return job


def delete_job(db: Session, job: Job) -> None:
    db.delete(job)
    db.commit()
