import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.gateway_transaction import GatewayAttemptCreate, GatewayAttemptResponse
from app.services import gateway_transaction_service

router = APIRouter(tags=["gateway-attempts"])


@router.post(
    "/payments/{payment_id}/gateway-attempts",
    response_model=GatewayAttemptResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_gateway_attempt(
    payment_id: uuid.UUID,
    _payload: GatewayAttemptCreate | None = Body(default=None),
    db: Session = Depends(get_db),
) -> GatewayAttemptResponse:
    try:
        attempt = gateway_transaction_service.create_gateway_attempt(db, payment_id)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create gateway attempt",
        )

    if attempt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found",
        )
    return GatewayAttemptResponse.model_validate(attempt)


@router.get(
    "/payments/{payment_id}/gateway-attempts",
    response_model=list[GatewayAttemptResponse],
)
def list_gateway_attempts_for_payment(
    payment_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[GatewayAttemptResponse]:
    attempts = gateway_transaction_service.list_gateway_attempts_for_payment(
        db, payment_id
    )
    if attempts is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found",
        )
    return [GatewayAttemptResponse.model_validate(a) for a in attempts]


@router.get(
    "/gateway-attempts/{attempt_id}",
    response_model=GatewayAttemptResponse,
)
def get_gateway_attempt(
    attempt_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> GatewayAttemptResponse:
    attempt = gateway_transaction_service.get_gateway_attempt_by_id(db, attempt_id)
    if attempt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gateway attempt not found",
        )
    return GatewayAttemptResponse.model_validate(attempt)
