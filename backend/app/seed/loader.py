import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.job import Job
from app.seed.jobs import SEED_JOBS

logger = logging.getLogger(__name__)

SYNTHETIC_PREFIX = "Synthetic posting. "


def seed_if_empty(db: Session) -> int:
    """Insert the synthetic jobs when the table has no rows.

    Restarting the API does not duplicate them. Deleting every job and
    restarting will load the seed again.
    """
    existing = db.scalar(select(func.count()).select_from(Job)) or 0
    if existing:
        return int(existing)

    for item in SEED_JOBS:
        payload = dict(item)
        payload["description"] = SYNTHETIC_PREFIX + payload["description"]
        payload["is_synthetic"] = True
        payload["source"] = "synthetic"
        db.add(Job(**payload))
    db.commit()
    logger.info("Inserted %s synthetic jobs", len(SEED_JOBS))
    return len(SEED_JOBS)
