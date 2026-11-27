from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def offline_sources(monkeypatch):
    """No test may reach a real job source or Gemini, even when keys sit in backend/.env."""
    monkeypatch.setenv("SERPAPI_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    from app.sources import google_jobs, jobsforce

    def blocked(*args, **kwargs):
        raise AssertionError("A test tried to call a real job source.")

    monkeypatch.setattr(jobsforce, "fetch_search", blocked)
    monkeypatch.setattr(jobsforce, "fetch_detail", blocked)
    monkeypatch.setattr(google_jobs, "fetch_search", blocked)
    jobsforce.clear_cache()
    google_jobs.clear_cache()


@pytest.fixture
def client(tmp_path, monkeypatch) -> Generator[TestClient, None, None]:
    database_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database_path}")
    from app.config import get_settings

    get_settings.cache_clear()
    from app.main import create_app

    application = create_app()
    with TestClient(application) as test_client:
        yield test_client
    get_settings.cache_clear()
