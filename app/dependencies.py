"""FastAPI dependency wiring connecting database sessions, repositories, and services."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories.observation_repository import ObservationRepository
from app.services.etl_service import EtlService
from app.services.observation_service import ObservationService


def get_observation_service(
    session: Annotated[Session, Depends(get_db)],
) -> ObservationService:
    """Build an ObservationService backed by the request's database session."""
    return ObservationService(ObservationRepository(session))


def get_etl_service() -> EtlService:
    """Build the EtlService used by the browser action endpoints."""
    return EtlService()
