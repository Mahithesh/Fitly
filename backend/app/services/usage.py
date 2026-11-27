"""Daily and monthly caps for paid APIs.

A call is counted before it is sent, so two searches running at the same
time cannot both slip past the last unit. Days and months follow the
server's local date. The monthly cap uses calendar months, which may not
line up with the provider's billing cycle.
"""

import threading
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select

from app.database import session_scope
from app.models.usage import ApiUsage

_lock = threading.Lock()


class LimitReached(RuntimeError):
    def __init__(self, period: str, limit: int) -> None:
        super().__init__(f"{period} limit of {limit} reached")
        self.period = period
        self.limit = limit


@dataclass(frozen=True)
class Usage:
    today: int
    this_month: int


def _today() -> date:
    return date.today()


def _counts(db, provider: str, today: date) -> tuple[ApiUsage | None, int]:
    row = db.scalars(select(ApiUsage).where(ApiUsage.provider == provider, ApiUsage.day == today)).first()
    month_total = db.scalar(
        select(func.coalesce(func.sum(ApiUsage.count), 0)).where(
            ApiUsage.provider == provider,
            ApiUsage.day >= today.replace(day=1),
            ApiUsage.day <= today,
        )
    )
    return row, int(month_total or 0)


def current(provider: str) -> Usage:
    with session_scope() as db:
        row, month_total = _counts(db, provider, _today())
        return Usage(today=row.count if row else 0, this_month=month_total)


def reserve(provider: str, daily_limit: int, monthly_limit: int) -> None:
    """Count one call, or raise LimitReached. A limit of 0 means no cap."""
    with _lock, session_scope() as db:
        today = _today()
        row, month_total = _counts(db, provider, today)
        used_today = row.count if row else 0
        if monthly_limit > 0 and month_total >= monthly_limit:
            raise LimitReached("monthly", monthly_limit)
        if daily_limit > 0 and used_today >= daily_limit:
            raise LimitReached("daily", daily_limit)
        if row is None:
            row = ApiUsage(provider=provider, day=today, count=0)
            db.add(row)
        row.count += 1
