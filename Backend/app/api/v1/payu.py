import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.payu import PayUInitiateRequest, PayUInitiateResponse
from app.services import payu_service
from app.services.payu_service import InvalidPaymentStateError, PayUConfigError

router = APIRouter(tags=["payu"])


@router.post(
    "/payments/{payment_id}/initiate",
    response_model=PayUInitiateResponse,
    status_code=status.HTTP_200_OK,
)
def initiate_payment_checkout(
    payment_id: uuid.UUID,
    payload: PayUInitiateRequest,
    db: Session = Depends(get_db),
) -> PayUInitiateResponse:
    try:
        response = payu_service.initiate_payu_checkout(db, payment_id, payload)
    except PayUConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        )
    except InvalidPaymentStateError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initiate PayU checkout",
        )

    if response is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found",
        )
    return response
