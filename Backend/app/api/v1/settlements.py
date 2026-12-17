import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.settlement import (
    SettlementBatchResponse,
    SettlementRecordResponse,
    SettlementUploadResponse,
)
from app.services import settlement_service
from app.services.settlement_service import (
    SettlementDuplicateError,
    SettlementValidationError,
)

router = APIRouter(prefix="/settlements", tags=["settlements"])


@router.post(
    "/upload",
    response_model=SettlementUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_settlement_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> SettlementUploadResponse:
    try:
        batch, errors = await settlement_service.ingest_settlement_csv(db, file)
        return SettlementUploadResponse(
            batch=SettlementBatchResponse.model_validate(batch),
            errors=errors,
        )
    except SettlementDuplicateError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except SettlementValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to ingest settlement CSV",
        )


@router.get("/batches", response_model=list[SettlementBatchResponse])
def list_settlement_batches(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[SettlementBatchResponse]:
    batches = settlement_service.list_batches(db, offset=offset, limit=limit)
    return [SettlementBatchResponse.model_validate(b) for b in batches]


@router.get("/batches/{batch_id}", response_model=SettlementBatchResponse)
def get_settlement_batch(
    batch_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> SettlementBatchResponse:
    batch = settlement_service.get_batch_by_id(db, batch_id)
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Settlement batch not found",
        )
    return SettlementBatchResponse.model_validate(batch)


@router.get(
    "/batches/{batch_id}/records",
    response_model=list[SettlementRecordResponse],
)
def list_settlement_batch_records(
    batch_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[SettlementRecordResponse]:
    records = settlement_service.list_batch_records(
        db, batch_id, offset=offset, limit=limit
    )
    if records is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Settlement batch not found",
        )
    return [SettlementRecordResponse.model_validate(r) for r in records]
