import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.reconciliation import (
    ReconciliationResultResponse,
    ReconciliationRunResponse,
)
from app.services import reconciliation_service

router = APIRouter(prefix="/reconciliation", tags=["reconciliation"])


@router.post(
    "/runs",
    response_model=ReconciliationRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def trigger_run(db: Session = Depends(get_db)) -> ReconciliationRunResponse:
    try:
        run = reconciliation_service.trigger_reconciliation_run(db)
        return ReconciliationRunResponse.model_validate(run)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Reconciliation run failed",
        )


@router.get("/runs", response_model=list[ReconciliationRunResponse])
def list_reconciliation_runs(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[ReconciliationRunResponse]:
    runs = reconciliation_service.list_runs(db, offset=offset, limit=limit)
    return [ReconciliationRunResponse.model_validate(r) for r in runs]


@router.get("/runs/{run_id}", response_model=ReconciliationRunResponse)
def get_reconciliation_run(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ReconciliationRunResponse:
    run = reconciliation_service.get_run_by_id(db, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reconciliation run not found",
        )
    return ReconciliationRunResponse.model_validate(run)


@router.get(
    "/runs/{run_id}/results",
    response_model=list[ReconciliationResultResponse],
)
def list_reconciliation_run_results(
    run_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[ReconciliationResultResponse]:
    results = reconciliation_service.list_run_results(
        db, run_id, offset=offset, limit=limit
    )
    if results is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reconciliation run not found",
        )
    return [ReconciliationResultResponse.model_validate(r) for r in results]
