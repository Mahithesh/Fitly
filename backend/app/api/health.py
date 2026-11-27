from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Report that the API process is running."""
    return {"status": "ok", "service": "jobmatch"}


@router.get("/")
def root() -> dict[str, str]:
    return {
        "service": "jobmatch",
        "docs": "/docs",
        "health": "/health",
        "note": "Seed job postings are synthetic.",
    }
