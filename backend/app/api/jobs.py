from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import DbSession, SearchIndex
from app.schemas.job import JobCreate, JobList, JobRead, JobUpdate
from app.services import jobs as job_service

router = APIRouter(tags=["jobs"])


@router.get("/jobs", response_model=JobList)
def list_jobs(
    db: DbSession,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    category: str | None = None,
    origin: Literal["live", "practice"] | None = None,
) -> JobList:
    rows, total = job_service.list_jobs(db, limit, offset, category, origin)
    return JobList(total=total, jobs=rows)


@router.get("/jobs/{job_id}", response_model=JobRead)
def get_job(job_id: int, db: DbSession) -> JobRead:
    job = job_service.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"No job with id {job_id}")
    return job


@router.post("/jobs", response_model=JobRead, status_code=201)
def create_job(payload: JobCreate, db: DbSession, index: SearchIndex) -> JobRead:
    job = job_service.create_job(db, payload)
    index.mark_stale()
    return job


@router.put("/jobs/{job_id}", response_model=JobRead)
def update_job(job_id: int, payload: JobUpdate, db: DbSession, index: SearchIndex) -> JobRead:
    job = job_service.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"No job with id {job_id}")
    updated = job_service.update_job(db, job, payload)
    index.mark_stale()
    return updated


@router.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, db: DbSession, index: SearchIndex) -> None:
    job = job_service.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"No job with id {job_id}")
    job_service.delete_job(db, job)
    index.mark_stale()
