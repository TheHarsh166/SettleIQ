import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.exception import (
    ExceptionHistoryResponse,
    ExceptionOccurrenceResponse,
    ExceptionResponse,
    ExceptionSeverity,
    ExceptionStatus,
    ExceptionUpdate,
)
from app.schemas.investigation import InvestigationRunResponse
from app.services import exception_service, investigation_service
from app.services.exception_service import (
    ExceptionNotFoundError,
    InvalidTransitionError,
)

router = APIRouter(prefix="/exceptions", tags=["exceptions"])


@router.get("", response_model=list[ExceptionResponse])
def list_exceptions(
    status: ExceptionStatus | None = Query(default=None),
    severity: ExceptionSeverity | None = Query(default=None),
    exception_type: str | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[ExceptionResponse]:
    items = exception_service.list_exceptions(
        db,
        status=status,
        severity=severity,
        exception_type=exception_type,
        offset=offset,
        limit=limit,
    )
    return [ExceptionResponse.model_validate(i) for i in items]


@router.get("/{exception_id}", response_model=ExceptionResponse)
def get_exception(
    exception_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ExceptionResponse:
    exc = exception_service.get_exception_by_id(db, exception_id)
    if exc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exception not found",
        )
    return ExceptionResponse.model_validate(exc)


@router.get("/{exception_id}/history", response_model=list[ExceptionHistoryResponse])
def get_exception_history(
    exception_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[ExceptionHistoryResponse]:
    history = exception_service.list_exception_history(db, exception_id)
    if history is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exception not found",
        )
    return [ExceptionHistoryResponse.model_validate(h) for h in history]


@router.get(
    "/{exception_id}/occurrences",
    response_model=list[ExceptionOccurrenceResponse],
)
def get_exception_occurrences(
    exception_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[ExceptionOccurrenceResponse]:
    occurrences = exception_service.list_exception_occurrences(db, exception_id)
    if occurrences is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exception not found",
        )
    return [ExceptionOccurrenceResponse.model_validate(o) for o in occurrences]


@router.patch("/{exception_id}", response_model=ExceptionResponse)
def update_exception(
    exception_id: uuid.UUID,
    payload: ExceptionUpdate,
    db: Session = Depends(get_db),
) -> ExceptionResponse:
    try:
        exc = exception_service.update_exception(db, exception_id, payload)
        return ExceptionResponse.model_validate(exc)
    except ExceptionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get(
    "/{exception_id}/investigations",
    response_model=list[InvestigationRunResponse],
)
def list_exception_investigations(
    exception_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[InvestigationRunResponse]:
    """List all investigation runs for a specific exception."""
    runs = investigation_service.list_exception_investigations(db, exception_id)
    if runs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exception not found",
        )
    return [InvestigationRunResponse.model_validate(r) for r in runs]
