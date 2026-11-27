"""Token helpers shared by keyword search and role matching.

Keyword search compares tokens. It does not understand meaning.
"large language models" and "LLM" stay different on purpose.
"""

import re

TOKEN_PATTERN = re.compile(r"[a-z0-9+#.]+")

# Words that appear in almost every job question and would dominate the overlap.
STOPWORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "for",
    "with",
    "involving",
    "jobs",
    "job",
    "roles",
    "role",
    "where",
    "i",
    "can",
    "work",
    "using",
    "who",
    "that",
    "are",
    "not",
    "to",
    "of",
    "in",
    "on",
    "my",
    "me",
    "this",
    "which",
    "should",
    "be",
    "from",
    "at",
    "by",
    "about",
    "into",
    "your",
    "their",
    "someone",
    "wants",
    "build",
    "necessarily",
    "find",
    "show",
    "please",
    "looking",
    "want",
    "any",
    "some",
    "position",
    "positions",
    "opening",
    "openings",
    "opportunity",
    "opportunities",
    "experience",
}

# Light folding so "LLMs" can match the token "llm". This is still keyword
# matching. It does not know that "large language models" means LLM.
ALIASES = {
    "llms": "llm",
    "apis": "api",
    "databases": "database",
    "dashboards": "dashboard",
    "engineers": "engineer",
    "internships": "internship",
    "systems": "system",
    "models": "model",
    "applications": "application",
}


def canonicalize(token: str) -> str:
    if token in ALIASES:
        return ALIASES[token]
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def tokenize(text: str, *, drop_stopwords: bool = True) -> list[str]:
    tokens: list[str] = []
    for raw in TOKEN_PATTERN.findall(text.lower()):
        # Keep the "#" in "c#" and the dot in ".net"; drop sentence dots and hashtags.
        token = raw.rstrip(".").lstrip("#")
        if token.startswith(".") and token != ".net":
            token = token.lstrip(".")
        if not token or (drop_stopwords and token in STOPWORDS):
            continue
        tokens.append(canonicalize(token))
    return tokens


def normalize_skill(skill: str) -> str:
    """Lowercase a skill and collapse whitespace. Punctuation is kept."""
    return " ".join(skill.lower().split())
