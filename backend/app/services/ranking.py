"""The ranking pieces, kept separate so each one can be changed alone.

    overall = semantic_score * profile_multiplier
    profile_multiplier = w_semantic + w_skill * skill_match_score + w_role * role_preference_score

The weights are normalized to sum to 1, so the multiplier runs from
w_semantic (no profile fit) to 1.0 (full fit). The query decides relevance;
the profile can lower a relevant job by at most (1 - w_semantic) but cannot
lift an unrelated job above a relevant one by much.

semantic_score is cosine similarity clipped to [0, 1].
skill_match_score is the fraction of required skills the candidate has.
role_preference_score comes from the role taxonomy in roles.py.

A component the profile cannot provide (no skills, or no target roles) is
left out and the remaining weights are renormalized. A job that lists no
skills gets UNKNOWN_SKILL_SCORE, because there is no evidence either way.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.services.roles import RoleMatch, match_role
from app.utils.text import normalize_skill

UNKNOWN_SKILL_SCORE = 0.5

# Different spellings of the same skill. Keys and values are normalize_skill output.
SKILL_ALIASES = {
    "postgres": "postgresql",
    "js": "javascript",
    "ts": "typescript",
    "node": "node.js",
    "nodejs": "node.js",
    "node js": "node.js",
    "reactjs": "react",
    "react.js": "react",
    "react js": "react",
    "vue": "vue.js",
    "vuejs": "vue.js",
    "nextjs": "next.js",
    "golang": "go",
    "k8s": "kubernetes",
    "rest api": "rest",
    "rest apis": "rest",
    "restful api": "rest",
    "restful apis": "rest",
    "llms": "llm",
    "large language models": "llm",
    "ml": "machine learning",
    "dl": "deep learning",
    "natural language processing": "nlp",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "amazon web services": "aws",
    "gcp": "google cloud",
    "google cloud platform": "google cloud",
    "ms excel": "excel",
    "microsoft excel": "excel",
    "powerbi": "power bi",
    "ci cd": "ci/cd",
    "cicd": "ci/cd",
    "mongo": "mongodb",
}


def skill_key(skill: str) -> str:
    key = normalize_skill(skill)
    return SKILL_ALIASES.get(key, key)


def _unit(value: float) -> float:
    if value is None or not math.isfinite(value):
        return 0.0
    return max(0.0, min(1.0, float(value)))


def semantic_component(cosine: float) -> float:
    """Cosine similarity clipped to [0, 1].

    For normalized MiniLM vectors, unrelated job text sits near 0.1 to 0.3 and
    a close match near 0.5 to 0.7. The old (cosine + 1) / 2 rescale moved
    unrelated jobs to about 0.6, which hid that gap.
    """
    return _unit(cosine)


@dataclass(frozen=True)
class SkillBreakdown:
    score: float
    matched_skills: list[str]
    missing_skills: list[str]
    preferred_matched: list[str]
    preferred_missing: list[str]
    extra_candidate_skills: list[str]
    job_lists_skills: bool = True


def _unique(skills: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for skill in skills:
        key = skill_key(skill)
        if not key or key in seen:
            continue
        seen.add(key)
        ordered.append(skill)
    return ordered


def skill_component(
    candidate_skills: list[str],
    required_skills: list[str],
    preferred_skills: list[str],
) -> SkillBreakdown:
    candidate_keys = {skill_key(skill) for skill in candidate_skills}
    candidate_keys.discard("")
    required = _unique(required_skills)
    required_keys = {skill_key(skill) for skill in required}
    preferred = [skill for skill in _unique(preferred_skills) if skill_key(skill) not in required_keys]

    matched = [skill for skill in required if skill_key(skill) in candidate_keys]
    missing = [skill for skill in required if skill_key(skill) not in candidate_keys]
    preferred_matched = [skill for skill in preferred if skill_key(skill) in candidate_keys]
    preferred_missing = [skill for skill in preferred if skill_key(skill) not in candidate_keys]

    job_keys = required_keys | {skill_key(skill) for skill in preferred}
    extra = [skill for skill in _unique(candidate_skills) if skill_key(skill) not in job_keys]
    score = len(matched) / len(required) if required else 0.0
    return SkillBreakdown(
        score=score,
        matched_skills=matched,
        missing_skills=missing,
        preferred_matched=preferred_matched,
        preferred_missing=preferred_missing,
        extra_candidate_skills=extra,
        job_lists_skills=bool(required),
    )


def role_component(preferred_roles: list[str], title: str) -> float:
    return match_role(preferred_roles, title).score


@dataclass(frozen=True)
class HybridWeights:
    semantic: float
    skill: float
    role: float

    @classmethod
    def from_values(cls, semantic: float, skill: float, role: float) -> "HybridWeights":
        values = (semantic, skill, role)
        if any(value is None or not math.isfinite(value) or value < 0 for value in values):
            raise ValueError("Hybrid weights must be finite and non-negative.")
        if semantic <= 0:
            raise ValueError("The semantic weight must be above 0, or the query would be ignored.")
        total = sum(values)
        return cls(semantic / total, skill / total, role / total)


@dataclass(frozen=True)
class HybridScore:
    overall: float
    semantic: float
    skill: float | None
    role: float | None
    multiplier: float
    weights_used: dict[str, float]


def combine_scores(
    semantic_score: float,
    skill_score: float | None,
    role_score: float | None,
    weights: HybridWeights,
) -> HybridScore:
    """semantic * (w_semantic + w_skill * skill + w_role * role) over the components that exist."""
    semantic = _unit(semantic_score)
    parts = {"semantic": weights.semantic}
    if skill_score is not None:
        parts["skill"] = weights.skill
    if role_score is not None:
        parts["role"] = weights.role
    total = sum(parts.values())
    used = {name: weight / total for name, weight in parts.items()}

    skill = None if skill_score is None else _unit(skill_score)
    role = None if role_score is None else _unit(role_score)
    multiplier = used["semantic"]
    if skill is not None:
        multiplier += used["skill"] * skill
    if role is not None:
        multiplier += used["role"] * role
    return HybridScore(
        overall=semantic * multiplier,
        semantic=semantic,
        skill=skill,
        role=role,
        multiplier=multiplier,
        weights_used=used,
    )


def explain_hybrid(score: HybridScore, cosine: float, skills: SkillBreakdown, role: RoleMatch | None) -> str:
    terms = [f"{score.weights_used['semantic']:.2f}"]
    if score.skill is not None:
        terms.append(f"{score.weights_used['skill']:.2f} * skill {score.skill:.2f}")
    if score.role is not None:
        terms.append(f"{score.weights_used['role']:.2f} * role {score.role:.2f}")
    parts = [
        f"Experimental score {score.overall:.2f} = semantic {score.semantic:.2f} "
        f"(cosine {cosine:.2f}) * ({' + '.join(terms)} = {score.multiplier:.2f}).",
    ]
    if score.skill is not None:
        if skills.job_lists_skills:
            matched = ", ".join(skills.matched_skills) or "none"
            missing = ", ".join(skills.missing_skills) or "none"
            parts.append(f"Matched required skills: {matched}. Missing: {missing}.")
        else:
            parts.append(f"The job lists no skills, so skill match uses the neutral {UNKNOWN_SKILL_SCORE:.1f}.")
    if role is not None and score.role is not None:
        if role.kind == "none":
            parts.append("The title does not match a target role.")
        else:
            parts.append(f"Role match: {role.kind} ({role.preferred_role}).")
    parts.append("This is not a probability.")
    return " ".join(parts)
