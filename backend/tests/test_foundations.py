import pytest

from app.evaluation.labels import LABELED_QUERIES
from app.seed.jobs import SEED_JOBS
from app.services.ranking import HybridWeights, combine_scores, role_component, semantic_component, skill_component
from app.utils.text import tokenize


def test_seed_covers_the_eight_categories_and_is_labeled_synthetic():
    categories = {job["category"] for job in SEED_JOBS}
    assert len(SEED_JOBS) >= 30
    assert categories == {
        "AI Engineer",
        "Machine Learning Engineer",
        "Software Engineer",
        "Backend Developer",
        "Python Developer",
        "Data Scientist",
        "Data Analyst",
        "Full Stack Developer",
    }
    ids = {job["id"] for job in SEED_JOBS}
    assert ids == set(range(1, len(SEED_JOBS) + 1))


def test_job_that_says_large_language_models_does_not_contain_the_acronym():
    job = next(item for item in SEED_JOBS if item["id"] == 2)
    blob = " ".join(
        [job["title"], job["description"], job["company"], *job["required_skills"], *job["preferred_skills"]]
    ).lower()
    assert "llm" not in blob


def test_labels_point_at_real_jobs():
    ids = {job["id"] for job in SEED_JOBS}
    assert len(LABELED_QUERIES) >= 10
    for item in LABELED_QUERIES:
        assert bool(item.relevant_ids) == (item.kind != "unrelated")
        assert item.relevant_ids <= ids
    assert len({item.query_id for item in LABELED_QUERIES}) == len(LABELED_QUERIES)


def test_llm_alias_does_not_match_the_long_phrase():
    query = tokenize("Jobs involving Python and LLMs")
    acronym_doc = tokenize("Python service for an LLM application")
    long_form = tokenize("Python services that call large language models")
    assert set(query) <= set(acronym_doc)
    assert "llm" in query
    assert "llm" not in long_form


def test_semantic_clip_and_hybrid_formula():
    assert semantic_component(1) == 1
    assert semantic_component(-1) == 0
    assert semantic_component(0.42) == 0.42
    score = combine_scores(0.5, 1, 0, HybridWeights.from_values(0.60, 0.30, 0.10))
    assert score.overall == pytest.approx(0.5 * (0.60 + 0.30))


def test_skill_match_is_required_skill_coverage():
    breakdown = skill_component(
        ["Python", "SQL"],
        ["Python", "FastAPI", "SQL"],
        ["Docker"],
    )
    assert breakdown.matched_skills == ["Python", "SQL"]
    assert breakdown.missing_skills == ["FastAPI"]
    assert breakdown.score == 2 / 3
    assert role_component(["AI Engineer"], "Junior AI Engineer") == 1
    assert role_component(["Data Analyst"], "Backend Developer") == 0
