def test_semantic_search_ranks_computer_vision(client):
    response = client.post(
        "/search/semantic",
        json={"query": "machine learning jobs involving computer vision and object detection", "limit": 5},
    )
    assert response.status_code == 200
    ids = [hit["job"]["id"] for hit in response.json()["results"]]
    assert set(ids) & {5, 24}


def test_hybrid_returns_component_scores(client):
    client.post(
        "/profile",
        json={
            "name": "Asha Rao",
            "skills": ["Python", "SQL", "FastAPI", "Git"],
            "education": "B.Tech CSE",
            "experience": "One internship.",
            "projects": ["A small API"],
            "preferred_roles": ["AI Engineer"],
            "preferred_location": "Hyderabad",
            "job_type_preference": "full-time",
        },
    )
    response = client.post("/search/hybrid", json={"query": "entry-level AI roles involving RAG", "limit": 3})
    assert response.status_code == 200
    body = response.json()
    assert body["weights"] == {"semantic": 0.6, "skill": 0.3, "role": 0.1}
    first = body["results"][0]
    assert first["overall_score"] is not None
    assert first["semantic_score"] is not None
    assert first["skill_match_score"] is not None
    assert first["role_preference_score"] is not None
    assert "not a probability" in first["reason"]


def test_evaluation_ignores_jobs_added_after_seeding(client):
    created = client.post(
        "/jobs",
        json={
            "title": "Data Analyst",
            "company": "Added Later",
            "description": "SQL dashboards in Tableau.",
            "required_skills": ["SQL", "Tableau"],
            "location": "Hyderabad",
            "job_type": "full-time",
            "experience_years": 1,
            "experience_level": "entry",
            "category": "Data Analyst",
        },
    )
    assert created.status_code == 201
    body = client.post("/evaluation/run").json()
    assert body["job_count"] == 32
    assert any("left out of evaluation" in warning for warning in body["label_warnings"])
    for system in ("keyword", "semantic", "hybrid", "hybrid_fixed_profile"):
        retrieved = {job_id for row in body[system]["queries"] for job_id in row["retrieved_ids"]}
        assert created.json()["id"] not in retrieved
        assert body[system]["queries_averaged"] == body["queries_with_relevant_jobs"]
    unrelated = next(row for row in body["semantic"]["queries"] if row["kind"] == "unrelated")
    assert unrelated["recall_at_5"] is None


def test_evaluation_computes_metrics(client):
    response = client.post("/evaluation/run")
    assert response.status_code == 200
    body = response.json()
    assert body["query_count"] >= 10
    assert body["job_count"] >= 30
    for system in ("keyword", "semantic", "hybrid"):
        assert 0 <= body[system]["precision_at_5"] <= 1
        assert 0 <= body[system]["recall_at_5"] <= 1
        assert len(body[system]["queries"]) == body["query_count"]
    assert body["llm_checks"]["live_model_ran"] is False
    assert body["llm_checks"]["skipped_reason"]
    checks = body["llm_checks"]["checker_self_test"]
    assert checks["tool_success"]["get_job_details"] is True
    assert checks["invalid_arguments_rejected"] is True
    assert checks["missing_job_reported"] is True
    assert checks["structured_output_accepts_valid_payload"] is True
    assert checks["structured_output_rejects_invalid_payload"] is True
