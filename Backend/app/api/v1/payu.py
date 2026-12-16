import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.payu import PayUInitiateRequest, PayUInitiateResponse
from app.services import payu_service, payu_verification_service
from app.services.payu_service import InvalidPaymentStateError, PayUConfigError
from app.services.payu_verification_service import (
    PayUConflictError,
    PayUNotFoundError,
    PayUVerificationError,
)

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


async def _handle_payu_form_response(
    request: Request,
    db: Session,
) -> dict[str, str]:
    form = await request.form()
    payload = {k: str(v) for k, v in form.items()}
    try:
        return payu_verification_service.process_payu_response(db, payload)
    except PayUVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except PayUNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except PayUConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process PayU response",
        )


@router.post("/payments/payu/success", status_code=status.HTTP_200_OK)
async def payu_success_callback(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return await _handle_payu_form_response(request, db)


@router.post("/payments/payu/failure", status_code=status.HTTP_200_OK)
async def payu_failure_callback(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return await _handle_payu_form_response(request, db)


@router.post("/payments/payu/webhook", status_code=status.HTTP_200_OK)
async def payu_webhook(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return await _handle_payu_form_response(request, db)
