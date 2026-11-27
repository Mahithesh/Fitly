"""Role normalization and matching.

A job title and a candidate's target role are compared through a small
taxonomy instead of raw substrings. Each canonical role lists the phrasings
that mean the same job (aliases) and the roles that are close but not the
same (related).

    same canonical role (exact or alias)  -> 1.0
    related canonical roles               -> 0.5
    both known but unrelated              -> 0.0
    at least one side unknown             -> up to 0.5 for shared specific words

Seniority words and qualifiers after a comma do not change the role, so
"Senior Backend Developer, Payments" is a backend engineer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

EXACT_SCORE = 1.0
RELATED_SCORE = 0.5
PARTIAL_CAP = 0.5


@dataclass(frozen=True)
class RoleDefinition:
    label: str
    aliases: tuple[str, ...]
    related: tuple[str, ...] = ()


ROLE_TAXONOMY: dict[str, RoleDefinition] = {
    "software_engineer": RoleDefinition(
        "Software Engineer",
        ("software engineer", "software developer", "software development engineer", "sde", "programmer",
         "application developer"),
        ("backend_engineer", "frontend_engineer", "full_stack_engineer", "web_developer", "python_developer",
         "java_developer", "mobile_developer", "qa_engineer"),
    ),
    "backend_engineer": RoleDefinition(
        "Backend Engineer",
        ("backend engineer", "backend developer", "back end engineer", "back end developer",
         "server side developer", "server side engineer", "api developer"),
        ("full_stack_engineer", "python_developer", "java_developer", "web_developer"),
    ),
    "frontend_engineer": RoleDefinition(
        "Frontend Engineer",
        ("frontend engineer", "frontend developer", "front end engineer", "front end developer", "ui developer",
         "react developer", "react js developer", "angular developer", "javascript developer"),
        ("full_stack_engineer", "web_developer", "mobile_developer"),
    ),
    "full_stack_engineer": RoleDefinition(
        "Full Stack Engineer",
        ("full stack developer", "full stack engineer", "fullstack developer", "fullstack engineer",
         "mern stack developer", "mean stack developer"),
        ("web_developer",),
    ),
    "web_developer": RoleDefinition("Web Developer", ("web developer", "web engineer")),
    "python_developer": RoleDefinition(
        "Python Developer",
        ("python developer", "python engineer", "python programmer", "django developer"),
        ("data_engineer",),
    ),
    "java_developer": RoleDefinition(
        "Java Developer", ("java developer", "java engineer", "spring boot developer")
    ),
    "mobile_developer": RoleDefinition(
        "Mobile Developer",
        ("mobile developer", "mobile app developer", "android developer", "ios developer", "flutter developer",
         "react native developer"),
    ),
    "qa_engineer": RoleDefinition(
        "QA Engineer",
        ("qa engineer", "test engineer", "sdet", "quality assurance engineer", "software tester",
         "automation tester", "automation test engineer", "qa analyst"),
    ),
    "devops_engineer": RoleDefinition(
        "DevOps Engineer",
        ("devops engineer", "site reliability engineer", "sre", "cloud engineer", "platform engineer",
         "infrastructure engineer"),
        ("mlops_engineer", "security_engineer"),
    ),
    "security_engineer": RoleDefinition(
        "Security Engineer",
        ("security engineer", "cyber security engineer", "cybersecurity engineer", "security analyst",
         "cyber security analyst", "cybersecurity analyst"),
    ),
    "data_engineer": RoleDefinition(
        "Data Engineer",
        ("data engineer", "big data engineer", "etl developer", "data pipeline engineer"),
        ("data_scientist",),
    ),
    "ml_engineer": RoleDefinition(
        "Machine Learning Engineer",
        ("machine learning engineer", "ml engineer", "deep learning engineer", "computer vision engineer",
         "nlp engineer"),
        ("ai_engineer", "mlops_engineer", "data_scientist"),
    ),
    "mlops_engineer": RoleDefinition(
        "MLOps Engineer",
        ("mlops engineer", "ml ops engineer", "machine learning operations engineer", "ml platform engineer"),
    ),
    "ai_engineer": RoleDefinition(
        "AI Engineer",
        ("ai engineer", "artificial intelligence engineer", "ai developer", "ai ml engineer", "genai engineer",
         "gen ai engineer", "generative ai engineer", "llm engineer", "ai agent engineer", "prompt engineer"),
    ),
    "data_scientist": RoleDefinition(
        "Data Scientist",
        ("data scientist", "applied scientist", "machine learning scientist"),
        ("data_analyst",),
    ),
    "data_analyst": RoleDefinition(
        "Data Analyst",
        ("data analyst", "product analyst", "business intelligence analyst", "bi analyst", "reporting analyst",
         "analytics analyst"),
        ("business_analyst",),
    ),
    "business_analyst": RoleDefinition("Business Analyst", ("business analyst",), ("product_manager",)),
    "product_manager": RoleDefinition("Product Manager", ("product manager", "product owner")),
    "ui_ux_designer": RoleDefinition(
        "UI/UX Designer",
        ("ui ux designer", "ux designer", "ui designer", "product designer", "ux researcher"),
        ("graphic_designer",),
    ),
    "graphic_designer": RoleDefinition("Graphic Designer", ("graphic designer", "visual designer")),
}

# Words that say how senior a role is, not what the role is.
SENIORITY_WORDS = frozenset(
    {"junior", "jr", "senior", "sr", "lead", "principal", "staff", "chief", "head", "associate", "intern",
     "internship", "trainee", "fresher", "entry", "level", "mid", "i", "ii", "iii", "iv"}
)

# Words too common in titles to show that two unknown roles are the same.
GENERIC_ROLE_WORDS = frozenset(
    {"engineer", "engineering", "developer", "development", "specialist", "executive", "consultant",
     "professional", "expert", "officer", "member", "team", "and", "of", "for", "the", "a", "an", "in", "with",
     "role", "roles", "job", "jobs"}
)

_NON_WORD = re.compile(r"[^a-z0-9+#]+")
_QUALIFIER = re.compile(r"\s*(?:,|\s-\s|\s–\s|\(|\|).*$")


def normalize_role(text: str) -> str:
    """Lowercase, turn punctuation into spaces, and collapse whitespace."""
    lowered = (text or "").lower().replace("&", " and ")
    return " ".join(_NON_WORD.sub(" ", lowered).split())


def _core_tokens(text: str) -> list[str]:
    """Role words of the main title: qualifiers and seniority words removed."""
    main = _QUALIFIER.sub("", text or "")
    return [token for token in normalize_role(main).split() if token not in SENIORITY_WORDS]


def _alias_index() -> list[tuple[tuple[str, ...], str]]:
    pairs = [
        (tuple(alias.split()), role_id)
        for role_id, definition in ROLE_TAXONOMY.items()
        for alias in definition.aliases
    ]
    return sorted(pairs, key=lambda item: -len(item[0]))


def _related_pairs() -> frozenset[frozenset[str]]:
    pairs = set()
    for role_id, definition in ROLE_TAXONOMY.items():
        for other in definition.related:
            if other not in ROLE_TAXONOMY:
                raise ValueError(f"{role_id} lists unknown related role {other}")
            pairs.add(frozenset({role_id, other}))
    return frozenset(pairs)


_ALIASES = _alias_index()
_RELATED = _related_pairs()


def roles_in(text: str) -> list[str]:
    """Canonical role ids named in text, longest phrasing first, without overlaps."""
    tokens = [token for token in normalize_role(text).split() if token not in SENIORITY_WORDS]
    used = [False] * len(tokens)
    found: list[str] = []
    for alias, role_id in _ALIASES:
        size = len(alias)
        for start in range(len(tokens) - size + 1):
            if any(used[start:start + size]) or tuple(tokens[start:start + size]) != alias:
                continue
            used[start:start + size] = [True] * size
            if role_id not in found:
                found.append(role_id)
    return found


def are_related(first: str, second: str) -> bool:
    return frozenset({first, second}) in _RELATED


def role_label(role_id: str) -> str:
    return ROLE_TAXONOMY[role_id].label


@dataclass(frozen=True)
class RoleMatch:
    score: float
    kind: str  # "exact", "alias", "related", "partial", or "none"
    preferred_role: str | None = None
    title_roles: list[str] = field(default_factory=list)


def _match_one(role: str, title: str, title_ids: list[str]) -> RoleMatch:
    role_core = _core_tokens(role)
    if not role_core:
        return RoleMatch(0.0, "none")
    title_core = _core_tokens(title)
    if role_core == title_core:
        return RoleMatch(EXACT_SCORE, "exact", role, title_ids)

    role_ids = roles_in(role)
    if role_ids and title_ids:
        if set(role_ids) & set(title_ids):
            return RoleMatch(EXACT_SCORE, "alias", role, title_ids)
        if any(are_related(a, b) for a in role_ids for b in title_ids):
            return RoleMatch(RELATED_SCORE, "related", role, title_ids)
        return RoleMatch(0.0, "none", role, title_ids)

    # One side is outside the taxonomy. Shared specific words give partial credit.
    wanted = {token for token in role_core if token not in GENERIC_ROLE_WORDS}
    if not wanted:
        return RoleMatch(0.0, "none", role, title_ids)
    title_words = set(normalize_role(title).split())
    overlap = len(wanted & title_words) / len(wanted)
    if overlap == 0:
        return RoleMatch(0.0, "none", role, title_ids)
    return RoleMatch(PARTIAL_CAP * overlap, "partial", role, title_ids)


def match_role(preferred_roles: list[str], title: str) -> RoleMatch:
    """Best match between any preferred role and the job title."""
    title_ids = roles_in(title)
    best = RoleMatch(0.0, "none", None, title_ids)
    for role in preferred_roles:
        if not (role or "").strip():
            continue
        candidate = _match_one(role, title, title_ids)
        if candidate.score > best.score:
            best = candidate
            if best.score >= EXACT_SCORE:
                break
    return best
