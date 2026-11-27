"""Pieces every live job source shares: the error type, the batch shape,
TLS settings, and small field parsers."""

import re
import ssl
from dataclasses import dataclass, field
from datetime import date, timedelta

import truststore


class LiveSourceError(RuntimeError):
    pass


@dataclass(frozen=True)
class LiveBatch:
    total: int | None
    jobs: list[dict]
    criteria: dict = field(default_factory=dict)


# Verify certificates against the operating system's trust store. Networks
# that inspect TLS install their root certificate there, not in certifi.
SSL_CONTEXT = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
USER_AGENT = "JobMatch portfolio demo"
DESCRIPTION_LIMIT = 6000

ENTRY_TITLE_WORDS = ("intern", "trainee", "fresher", "junior", "graduate", "entry")
SENIOR_TITLE_WORDS = ("senior", "lead", "principal", "head", "manager", "architect", "staff")

RELATIVE_AGE = re.compile(r"(\d+)\+?\s*(hour|day|week|month)s?\s+ago")
AGE_UNITS = {"hour": 0, "day": 1, "week": 7, "month": 30}


def string_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    seen: set[str] = set()
    items: list[str] = []
    for entry in value:
        text = str(entry).strip() if isinstance(entry, (str, int, float)) else ""
        if text and text.lower() not in seen:
            seen.add(text.lower())
            items.append(text)
    return items


def experience_level(title: str, min_years: int | None, fresher_friendly: bool = False) -> str:
    lowered = title.lower()
    if any(word in lowered for word in ENTRY_TITLE_WORDS):
        return "entry"
    if any(word in lowered for word in SENIOR_TITLE_WORDS):
        return "senior"
    if fresher_friendly or (min_years is not None and min_years <= 1):
        return "entry"
    if min_years is None:
        return "unspecified"
    return "senior" if min_years >= 5 else "mid"


def iso_date(value) -> date:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return date.today()


def relative_date(text: str | None, today: date | None = None) -> date:
    """Turn "3 days ago" or "30+ days ago" into a date. Unknown text means today."""
    today = today or date.today()
    match = RELATIVE_AGE.search((text or "").lower())
    if match is None:
        return today
    return today - timedelta(days=int(match.group(1)) * AGE_UNITS[match.group(2)])
