"""REST API endpoints for Lab 5 supervised classification experiments."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.controllers.api.errors import domain_errors_as_http
from app.controllers.api.schemas import (
    AlgorithmResponse,
    ClassificationEvaluationResponse,
    ClassificationRequestBody,
)
from app.dependencies import get_classification_service
from app.services.classification_service import ClassificationService

router = APIRouter(prefix="/api/ml", tags=["ml"])
Service = Annotated[ClassificationService, Depends(get_classification_service)]


@router.get("/algorithms")
def list_algorithms() -> list[AlgorithmResponse]:
    """Return available classification algorithms and their parameter schemas."""
    return [
        AlgorithmResponse.from_algorithm(algo)
        for algo in ClassificationService.list_algorithms()
    ]


@router.post("/classification/evaluations")
def evaluate_classifier(
    body: ClassificationRequestBody,
    service: Service,
) -> ClassificationEvaluationResponse:
    """Run one leak-free classification evaluation (synchronous def -> FastAPI thread pool)."""
    with domain_errors_as_http():
        result = service.evaluate(body.to_domain())
    return ClassificationEvaluationResponse.from_domain(result)
