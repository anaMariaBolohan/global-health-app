"""FastAPI dependency wiring connecting database sessions, repositories, and services."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.observation_repository import ObservationRepository
from app.repositories.period_average_repository import PeriodAverageRepository
from app.services.analysis_service import AnalysisService
from app.services.classification_service import ClassificationService
from app.services.etl_service import EtlService
from app.services.observation_service import ObservationService
from app.services.period_average_service import PeriodAverageService


def get_observation_service(
    session: Annotated[Session, Depends(get_db)],
) -> ObservationService:
    """Build an ObservationService backed by the request's database session."""
    return ObservationService(ObservationRepository(session))


def get_period_average_service(
    session: Annotated[Session, Depends(get_db)],
) -> PeriodAverageService:
    """Build a PeriodAverageService backed by the request's database session."""
    return PeriodAverageService(PeriodAverageRepository(session))


def get_analysis_service(
    session: Annotated[Session, Depends(get_db)],
) -> AnalysisService:
    """Build an AnalysisService backed by the request's database session."""
    return AnalysisService(AnalysisRepository(session))


def get_classification_service(
    session: Annotated[Session, Depends(get_db)],
) -> ClassificationService:
    """Build a ClassificationService backed by the request's database session."""
    return ClassificationService(AnalysisRepository(session))


def get_etl_service() -> EtlService:
    """Build the EtlService used by the browser action endpoints."""
    return EtlService()
