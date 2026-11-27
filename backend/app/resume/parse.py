"""Turn resume text into a draft candidate profile.

Two methods:
- "gemini": structured output from Gemini, then every skill is checked
  against the resume text and dropped if the text does not contain it.
- "rules": section headings, a fixed skill vocabulary, and simple patterns.
  It runs locally and needs no key, and it misses more.

Either way the result is a draft. The user reviews it before saving.
"""

import re
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ProfileJobType
from app.sources.skills import SKILL_VOCABULARY, skills_in

MAX_SKILLS = 40
MAX_PROJECTS = 8
SECTION_LIMIT = 1500

SECTION_HEADINGS = {
    "summary": {"summary", "profile", "objective", "career objective", "professional summary", "about me", "about"},
    "skills": {
        "skills", "technical skills", "key skills", "core skills", "core competencies", "skills and tools",
        "skills & tools", "tools and technologies", "technologies", "skill set", "skillset",
    },
    "experience": {
        "experience", "work experience", "professional experience", "employment history", "employment",
        "internships", "internship", "internship experience", "work history",
    },
    "education": {"education", "academic background", "academics", "educational qualification", "education details"},
    "projects": {"projects", "academic projects", "personal projects", "key projects", "project experience"},
    "other": {
        "certifications", "certificates", "achievements", "awards", "languages", "hobbies", "interests",
        "declaration", "contact", "publications", "extracurricular activities", "activities",
        "personal details", "references", "strengths",
    },
}
HEADING_LOOKUP = {heading: section for section, headings in SECTION_HEADINGS.items() for heading in headings}

ROLE_WORDS = (
    "Engineer|Developer|Analyst|Designer|Scientist|Manager|Consultant|Accountant|Nurse|Executive|"
    "Specialist|Architect|Administrator|Teacher|Intern|Tester|Programmer|Associate|Officer|Writer|Marketer"
)
JOB_WORD = re.compile(rf"\b(?:{ROLE_WORDS}|Lead|Head|Trainee|Fresher)\b", re.IGNORECASE)
ROLE_PATTERN = re.compile(rf"\b((?:[A-Z][A-Za-z+#./-]*\s){{0,3}}(?:{ROLE_WORDS}))\b")
ROLE_PREFIX = re.compile(r"^(?:(?:Aspiring|Seeking|Experienced|Motivated|Passionate|Certified|An?|The)\s+)+")
BULLET = re.compile(r"^[\-\u2022\u25cf\u25aa\u2023\u2043*•·◦▪➢>]+\s*")
INDIAN_CITIES = (
    "Bengaluru", "Bangalore", "Hyderabad", "Chennai", "Mumbai", "Pune", "Delhi", "New Delhi", "Noida",
    "Gurugram", "Gurgaon", "Kolkata", "Ahmedabad", "Jaipur", "Kochi", "Coimbatore", "Visakhapatnam",
    "Vijayawada", "Indore", "Bhopal", "Lucknow", "Chandigarh", "Nagpur", "Mysuru", "Mysore",
    "Thiruvananthapuram", "Bhubaneswar", "Surat", "Vadodara", "Guntur", "Warangal", "Tirupati",
)


class ResumeFields(BaseModel):
    """The shape Gemini must return. Empty values mean "not in the resume"."""

    name: str = ""
    skills: list[str] = Field(default_factory=list)
    education: str = ""
    experience: str = ""
    projects: list[str] = Field(default_factory=list)
    preferred_roles: list[str] = Field(default_factory=list)
    preferred_location: str = ""
    job_type_preference: ProfileJobType = "any"


class ResumeParseResponse(BaseModel):
    method: Literal["gemini", "rules"]
    profile: ResumeFields
    warnings: list[str]
    characters_read: int


GEMINI_INSTRUCTION = (
    "Extract a candidate profile from the resume text below. Copy facts only from the text. "
    "If a field is not in the text, leave it empty; never guess. "
    "skills: named tools, languages, frameworks, methods, and professional skills, one to three words each, "
    "such as Python, React.js, Excel, Patient care. Leave out descriptions of work or personality, "
    "such as 'scalable web applications' or 'structured thinking'. "
    "education: degrees, institutions, and years, as short lines. "
    "experience: job or internship titles, employers, dates, and one-line summaries, as short lines. "
    "projects: one short line per project. "
    "preferred_roles: job titles only, such as 'Machine Learning Engineer' or 'AI Intern', that the resume "
    "states as a target, headline, or objective; if none, the most recent job title held. "
    "A field of study such as 'Machine Learning' is not a job title. "
    "preferred_location: a city the resume gives for the candidate. "
    "job_type_preference: internship only if the resume asks for an internship, otherwise any."
)


def parse_resume(text: str, method: Literal["auto", "rules"] = "auto", client=None) -> ResumeParseResponse:
    warnings: list[str] = []
    if method == "auto":
        try:
            fields, gemini_warnings = parse_with_gemini(text, client=client)
            return ResumeParseResponse(
                method="gemini",
                profile=fields,
                warnings=gemini_warnings + _missing_warnings(fields),
                characters_read=len(text),
            )
        except GeminiUnavailable as exc:
            warnings.append(f"{exc} The local rule-based parser was used instead.")
    fields = parse_with_rules(text)
    return ResumeParseResponse(
        method="rules",
        profile=fields,
        warnings=warnings + _missing_warnings(fields),
        characters_read=len(text),
    )


class GeminiUnavailable(RuntimeError):
    pass


def parse_with_gemini(text: str, client=None) -> tuple[ResumeFields, list[str]]:
    from app.agent.runner import GeminiNotConfigured, build_genai_client, generate

    try:
        client = client or build_genai_client()
    except GeminiNotConfigured as exc:
        raise GeminiUnavailable("GEMINI_API_KEY is not set.") from exc

    from google.genai import types

    try:
        response = generate(
            client,
            contents=f"{GEMINI_INSTRUCTION}\n\nResume text:\n{text}",
            config=types.GenerateContentConfig(
                temperature=0,
                response_mime_type="application/json",
                response_schema=ResumeFields,
            ),
        )
        parsed = getattr(response, "parsed", None)
        fields = ResumeFields.model_validate(parsed) if parsed is not None else ResumeFields.model_validate_json(response.text)
    except Exception as exc:
        detail = "every model was busy" if getattr(exc, "code", None) in {429, 500, 503} else type(exc).__name__
        raise GeminiUnavailable(f"Gemini could not parse the resume ({detail}).") from exc

    fields.name = fields.name.strip()
    if fields.name.isupper():
        fields.name = fields.name.title()
    kept, dropped = ground_skills(fields.skills, text)
    fields.skills, phrases = split_phrases(kept)
    fields.preferred_roles = job_titles(fields.preferred_roles)
    warnings = []
    if dropped:
        warnings.append(
            "Removed skills the resume text does not contain: " + ", ".join(dropped) + "."
        )
    if phrases:
        warnings.append("Left out phrases that describe work rather than name a skill: " + ", ".join(phrases) + ".")
    fields.projects = [project.strip() for project in fields.projects if project.strip()][:MAX_PROJECTS]
    return fields, warnings


def ground_skills(skills: list[str], text: str) -> tuple[list[str], list[str]]:
    """Keep a skill only when it appears in the resume as whole words, ignoring case."""
    lowered = " ".join(text.lower().split())
    kept: list[str] = []
    dropped: list[str] = []
    seen: set[str] = set()
    for skill in skills:
        name = " ".join(skill.split())
        key = name.lower()
        if not name or key in seen:
            continue
        seen.add(key)
        pattern = r"(?<![a-z0-9+#])" + re.escape(key) + r"(?![a-z0-9+#])"
        (kept if re.search(pattern, lowered) else dropped).append(name)
    return kept[:MAX_SKILLS], dropped


def split_phrases(skills: list[str]) -> tuple[list[str], list[str]]:
    """Separate named skills from descriptive phrases.

    Resumes write skill names capitalised ("Model Training", "React.js") and
    descriptions in lower case ("clean system design"). A lower-case phrase of
    two or more words is kept only when it is a known skill.
    """
    known = {skill.lower() for skill in SKILL_VOCABULARY}
    named: list[str] = []
    phrases: list[str] = []
    for skill in skills:
        words = skill.split()
        descriptive = len(words) > 3 or (len(words) > 1 and skill.islower() and skill.lower() not in known)
        (phrases if descriptive else named).append(skill)
    return named, phrases


def job_titles(roles: list[str]) -> list[str]:
    """Keep roles that name a job; fall back to the original list if none do."""
    titles = [role for role in roles if JOB_WORD.search(role)]
    return titles or roles


def parse_with_rules(text: str) -> ResumeFields:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    sections = split_sections(lines)
    header = lines[:6]

    skills = split_phrases(_unique(_skill_items(sections.get("skills", [])) + skills_in(text)))[0][:MAX_SKILLS]
    roles_source = header + sections.get("summary", [])
    roles = _unique(
        ROLE_PREFIX.sub("", match).strip() for line in roles_source for match in ROLE_PATTERN.findall(line)
    )[:3]
    focus = " ".join(roles_source).lower()

    return ResumeFields(
        name=_name(lines[:5]),
        skills=skills,
        education=_block(sections.get("education", [])),
        experience=_block(sections.get("experience", [])),
        projects=_projects(sections.get("projects", [])),
        preferred_roles=roles,
        preferred_location=_city(lines[:15]),
        job_type_preference="internship" if re.search(r"\binternship\b", focus) else "any",
    )


def split_sections(lines: list[str]) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current = None
    for line in lines:
        heading = _heading(line)
        if heading is not None:
            current = heading
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(line)
    return sections


def _heading(line: str) -> str | None:
    key = re.sub(r"[^a-z& ]", "", line.lower()).strip()
    if len(key) > 40:
        return None
    return HEADING_LOOKUP.get(" ".join(key.split()))


def _skill_items(lines: list[str]) -> list[str]:
    items: list[str] = []
    for line in lines:
        line = BULLET.sub("", line)
        if ":" in line:
            line = line.split(":", 1)[1]
        for part in re.split(r"[,|;•·/]", line):
            item = part.strip(" .-")
            if 1 < len(item) <= 40 and len(item.split()) <= 4:
                items.append(item)
    return items


def _name(lines: list[str]) -> str:
    for line in lines:
        words = line.split()
        if not 2 <= len(words) <= 4 or _heading(line) is not None:
            continue
        if any(char.isdigit() or char in "@|:/" for char in line):
            continue
        if all(re.fullmatch(r"[A-Za-z][A-Za-z.'-]*", word) for word in words):
            return line.title() if line.isupper() else line
    return ""


def _block(lines: list[str]) -> str:
    return "\n".join(BULLET.sub("", line) for line in lines)[:SECTION_LIMIT]


def _projects(lines: list[str]) -> list[str]:
    titles = [line for line in lines if not BULLET.match(line)]
    chosen = titles or [BULLET.sub("", line) for line in lines]
    return [line[:200] for line in chosen][:MAX_PROJECTS]


def _city(lines: list[str]) -> str:
    joined = " ".join(lines)
    for city in INDIAN_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", joined, re.IGNORECASE):
            return city
    return ""


def _unique(items) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = item.lower()
        if item and key not in seen:
            seen.add(key)
            result.append(item)
    return result


def _missing_warnings(fields: ResumeFields) -> list[str]:
    missing = [
        label
        for label, value in (
            ("name", fields.name),
            ("skills", fields.skills),
            ("preferred roles", fields.preferred_roles),
        )
        if not value
    ]
    if not missing:
        return []
    return ["Not found in the resume: " + ", ".join(missing) + ". Fill these in before saving."]
