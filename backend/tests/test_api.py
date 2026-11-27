def _profile() -> dict:
    return {
        "name": "Asha Rao",
        "skills": ["Python", "SQL", "FastAPI", "Git"],
        "education": "B.Tech CSE",
        "experience": "One internship.",
        "projects": ["A small API"],
        "preferred_roles": ["AI Engineer", "Python Developer"],
        "preferred_location": "Hyderabad",
        "job_type_preference": "full-time",
    }


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_seed_loads_and_marks_jobs_synthetic(client):
    response = client.get("/jobs", params={"limit": 100})
    body = response.json()
    assert response.status_code == 200
    assert body["total"] >= 30
    assert all(job["is_synthetic"] for job in body["jobs"])
    assert all(job["description"].startswith("Synthetic posting.") for job in body["jobs"])


def test_job_validation_and_crud(client):
    rejected = client.post("/jobs", json={"title": ""})
    assert rejected.status_code == 422

    created = client.post(
        "/jobs",
        json={
            "title": "Support Engineer",
            "company": "Example Studio",
            "description": "Answer questions about the synthetic dataset.",
            "required_skills": ["SQL"],
            "location": "Hyderabad",
            "job_type": "contract",
            "experience_years": 1,
            "experience_level": "entry",
            "category": "Software Engineer",
            "is_synthetic": True,
        },
    )
    assert created.status_code == 201
    job_id = created.json()["id"]

    fetched = client.get(f"/jobs/{job_id}")
    assert fetched.status_code == 200
    assert fetched.json()["company"] == "Example Studio"

    updated = client.put(f"/jobs/{job_id}", json={"location": "Remote"})
    assert updated.status_code == 200
    assert updated.json()["location"] == "Remote"

    deleted = client.delete(f"/jobs/{job_id}")
    assert deleted.status_code == 204
    assert client.get(f"/jobs/{job_id}").status_code == 404


def test_profile_roundtrip_and_skill_gap(client):
    missing = client.get("/profile")
    assert missing.status_code == 404

    saved = client.post("/profile", json=_profile())
    assert saved.status_code == 200
    assert saved.json()["name"] == "Asha Rao"

    gap = client.post("/skill-gap", json={"job_id": 13})
    body = gap.json()
    assert gap.status_code == 200
    assert "Python" in body["matched_skills"]
    assert "FastAPI" in body["matched_skills"]
    assert "PostgreSQL" in body["missing_skills"]
    assert 0 < body["skill_match_score"] < 1


def test_keyword_search_finds_fastapi_jobs(client):
    response = client.post("/search/keyword", json={"query": "FastAPI", "limit": 10})
    assert response.status_code == 200
    ids = [hit["job"]["id"] for hit in response.json()["results"]]
    assert {13, 20, 30} <= set(ids)


def test_hybrid_requires_a_profile(client):
    response = client.post("/search/hybrid", json={"query": "Python APIs", "limit": 5})
    assert response.status_code == 400


def test_chat_reports_a_missing_gemini_key(client, monkeypatch):
    from app.agent import runner

    def missing_key():
        raise runner.GeminiNotConfigured("missing key")

    monkeypatch.setattr(runner, "build_genai_client", missing_key)
    response = client.post("/agent/chat", json={"message": "Which jobs use Python?"})
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"] or "missing key" in response.json()["detail"]


def test_chat_reports_gemini_usage_limit(client, monkeypatch):
    from app.api import agent

    class QuotaError(Exception):
        code = 429

    def over_quota(*args, **kwargs):
        raise QuotaError("Resource exhausted")

    monkeypatch.setattr(agent, "run_agent", over_quota)
    response = client.post("/agent/chat", json={"message": "Which jobs use Python?"})
    assert response.status_code == 429
    assert "usage limit" in response.json()["detail"]
