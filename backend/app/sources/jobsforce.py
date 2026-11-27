"""Client for the JobsForce India public jobs API.

The API needs no key and allows 120 requests a minute. Its terms ask callers
to link each job to its JobsForce page, to describe agency roles as recruiting
for a confidential client, and not to keep the data for long.

JobsForce does its own keyword retrieval. This project treats that as the
first stage and re-ranks the candidates with embeddings afterwards.
"""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import httpx

from app.sources.common import (
    DESCRIPTION_LIMIT,
    SSL_CONTEXT,
    USER_AGENT,
    LiveBatch,
    LiveSourceError,
    experience_level,
    iso_date,
    string_list,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://jobsforceindia.com/api/public/v1"
PROVIDER = "jobsforce_india"
PROVIDER_LABEL = "JobsForce India"
ATTRIBUTION = (
    "JobsForce India (jobsforceindia.com): most roles are recruited for "
    "confidential client employers. Open the posting to apply."
)
CANDIDATES = 20
MAX_PER_PAGE = 20
SEARCH_TTL_SECONDS = 15 * 60
DETAIL_TTL_SECONDS = 60 * 60
DETAIL_WORKERS = 6

__all__ = ["LiveSourceError", "search_jobs", "normalize"]

_cache: dict[str, tuple[float, object]] = {}
_cache_lock = threading.Lock()


def is_configured() -> bool:
    return True


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _cached(key: str, ttl: float, loader):
    now = time.monotonic()
    with _cache_lock:
        hit = _cache.get(key)
        if hit is not None and now - hit[0] < ttl:
            return hit[1]
    value = loader()
    if value is not None:
        with _cache_lock:
            _cache[key] = (time.monotonic(), value)
    return value


def _get(path: str, params: dict | None = None) -> dict:
    try:
        response = httpx.get(
            f"{BASE_URL}{path}",
            params=params,
            timeout=20,
            verify=SSL_CONTEXT,
            headers={"Accept": "application/json", "User-Agent": USER_AGENT},
        )
    except httpx.HTTPError as exc:
        raise LiveSourceError(f"{PROVIDER_LABEL} did not respond: {exc}") from exc
    if response.status_code == 429:
        retry = response.headers.get("Retry-After", "a few")
        raise LiveSourceError(f"{PROVIDER_LABEL} rate limit reached. Try again in {retry} seconds.")
    if response.status_code >= 400:
        raise LiveSourceError(f"{PROVIDER_LABEL} returned HTTP {response.status_code}.")
    try:
        payload = response.json()
    except ValueError as exc:
        raise LiveSourceError(f"{PROVIDER_LABEL} returned a response that is not JSON.") from exc
    if not isinstance(payload, dict):
        raise LiveSourceError(f"{PROVIDER_LABEL} returned an unexpected response shape.")
    return payload


def fetch_search(query: str, city: str, per_page: int) -> dict:
    size = max(1, min(per_page, MAX_PER_PAGE))
    params: dict[str, str | int] = {"q": query, "per_page": size}
    if city:
        params["city"] = city
    key = f"search|{query.strip().lower()}|{city.strip().lower()}|{size}"
    return _cached(key, SEARCH_TTL_SECONDS, lambda: _get("/jobs", params))


def fetch_detail(job_id: str) -> dict | None:
    """Full posting with skills. Returns None when the job closed or the call failed."""

    def load() -> dict | None:
        try:
            return _get(f"/jobs/{quote(job_id, safe='')}")
        except LiveSourceError as exc:
            logger.warning("Detail for %s unavailable: %s", job_id, exc)
            return None

    return _cached(f"detail|{job_id}", DETAIL_TTL_SECONDS, load)


def search_jobs(query: str, city: str, candidates: int = CANDIDATES) -> LiveBatch:
    payload = fetch_search(query, city, candidates)
    listings = [item for item in payload.get("results") or [] if isinstance(item, dict) and item.get("id")]
    with ThreadPoolExecutor(max_workers=DETAIL_WORKERS) as pool:
        details = list(pool.map(lambda item: fetch_detail(str(item["id"])), listings))
    jobs = [
        normalize(item, detail, rank)
        for rank, (item, detail) in enumerate(zip(listings, details), start=1)
    ]
    total = payload.get("total")
    return LiveBatch(
        total=total if isinstance(total, int) else None,
        criteria=payload.get("criteria") if isinstance(payload.get("criteria"), dict) else {},
        jobs=jobs,
    )


def normalize(listing: dict, detail: dict | None, rank: int) -> dict:
    """Map one JobsForce record onto the Job table's columns."""
    record = {**listing, **(detail or {})}
    location = record.get("location") if isinstance(record.get("location"), dict) else {}
    experience = record.get("experience") if isinstance(record.get("experience"), dict) else {}
    hiring = record.get("hiring") if isinstance(record.get("hiring"), dict) else {}
    salary = record.get("salary") if isinstance(record.get("salary"), dict) else {}

    title = str(record.get("title") or "Untitled role")
    min_years = _as_int(experience.get("min_years"))
    required = string_list(record.get("skills"))
    required_keys = {skill.lower() for skill in required}
    preferred = [skill for skill in string_list(record.get("skills_preferred")) if skill.lower() not in required_keys]

    return {
        "title": title[:200],
        "company": str(hiring.get("display") or hiring.get("name") or PROVIDER_LABEL)[:200],
        "description": _description(record),
        "required_skills": required,
        "preferred_skills": preferred,
        "skills_inferred": False,
        "location": _place(location, record.get("work_mode"))[:200],
        "job_type": str(record.get("job_type") or "unspecified")[:40],
        "experience_years": min_years or 0,
        "experience_level": experience_level(title, min_years, bool(experience.get("fresher_friendly"))),
        "category": str(record.get("category") or "Other")[:80],
        "posting_date": iso_date(record.get("posted_date")),
        "is_synthetic": False,
        "source": PROVIDER,
        "publisher": PROVIDER_LABEL,
        "external_id": str(record["id"])[:200],
        "source_url": record.get("url"),
        "apply_url": record.get("apply_url"),
        "salary_label": salary.get("label") or None,
        "provider_rank": rank,
    }


def _as_int(value) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    return None


def _description(record: dict) -> str:
    parts = [str(record.get("summary") or "").strip(), str(record.get("description") or "").strip()]
    for key, heading in (("responsibilities", "Responsibilities"), ("qualifications", "Qualifications")):
        lines = string_list(record.get(key))
        if lines:
            parts.append(f"{heading}: " + "; ".join(lines))
    text = "\n\n".join(part for part in parts if part)
    return (text or "No description provided.")[:DESCRIPTION_LIMIT]


def _place(location: dict, work_mode) -> str:
    place = ", ".join(str(part) for part in (location.get("city"), location.get("state")) if part)
    place = place or str(location.get("country") or "India")
    mode = str(work_mode or "").strip()
    if location.get("remote") and mode != "remote":
        mode = "remote"
    return f"{place} · {mode}" if mode else place
