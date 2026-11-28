"""Live search tests with stubbed sources. No network calls."""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from app.sources import google_jobs, jobsforce
from app.sources.common import LiveSourceError, relative_date
from app.sources.skills import skills_in
from app.retrieval.index import EmbeddingModelUnavailable, JobIndex

REAL_GOOGLE_FETCH = google_jobs.fetch_search

LISTINGS = [
    {
        "id": "sales-executive-pune",
        "title": "Junior Sales Executive",
        "hiring": {"type": "agency", "display": "JobsForce India (recruiting for a confidential client)"},
        "location": {"city": "Pune", "state": "Maharashtra", "country": "India", "remote": False},
        "work_mode": "onsite",
        "job_type": "full-time",
        "category": "Sales",
        "salary": {"label": "₹20,000–30,000 a month"},
        "experience": {"min_years": 0, "fresher_friendly": True},
        "summary": "Call customers and close sales for a retail brand.",
        "posted_date": "2026-11-20",
        "url": "https://jobsforceindia.com/jobs/sales-executive-pune",
        "apply_url": "https://jobsforceindia.com/apply/sales-executive-pune",
    },
    {
        "id": "cv-engineer-bengaluru",
        "title": "Computer Vision Engineer",
        "hiring": {"type": "agency", "display": "JobsForce India (recruiting for a confidential client)"},
        "location": {"city": "Bengaluru", "state": "Karnataka", "country": "India", "remote": False},
        "work_mode": "hybrid",
        "job_type": "full-time",
        "category": "IT",
        "salary": {"label": "₹90,000–1,40,000 a month"},
        "experience": {"min_years": 3, "fresher_friendly": False},
        "summary": "Train object detection and image segmentation models.",
        "posted_date": "2026-11-24",
        "url": "https://jobsforceindia.com/jobs/cv-engineer-bengaluru",
        "apply_url": "https://jobsforceindia.com/apply/cv-engineer-bengaluru",
    },
]

DETAILS = {
    "sales-executive-pune": {
        "description": "Visit stores, call leads, and meet a monthly sales target.",
        "skills": ["Communication", "Negotiation"],
        "skills_preferred": ["CRM"],
    },
    "cv-engineer-bengaluru": {
        "description": "Build computer vision pipelines with PyTorch and OpenCV for camera images.",
        "responsibilities": ["Train detection models", "Evaluate accuracy on labeled images"],
        "skills": ["Python", "PyTorch", "OpenCV", "Computer vision"],
        "skills_preferred": ["Docker", "python"],
    },
}

GOOGLE_RESULTS = [
    {
        "title": "Image Processing Engineer",
        "company_name": "Example Vision Labs",
        "location": "Hyderabad, Telangana, India",
        "via": "LinkedIn",
        "share_link": "https://www.google.com/search?ibp=htl;jobs&htidocid=abc",
        "detected_extensions": {
            "posted_at": "3 days ago",
            "schedule_type": "Full-time",
            "salary": "₹8–12 LPA",
            "work_from_home": True,
        },
        "description": "Work on camera images, object detection, and computer vision research. Docker is a plus.",
        "job_highlights": [
            {"title": "Qualifications", "items": ["2+ years with Python and OpenCV", "Strong SQL"]},
            {"title": "Responsibilities", "items": ["Ship detection models to production"]},
        ],
        "apply_options": [
            {"title": "Indeed", "link": "https://in.indeed.com/viewjob?jk=1"},
            {"title": "LinkedIn", "link": "https://www.linkedin.com/jobs/view/1"},
        ],
        "job_id": "eyJqb2JfdGl0bGUiOiJJbWFnZSBQcm9jZXNzaW5nIEVuZ2luZWVyIn0=" * 6,
    },
    {
        "title": "Field Sales Officer",
        "company_name": "Example Retail",
        "location": "Nagpur, Maharashtra, India",
        "via": "Naukri.com",
        "share_link": "https://www.google.com/search?ibp=htl;jobs&htidocid=def",
        "detected_extensions": {"posted_at": "1 week ago", "schedule_type": "Full-time"},
        "description": "Meet shop owners and grow sales. Communication in Hindi and English.",
        "apply_options": [{"title": "Naukri.com", "link": "https://www.naukri.com/job-listings-1"}],
        "job_id": "field-sales-nagpur",
    },
]


@pytest.fixture
def stub_jobsforce(monkeypatch):
    calls = {"search": 0, "detail": 0}

    def fake_search(query: str, city: str, per_page: int) -> dict:
        calls["search"] += 1
        return {"total": len(LISTINGS), "criteria": {"keyword": query.lower()}, "results": LISTINGS}

    def fake_detail(job_id: str) -> dict | None:
        calls["detail"] += 1
        return DETAILS.get(job_id)

    monkeypatch.setattr(jobsforce, "fetch_search", fake_search)
    monkeypatch.setattr(jobsforce, "fetch_detail", fake_detail)
    return calls


@pytest.fixture
def stub_google(monkeypatch):
    calls = {"queries": []}

    def fake_search(query: str, city: str) -> dict:
        calls["queries"].append((query, city))
        return {"jobs_results": GOOGLE_RESULTS}

    monkeypatch.setattr(google_jobs, "is_configured", lambda: True)
    monkeypatch.setattr(google_jobs, "fetch_search", fake_search)
    return calls


def test_jobsforce_normalize_maps_provider_fields():
    job = jobsforce.normalize(LISTINGS[1], DETAILS["cv-engineer-bengaluru"], rank=2)
    assert job["title"] == "Computer Vision Engineer"
    assert job["company"] == "JobsForce India (recruiting for a confidential client)"
    assert job["location"] == "Bengaluru, Karnataka · hybrid"
    assert job["required_skills"] == ["Python", "PyTorch", "OpenCV", "Computer vision"]
    assert job["preferred_skills"] == ["Docker"]
    assert job["skills_inferred"] is False
    assert job["publisher"] == "JobsForce India"
    assert job["experience_level"] == "mid"
    assert job["is_synthetic"] is False
    assert job["source"] == jobsforce.PROVIDER
    assert job["provider_rank"] == 2
    assert "Responsibilities: Train detection models" in job["description"]


def test_jobsforce_normalize_survives_a_missing_detail():
    job = jobsforce.normalize(LISTINGS[0], None, rank=1)
    assert job["required_skills"] == []
    assert job["experience_level"] == "entry"
    assert job["description"].startswith("Call customers")


def test_google_normalize_keeps_the_original_site():
    job = google_jobs.normalize(GOOGLE_RESULTS[0], rank=1)
    assert job["publisher"] == "LinkedIn"
    assert job["apply_url"] == "https://www.linkedin.com/jobs/view/1"
    assert job["source"] == google_jobs.PROVIDER
    assert job["company"] == "Example Vision Labs"
    assert job["location"] == "Hyderabad, Telangana, India · remote"
    assert job["job_type"] == "full-time"
    assert job["salary_label"] == "₹8–12 LPA"
    assert job["posting_date"] == date.today() - timedelta(days=3)
    assert job["skills_inferred"] is True
    assert job["required_skills"] == ["Python", "SQL", "OpenCV"]
    assert "Docker" in job["preferred_skills"]
    assert len(job["external_id"]) == 40
    assert "Qualifications: 2+ years with Python and OpenCV" in job["description"]


def test_skill_matching_uses_whole_words():
    assert skills_in("JavaScript and React") == ["JavaScript", "React"]
    assert skills_in("Modern C++ and C#") == ["C++", "C#"]
    assert skills_in("") == []


def test_relative_dates():
    today = date(2026, 11, 26)
    assert relative_date("3 days ago", today) == date(2026, 11, 23)
    assert relative_date("30+ days ago", today) == date(2026, 10, 27)
    assert relative_date("2 weeks ago", today) == date(2026, 11, 12)
    assert relative_date("5 hours ago", today) == today
    assert relative_date(None, today) == today


def test_live_search_merges_and_reranks_both_sources(client, stub_jobsforce, stub_google):
    response = client.post(
        "/search/live",
        json={"query": "machine learning jobs involving computer vision", "location": "Pune", "limit": 4},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["candidates_fetched"] == 4
    assert [status["status"] for status in body["sources"]] == ["ok", "ok"]
    assert [status["candidates"] for status in body["sources"]] == [2, 2]
    assert stub_google["queries"] == [("machine learning jobs involving computer vision", "Pune")]

    top_two = {hit["job"]["title"] for hit in body["results"][:2]}
    assert top_two == {"Computer Vision Engineer", "Image Processing Engineer"}
    publishers = {hit["job"]["publisher"] for hit in body["results"]}
    assert {"JobsForce India", "LinkedIn", "Naukri.com"} <= publishers
    assert all(hit["job"]["is_synthetic"] is False for hit in body["results"])


def test_live_search_uses_keyword_fallback_when_embeddings_are_unavailable(
    client, stub_jobsforce, monkeypatch
):
    def unavailable(*args, **kwargs):
        raise EmbeddingModelUnavailable("native dependency unavailable")

    monkeypatch.setattr(JobIndex, "search", unavailable)
    response = client.post("/search/live", json={"query": "computer vision"})

    assert response.status_code == 200
    body = response.json()
    assert body["ranking"] == "keyword"
    assert body["formula"] is None
    assert "keyword matching instead" in body["note"]
    assert any(hit["job"]["title"] == "Computer Vision Engineer" for hit in body["results"])


def test_google_without_a_key_is_skipped(client, stub_jobsforce):
    response = client.post("/search/live", json={"query": "computer vision"})
    assert response.status_code == 200
    body = response.json()
    google = body["sources"][1]
    assert google["status"] == "not_configured"
    assert body["candidates_fetched"] == 2
    assert all(hit["job"]["source"] == jobsforce.PROVIDER for hit in body["results"])


def test_one_failing_source_does_not_hide_the_other(client, stub_google, monkeypatch):
    def broken(query: str, city: str, per_page: int) -> dict:
        raise LiveSourceError("JobsForce India rate limit reached. Try again in 30 seconds.")

    monkeypatch.setattr(jobsforce, "fetch_search", broken)
    response = client.post("/search/live", json={"query": "computer vision"})
    assert response.status_code == 200
    body = response.json()
    assert body["sources"][0]["status"] == "failed"
    assert "rate limit" in body["sources"][0]["message"]
    assert body["candidates_fetched"] == 2


def test_all_sources_failing_returns_502(client, monkeypatch):
    def broken(query: str, city: str, per_page: int) -> dict:
        raise LiveSourceError("JobsForce India rate limit reached. Try again in 30 seconds.")

    monkeypatch.setattr(jobsforce, "fetch_search", broken)
    response = client.post("/search/live", json={"query": "nurse"})
    assert response.status_code == 502
    assert "rate limit" in response.json()["detail"]


def test_repeated_live_search_does_not_duplicate_rows(client, stub_jobsforce, stub_google):
    client.post("/search/live", json={"query": "computer vision"})
    client.post("/search/live", json={"query": "computer vision"})
    body = client.get("/jobs", params={"limit": 100, "origin": "live"}).json()
    assert body["total"] == 4
    assert all(job["is_synthetic"] is False for job in body["jobs"])


def test_live_hybrid_needs_profile(client, stub_jobsforce):
    response = client.post("/search/live", json={"query": "computer vision", "ranking": "hybrid"})
    assert response.status_code == 400


def test_recommendations_use_live_jobs(client, stub_jobsforce, stub_google):
    client.post(
        "/profile",
        json={
            "name": "Asha Rao",
            "skills": ["Python", "OpenCV", "SQL"],
            "preferred_roles": ["Computer Vision Engineer", "ML Engineer"],
            "preferred_location": "Remote",
        },
    )
    response = client.post("/recommendations", json={"limit": 3})
    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "Computer Vision Engineer"
    assert stub_google["queries"] == [("Computer Vision Engineer", "")]
    assert body["formula"]
    assert all(hit["job"]["is_synthetic"] is False for hit in body["results"])
    top = body["results"][0]
    assert top["overall_score"] is not None
    assert "Python" in top["matched_skills"]


def test_stale_live_jobs_are_purged(client, stub_jobsforce, stub_google):
    from app.database import SessionLocal
    from app.services.live_jobs import _now, purge_stale_live_jobs

    client.post("/search/live", json={"query": "computer vision"})
    db = SessionLocal()
    try:
        removed = purge_stale_live_jobs(db, now=_now() + timedelta(hours=25))
    finally:
        db.close()
    assert removed == 4
    assert client.get("/jobs", params={"origin": "live"}).json()["total"] == 0
    assert client.get("/jobs", params={"origin": "practice"}).json()["total"] == 32


def test_evaluation_and_baselines_ignore_live_jobs(client, stub_jobsforce):
    client.post("/search/live", json={"query": "computer vision"})
    assert client.post("/evaluation/run").json()["job_count"] == 32
    hits = client.post("/search/keyword", json={"query": "computer vision", "limit": 20}).json()["results"]
    assert all(hit["job"]["is_synthetic"] for hit in hits)


def test_agent_search_tool_fetches_live_jobs(client, stub_jobsforce, stub_google):
    from app.agent.tools import ToolExecutor
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        executor = ToolExecutor(db, client.app.state.index)
        result = executor.run("search_jobs", {"query": "computer vision engineer", "limit": 2})
        rejected = executor.run("search_jobs", {"query": ""})
    finally:
        db.close()
    assert result["ok"] is True
    assert {job["title"] for job in result["jobs"]} == {"Computer Vision Engineer", "Image Processing Engineer"}
    assert [source["status"] for source in result["sources"]] == ["ok", "ok"]
    assert rejected["ok"] is False


def _fake_response(status_code: int, payload: dict):
    return SimpleNamespace(status_code=status_code, json=lambda: payload)


def test_serpapi_daily_and_monthly_caps(client, monkeypatch):
    from app.config import get_settings
    from app.services import usage

    monkeypatch.setenv("SERPAPI_API_KEY", "secret-test-key")
    monkeypatch.setenv("SERPAPI_DAILY_LIMIT", "2")
    monkeypatch.setenv("SERPAPI_MONTHLY_LIMIT", "3")
    get_settings.cache_clear()
    monkeypatch.setattr(google_jobs, "fetch_search", REAL_GOOGLE_FETCH)
    sent = []

    def fake_get(*args, **kwargs):
        sent.append(kwargs["params"]["q"])
        return _fake_response(200, {"jobs_results": GOOGLE_RESULTS})

    monkeypatch.setattr(google_jobs.httpx, "get", fake_get)
    monkeypatch.setattr(usage, "_today", lambda: date(2026, 11, 26))

    google_jobs.search_jobs("nurse", "")
    google_jobs.search_jobs("accountant", "")
    google_jobs.search_jobs("nurse", "")
    assert sent == ["nurse", "accountant"]
    assert google_jobs.status_note() == "0 new searches left today, 1 this month."
    with pytest.raises(LiveSourceError, match="daily limit of 2"):
        google_jobs.search_jobs("teacher", "")

    monkeypatch.setattr(usage, "_today", lambda: date(2026, 11, 27))
    google_jobs.search_jobs("teacher", "")
    with pytest.raises(LiveSourceError, match="monthly limit of 3"):
        google_jobs.search_jobs("chef", "")

    monkeypatch.setattr(usage, "_today", lambda: date(2026, 12, 1))
    google_jobs.search_jobs("chef", "")
    assert sent == ["nurse", "accountant", "teacher", "chef"]


def test_serpapi_errors_are_reported_without_the_key(client, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("SERPAPI_API_KEY", "secret-test-key")
    get_settings.cache_clear()
    monkeypatch.setattr(google_jobs, "fetch_search", REAL_GOOGLE_FETCH)
    try:
        monkeypatch.setattr(
            google_jobs.httpx,
            "get",
            lambda *args, **kwargs: _fake_response(200, {"error": "Google hasn't returned any results for this query."}),
        )
        assert google_jobs.search_jobs("underwater basket weaving", "").jobs == []

        google_jobs.clear_cache()
        monkeypatch.setattr(
            google_jobs.httpx,
            "get",
            lambda *args, **kwargs: _fake_response(401, {"error": "Invalid API key."}),
        )
        with pytest.raises(LiveSourceError) as caught:
            google_jobs.search_jobs("nurse", "")
        assert "Invalid API key" in str(caught.value)
        assert "secret-test-key" not in str(caught.value)
    finally:
        get_settings.cache_clear()
