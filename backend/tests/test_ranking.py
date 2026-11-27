import math

import pytest

from app.evaluation.metrics import macro_average, precision_at_k, recall_at_k
from app.models.candidate import CandidateProfile
from app.retrieval.keyword import keyword_overlap
from app.services.live_jobs import distinct_postings
from app.services.ranking import (
    UNKNOWN_SKILL_SCORE,
    HybridWeights,
    combine_scores,
    semantic_component,
    skill_component,
)
from app.services.search import search_hybrid
from app.utils.text import tokenize
from tests.factories import make_job

WEIGHTS = HybridWeights.from_values(0.60, 0.30, 0.10)


class FixedIndex:
    """Stands in for JobIndex with chosen cosine similarities."""

    def __init__(self, cosines: dict[int, float]):
        self.cosines = cosines

    def search(self, jobs, query, limit):
        pairs = [(job.id, self.cosines[job.id]) for job in {job.id: job for job in jobs}.values()]
        return sorted(pairs, key=lambda item: (-item[1], item[0]))[:limit]


def profile(skills: list[str], roles: list[str]) -> CandidateProfile:
    return CandidateProfile(
        name="Test",
        skills=skills,
        education="",
        experience="",
        projects=[],
        preferred_roles=roles,
        preferred_location="",
        job_type_preference="",
    )


# ---------- component scores ----------


def test_semantic_component_is_clipped_cosine():
    assert semantic_component(0.37) == 0.37
    assert semantic_component(-0.2) == 0.0
    assert semantic_component(1.4) == 1.0
    assert semantic_component(math.nan) == 0.0


def test_hybrid_score_matches_the_formula():
    score = combine_scores(0.6, 0.5, 1.0, WEIGHTS)
    assert score.multiplier == pytest.approx(0.60 + 0.30 * 0.5 + 0.10 * 1.0)
    assert score.overall == pytest.approx(0.6 * 0.85)


def test_hybrid_score_stays_between_zero_and_semantic():
    for semantic in (0.0, 0.3, 1.0):
        for skill in (0.0, 1.0):
            for role in (0.0, 1.0):
                overall = combine_scores(semantic, skill, role, WEIGHTS).overall
                assert 0.0 <= overall <= semantic + 1e-12
    assert combine_scores(0.8, 1.0, 1.0, WEIGHTS).overall == pytest.approx(0.8)


def test_missing_components_renormalize_the_weights():
    no_roles = combine_scores(0.5, 1.0, None, WEIGHTS)
    assert no_roles.weights_used == pytest.approx({"semantic": 0.6 / 0.9, "skill": 0.3 / 0.9})
    assert no_roles.overall == pytest.approx(0.5)
    nothing = combine_scores(0.5, None, None, WEIGHTS)
    assert nothing.overall == pytest.approx(0.5)
    assert nothing.role is None and nothing.skill is None


def test_invalid_component_values_are_clamped():
    score = combine_scores(0.5, 3.0, -1.0, WEIGHTS)
    assert score.skill == 1.0
    assert score.role == 0.0


def test_weights_are_normalized_and_validated():
    weights = HybridWeights.from_values(6, 3, 1)
    assert (weights.semantic, weights.skill, weights.role) == pytest.approx((0.6, 0.3, 0.1))
    for bad in ((0, 0.5, 0.5), (-0.1, 0.6, 0.5), (math.inf, 0.3, 0.1)):
        with pytest.raises(ValueError):
            HybridWeights.from_values(*bad)


def test_skill_aliases_count_as_the_same_skill():
    breakdown = skill_component(["Postgres", "JS", "golang"], ["PostgreSQL", "JavaScript", "Go", "Docker"], [])
    assert breakdown.matched_skills == ["PostgreSQL", "JavaScript", "Go"]
    assert breakdown.missing_skills == ["Docker"]
    assert breakdown.score == 0.75


def test_duplicate_and_overlapping_job_skills_are_counted_once():
    breakdown = skill_component(["Python"], ["Python", "python ", "SQL"], ["SQL", "Docker"])
    assert breakdown.score == 0.5
    assert breakdown.preferred_missing == ["Docker"]


def test_job_without_skills_is_marked_unknown():
    breakdown = skill_component(["Python"], [], [])
    assert breakdown.job_lists_skills is False
    assert breakdown.score == 0.0


# ---------- ranking with search_hybrid ----------


def test_profile_cannot_lift_an_unrelated_job_above_a_relevant_one():
    relevant = make_job(1, "Data Analyst", ["SQL", "Tableau"])
    unrelated = make_job(2, "Python Developer", ["Python", "FastAPI"])
    index = FixedIndex({1: 0.60, 2: 0.30})
    result = search_hybrid(index, [relevant, unrelated], "data analyst", 2, profile(["Python", "FastAPI"], ["Python Developer"]), 0.6, 0.3, 0.1)
    assert [hit.job.id for hit in result.results] == [1, 2]


def test_profile_reorders_jobs_with_similar_relevance():
    fits = make_job(1, "Backend Developer", ["Python", "FastAPI"])
    misses = make_job(2, "Backend Developer", ["Go", "gRPC"])
    index = FixedIndex({1: 0.55, 2: 0.58})
    result = search_hybrid(index, [misses, fits], "backend", 2, profile(["Python", "FastAPI"], ["Backend Engineer"]), 0.6, 0.3, 0.1)
    assert [hit.job.id for hit in result.results] == [1, 2]
    assert "Matched required skills: Python, FastAPI" in result.results[0].reason


def test_equal_scores_break_ties_by_semantic_then_id():
    jobs = [make_job(3, "Backend Developer", ["Python"]), make_job(1, "Backend Developer", ["Python"])]
    result = search_hybrid(FixedIndex({1: 0.5, 3: 0.5}), jobs, "backend", 2, profile(["Python"], []), 0.6, 0.3, 0.1)
    assert [hit.job.id for hit in result.results] == [1, 3]


def test_duplicate_jobs_appear_once():
    job = make_job(7, "Backend Developer", ["Python"])
    result = search_hybrid(FixedIndex({7: 0.5}), [job, job], "backend", 5, profile(["Python"], []), 0.6, 0.3, 0.1)
    assert [hit.job.id for hit in result.results] == [7]


def test_missing_profile_parts_and_job_skills_are_reported():
    no_skills_job = make_job(1, "Backend Developer", [])
    hit = search_hybrid(FixedIndex({1: 0.5}), [no_skills_job], "backend", 1, profile(["Python"], []), 0.6, 0.3, 0.1).results[0]
    assert hit.skill_match_score == UNKNOWN_SKILL_SCORE
    assert hit.role_preference_score is None
    assert "lists no skills" in hit.reason
    empty = search_hybrid(FixedIndex({1: 0.5}), [no_skills_job], "backend", 1, profile([], []), 0.6, 0.3, 0.1).results[0]
    assert empty.overall_score == pytest.approx(0.5)
    assert empty.skill_match_score is None


def test_repeated_posting_under_two_ids_is_ranked_once():
    first = make_job(1, "AI Intern", ["Python"], description="Same text.", company="Acme")
    second = make_job(2, "AI Intern", ["Python"], description="Same text.", company="Acme")
    other_city = make_job(3, "AI Intern", ["Python"], description="Same text.", company="Acme", location="Pune")
    kept = distinct_postings([(first, 4), (second, 1), (other_city, 2)])
    assert [(job.id, rank) for job, rank in kept] == [(2, 1), (3, 2)]


# ---------- keyword tokenizer ----------


def test_tokenizer_keeps_csharp_and_dotnet():
    assert tokenize("C# developer") == ["c#", "developer"]
    assert tokenize("C developer.") == ["c", "developer"]
    assert ".net" in tokenize("Experience with .NET and #hiring")
    assert keyword_overlap("C# developer", "C developer")[0] == 0.5


def test_filler_words_are_dropped():
    assert tokenize("find me jobs for python in hyderabad please") == ["python", "hyderabad"]


# ---------- evaluation metrics ----------


def test_precision_and_recall_at_5():
    assert precision_at_k([1, 2, 3, 4, 5], {1, 3, 9}) == pytest.approx(2 / 5)
    assert recall_at_k([1, 2, 3, 4, 5], {1, 3, 9}) == pytest.approx(2 / 3)


def test_only_the_top_k_counts():
    assert precision_at_k([9, 8, 7, 6, 5, 1], {1}) == 0.0
    assert recall_at_k([9, 8, 7, 6, 5, 1], {1}) == 0.0


def test_no_results_and_fewer_than_five_results():
    assert precision_at_k([], {1}) == 0.0
    assert recall_at_k([], {1}) == 0.0
    assert precision_at_k([1, 2], {1, 2}) == pytest.approx(2 / 5)
    assert recall_at_k([1, 2], {1, 2}) == 1.0


def test_duplicate_results_are_counted_once():
    assert recall_at_k([1, 1, 1], {1, 2}) == 0.5
    assert precision_at_k([1, 1, 1, 1, 1], {1}) == pytest.approx(1 / 5)


def test_no_relevant_documents_gives_undefined_recall():
    assert recall_at_k([1, 2], set()) is None
    assert precision_at_k([1, 2], set()) == 0.0
    assert precision_at_k([1], {1}, k=0) == 0.0


def test_macro_average_over_queries_skips_undefined_values():
    per_query = [recall_at_k([1], {1}), recall_at_k([2], {1, 3}), recall_at_k([1], set())]
    assert macro_average(per_query) == pytest.approx(0.5)
    assert macro_average([]) == 0.0
    assert macro_average([None]) == 0.0
