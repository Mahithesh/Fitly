from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.retrieval.index import JobIndex

DbSession = Annotated[Session, Depends(get_db)]


def get_index(request: Request) -> JobIndex:
    return request.app.state.index


SearchIndex = Annotated[JobIndex, Depends(get_index)]
