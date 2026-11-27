import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import agent, evaluation, health, jobs, profile, search
from app.database import init_db, session_scope
from app.retrieval.index import JobIndex
from app.seed.loader import seed_if_empty

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    init_db()
    with session_scope() as db:
        count = seed_if_empty(db)
    logger.info("Job table ready with %s rows. Seed rows are synthetic.", count)
    app.state.index = JobIndex()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Fitly API",
        version="0.1.0",
        description=(
            "Practice job-matching API. The seeded postings are synthetic and "
            "must not be described as live openings. Match scores are an "
            "experimental weighted sum, not probabilities."
        ),
        lifespan=lifespan,
    )
    app.include_router(health.router)
    app.include_router(profile.router)
    app.include_router(jobs.router)
    app.include_router(search.router)
    app.include_router(agent.router)
    app.include_router(evaluation.router)
    return app


app = create_app()
