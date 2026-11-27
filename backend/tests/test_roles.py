import pytest

from app.seed.jobs import SEED_JOBS
from app.services.roles import ROLE_TAXONOMY, match_role, normalize_role, roles_in


@pytest.mark.parametrize(
    ("preferred", "title"),
    [
        ("Software Engineer", "Senior Software Engineer, Distributed Systems"),
        ("Full-Stack Developer", "Full Stack Developer Intern"),
        ("software engineer", "SOFTWARE   ENGINEER!!"),
        ("Blockchain Developer", "Senior Blockchain Developer"),
    ],
)
def test_exact_match_ignores_case_punctuation_seniority_and_qualifiers(preferred, title):
    match = match_role([preferred], title)
    assert match.score == 1.0
    assert match.kind == "exact"


@pytest.mark.parametrize(
    ("preferred", "title"),
    [
        ("Software Developer", "Software Engineer"),
        ("Backend Engineer", "Backend Developer"),
        ("Frontend Developer", "Front-End Engineer"),
        ("ML Engineer", "Machine Learning Engineer, Computer Vision"),
        ("Artificial Intelligence Engineer", "AI Engineer"),
        ("Server-side developer", "Junior Backend Developer"),
    ],
)
def test_aliases_score_as_the_same_role(preferred, title):
    match = match_role([preferred], title)
    assert match.score == 1.0
    assert match.kind == "alias"


@pytest.mark.parametrize(
    ("preferred", "title"),
    [
        ("Software Engineer", "Backend Developer"),
        ("Frontend Engineer", "Senior Full Stack Developer"),
        ("AI Engineer", "Machine Learning Engineer, Recommendations"),
        ("Data Scientist", "Data Analyst"),
        ("Python Developer", "Junior Backend Developer"),
    ],
)
def test_related_roles_get_partial_credit(preferred, title):
    match = match_role([preferred], title)
    assert match.score == 0.5
    assert match.kind == "related"


@pytest.mark.parametrize(
    ("preferred", "title"),
    [
        ("AI", "Retail Sales Associate"),
        ("AI Engineer", "Email Marketing Executive"),
        ("Java Developer", "JavaScript Developer"),
        ("Data Analyst", "Backend Developer"),
        ("Engineer", "Sales Engineer"),
        ("Machine Learning Engineer", "Software Engineer"),
        ("Graphic Designer", "Data Scientist"),
    ],
)
def test_unrelated_roles_are_rejected(preferred, title):
    assert match_role([preferred], title).score == 0.0


def test_unknown_roles_fall_back_to_specific_words_only():
    assert match_role(["Machine Learning"], "Machine Learning Engineer").kind == "partial"
    assert match_role(["Machine Learning"], "Machine Learning Engineer").score == 0.5
    assert match_role(["Quantum Researcher"], "Quantum Hardware Developer").score == 0.25


def test_empty_or_missing_preferences_score_zero():
    assert match_role([], "Backend Developer").score == 0.0
    assert match_role(["", "   "], "Backend Developer").score == 0.0
    assert match_role(["Backend Developer"], "").score == 0.0


def test_best_of_several_preferences_wins():
    match = match_role(["Data Analyst", "Backend Engineer"], "Backend Developer")
    assert match.score == 1.0
    assert match.preferred_role == "Backend Engineer"


def test_normalize_role_turns_punctuation_into_spaces():
    assert normalize_role("  Back-End / API Developer (Remote) ") == "back end api developer remote"


def test_every_seed_title_maps_to_a_role_and_relations_are_valid():
    for job in SEED_JOBS:
        assert roles_in(job["title"]), job["title"]
    for definition in ROLE_TAXONOMY.values():
        assert set(definition.related) <= set(ROLE_TAXONOMY)
