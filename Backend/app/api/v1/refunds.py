import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.refund import RefundCreate, RefundResponse
from app.services import refund_service
from app.services.refund_service import (
    RefundGatewayError,
    RefundNotFoundError,
    RefundValidationError,
)

router = APIRouter(tags=["refunds"])


@router.post(
    "/payments/{payment_id}/refunds",
    response_model=RefundResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_refund(
    payment_id: uuid.UUID,
    payload: RefundCreate,
    db: Session = Depends(get_db),
) -> RefundResponse:
    try:
        refund = refund_service.initiate_refund(db, payment_id, payload)
        return RefundResponse.model_validate(refund)
    except RefundNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except RefundValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except RefundGatewayError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initiate refund",
        )


@router.get(
    "/payments/{payment_id}/refunds",
    response_model=list[RefundResponse],
)
def list_payment_refunds(
    payment_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[RefundResponse]:
    refunds = refund_service.list_refunds_for_payment(db, payment_id)
    if refunds is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found"
        )
    return [RefundResponse.model_validate(r) for r in refunds]


@router.get(
    "/refunds/{refund_id}",
    response_model=RefundResponse,
)
def get_refund(
    refund_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RefundResponse:
    refund = refund_service.get_refund_by_id(db, refund_id)
    if refund is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Refund not found"
        )
    return RefundResponse.model_validate(refund)


@router.post(
    "/refunds/{refund_id}/verify",
    response_model=RefundResponse,
)
def verify_refund_status(
    refund_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RefundResponse:
    try:
        refund = refund_service.check_refund_status(db, refund_id)
        return RefundResponse.model_validate(refund)
    except RefundNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except RefundGatewayError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify refund status",
        )
