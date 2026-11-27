from typing import Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from app.api.deps import DbSession
from app.resume.extract import MAX_BYTES, ResumeError, extract_text
from app.resume.parse import ResumeParseResponse, parse_resume
from app.schemas.profile import ProfileRead, ProfileWrite
from app.services import profiles as profile_service

router = APIRouter(tags=["profile"])


@router.get("/profile", response_model=ProfileRead)
def read_profile(db: DbSession) -> ProfileRead:
    profile = profile_service.get_profile(db)
    if profile is None:
        raise HTTPException(status_code=404, detail="No candidate profile has been saved yet.")
    return profile


@router.post("/profile", response_model=ProfileRead)
def save_profile(payload: ProfileWrite, db: DbSession) -> ProfileRead:
    """Create the profile, or replace it if one is already saved."""
    return profile_service.upsert_profile(db, payload)


@router.put("/profile", response_model=ProfileRead)
def update_profile(payload: ProfileWrite, db: DbSession) -> ProfileRead:
    return profile_service.upsert_profile(db, payload)


@router.post("/profile/resume", response_model=ResumeParseResponse)
def parse_resume_upload(
    file: UploadFile = File(..., description="PDF, DOCX, or TXT, up to 5 MB"),
    method: Literal["auto", "rules"] = Query(
        default="auto",
        description='"auto" uses Gemini when GEMINI_API_KEY is set. "rules" never sends the text anywhere.',
    ),
) -> ResumeParseResponse:
    """Read a resume and return a draft profile. Nothing is saved.

    The file is read in memory and discarded. The client shows the draft,
    the user corrects it, and POST /profile saves it.
    """
    data = file.file.read(MAX_BYTES + 1)
    try:
        text = extract_text(file.filename or "", data)
    except ResumeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return parse_resume(text, method=method)
