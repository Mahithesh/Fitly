"""Client for Google Jobs through SerpApi.

Google Jobs collects postings from job boards and company sites, including
LinkedIn, Naukri, Indeed, and Foundit. Each result names the site it came
from in "via" and carries that site's apply links. This project never
contacts those sites itself.

SerpApi needs SERPAPI_API_KEY. One call returns up to 10 jobs and uses one
search from the account's monthly quota. SerpApi serves identical searches
from its own cache for an hour without charging, and this module adds a
15-minute cache of its own. SERPAPI_DAILY_LIMIT and SERPAPI_MONTHLY_LIMIT
cap new calls, so a public demo cannot spend the month's quota in one day
or go past the plan.
"""

import hashlib
import threading
import time

import httpx

from app.config import get_settings
from app.services import usage
from app.sources.common import (
    DESCRIPTION_LIMIT,
    SSL_CONTEXT,
    USER_AGENT,
    LiveBatch,
    LiveSourceError,
    experience_level,
    relative_date,
)
from app.sources.skills import skills_in

ENDPOINT = "https://serpapi.com/search.json"
PROVIDER = "google_jobs"
PROVIDER_LABEL = "Google Jobs"
ATTRIBUTION = (
    "Google Jobs via SerpApi: postings gathered by Google from sites such as LinkedIn, "
    "Naukri, and Indeed. Each card names its original site and links to it."
)
CANDIDATES = 10
SEARCH_TTL_SECONDS = 15 * 60
NO_RESULTS_PREFIX = "Google hasn't returned any results"

_cache: dict[str, tuple[float, dict]] = {}
_cache_lock = threading.Lock()


def is_configured() -> bool:
    return bool(get_settings().serpapi_api_key.strip())


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def status_note() -> str | None:
    settings = get_settings()
    used = usage.current(PROVIDER)
    parts = []
    if settings.serpapi_daily_limit > 0:
        parts.append(f"{max(0, settings.serpapi_daily_limit - used.today)} new searches left today")
    if settings.serpapi_monthly_limit > 0:
        parts.append(f"{max(0, settings.serpapi_monthly_limit - used.this_month)} this month")
    return ", ".join(parts) + "." if parts else None


def fetch_search(query: str, city: str) -> dict:
    """One page of Google Jobs results for India. Raises LiveSourceError on failure."""
    key = get_settings().serpapi_api_key.strip()
    if not key:
        raise LiveSourceError("SERPAPI_API_KEY is not set.")
    # A city goes into the query text. SerpApi's location field needs an exact
    # Google location name, and Google Jobs reads "nurse Pune" correctly.
    text = f"{query.strip()} {city.strip()}".strip()
    cache_key = text.lower()
    now = time.monotonic()
    with _cache_lock:
        hit = _cache.get(cache_key)
        if hit is not None and now - hit[0] < SEARCH_TTL_SECONDS:
            return hit[1]

    settings = get_settings()
    try:
        usage.reserve(PROVIDER, settings.serpapi_daily_limit, settings.serpapi_monthly_limit)
    except usage.LimitReached as exc:
        resets = "at midnight" if exc.period == "daily" else "on the 1st of next month"
        raise LiveSourceError(
            f"The {exc.period} limit of {exc.limit} new Google Jobs searches was reached. It resets {resets}. "
            "Searches already run in the last 15 minutes still work."
        ) from exc

    params = {
        "engine": "google_jobs",
        "q": text,
        "location": "India",
        "gl": "in",
        "hl": "en",
        "api_key": key,
    }
    try:
        response = httpx.get(
            ENDPOINT,
            params=params,
            timeout=40,
            verify=SSL_CONTEXT,
            headers={"Accept": "application/json", "User-Agent": USER_AGENT},
        )
    except httpx.HTTPError as exc:
        raise LiveSourceError(f"SerpApi did not respond: {type(exc).__name__}") from exc
    try:
        payload = response.json()
    except ValueError as exc:
        raise LiveSourceError(f"SerpApi returned HTTP {response.status_code} without JSON.") from exc
    if not isinstance(payload, dict):
        raise LiveSourceError("SerpApi returned an unexpected response shape.")

    error = str(payload.get("error") or "")
    if error.startswith(NO_RESULTS_PREFIX):
        payload = {"jobs_results": []}
    elif error or response.status_code >= 400:
        raise LiveSourceError(f"SerpApi error (HTTP {response.status_code}): {error or 'no detail'}")

    with _cache_lock:
        _cache[cache_key] = (time.monotonic(), payload)
    return payload


def search_jobs(query: str, city: str, candidates: int = CANDIDATES) -> LiveBatch:
    payload = fetch_search(query, city)
    listings = [item for item in payload.get("jobs_results") or [] if isinstance(item, dict) and item.get("title")]
    jobs: list[dict] = []
    seen: set[str] = set()
    for item in listings[:candidates]:
        record = normalize(item, rank=len(jobs) + 1)
        if record["external_id"] in seen:
            continue
        seen.add(record["external_id"])
        jobs.append(record)
    return LiveBatch(total=None, jobs=jobs)


def normalize(item: dict, rank: int) -> dict:
    """Map one Google Jobs result onto the Job table's columns."""
    title = str(item.get("title") or "Untitled role")
    extensions = item.get("detected_extensions") if isinstance(item.get("detected_extensions"), dict) else {}
    via = _publisher(item.get("via"))
    qualifications, other_highlights = _highlights(item.get("job_highlights"))
    description = _description(item.get("description"), other_highlights, qualifications)

    # Skills named under Qualifications count as required. Skills that only
    # appear elsewhere in the text count as preferred.
    required = skills_in(" ".join(qualifications)) if qualifications else skills_in(description)
    preferred = [skill for skill in skills_in(description) if skill not in required]

    location = str(item.get("location") or "India").strip()
    if extensions.get("work_from_home"):
        location = f"{location} · remote"
    schedule = str(extensions.get("schedule_type") or "unspecified").strip().lower()

    return {
        "title": title[:200],
        "company": str(item.get("company_name") or "Company not listed")[:200],
        "description": description,
        "required_skills": required,
        "preferred_skills": preferred,
        "skills_inferred": True,
        "location": location[:200],
        "job_type": schedule[:40],
        "experience_years": 0,
        "experience_level": experience_level(title, None),
        "category": "Other",
        "posting_date": relative_date(extensions.get("posted_at")),
        "is_synthetic": False,
        "source": PROVIDER,
        "publisher": via,
        "external_id": _stable_id(item),
        "source_url": item.get("share_link"),
        "apply_url": _apply_link(item.get("apply_options"), via),
        "salary_label": extensions.get("salary") or None,
        "provider_rank": rank,
    }


def _publisher(value) -> str:
    text = str(value or "").strip()
    if text.lower().startswith("via "):
        text = text[4:].strip()
    return (text or PROVIDER_LABEL)[:120]


def _highlights(value) -> tuple[list[str], list[str]]:
    qualifications: list[str] = []
    other: list[str] = []
    if not isinstance(value, list):
        return qualifications, other
    for block in value:
        if not isinstance(block, dict):
            continue
        heading = str(block.get("title") or "").strip()
        items = [str(entry).strip() for entry in block.get("items") or [] if str(entry).strip()]
        if not items:
            continue
        if heading.lower() == "qualifications":
            qualifications.extend(items)
        else:
            other.append(f"{heading or 'Details'}: " + "; ".join(items))
    return qualifications, other


def _description(text, other_highlights: list[str], qualifications: list[str]) -> str:
    parts = [str(text or "").strip(), *other_highlights]
    if qualifications:
        parts.append("Qualifications: " + "; ".join(qualifications))
    joined = "\n\n".join(part for part in parts if part)
    return (joined or "No description provided.")[:DESCRIPTION_LIMIT]


def _apply_link(options, via: str) -> str | None:
    if not isinstance(options, list):
        return None
    links = [option for option in options if isinstance(option, dict) and option.get("link")]
    for option in links:
        if str(option.get("title") or "").strip().lower() == via.lower():
            return option["link"]
    return links[0]["link"] if links else None


def _stable_id(item: dict) -> str:
    """job_id can be hundreds of characters, so store a short hash of it."""
    raw = str(item.get("job_id") or "") or "|".join(
        str(item.get(name) or "") for name in ("title", "company_name", "location")
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]
