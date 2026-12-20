import uuid
from typing import Any

from langchain_core.tools import BaseTool, tool
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.exception import Exception as ReconException
from app.models.exception import ExceptionOccurrence
from app.models.payment import GatewayTransaction, Payment
from app.models.reconciliation import ReconciliationResult, ReconciliationRun
from app.models.settlement import SettlementRecord
from app.services.policy_retrieval_service import (
    PolicyRetrievalError,
    search_policy_chunks,
)


def _parse_uuid(value: str, field_name: str) -> tuple[uuid.UUID | None, dict[str, Any] | None]:
    try:
        return uuid.UUID(str(value).strip()), None
    except (ValueError, AttributeError):
        return None, {"found": False, "error": f"Invalid UUID for {field_name}: '{value}'."}


def create_investigation_tools(db: Session) -> list[BaseTool]:
    """Create read-only investigation tools bound to a SQLAlchemy session."""

    @tool
    def get_exception_details(exception_id: str) -> dict[str, Any]:
        """Fetch exception metadata including type, severity, status, description, and occurrence count."""
        parsed_id, err = _parse_uuid(exception_id, "exception_id")
        if err:
            return err
        try:
            exc_obj = db.get(ReconException, parsed_id)
            if exc_obj is None:
                return {"found": False, "error": f"Exception {exception_id} not found."}
            occurrence_ids = [
                str(o.reconciliation_result_id)
                for o in (exc_obj.occurrences or [])
            ]
            return {
                "found": True,
                "exception_id": str(exc_obj.id),
                "exception_type": exc_obj.exception_type,
                "severity": exc_obj.severity,
                "status": exc_obj.status,
                "description": exc_obj.description,
                "fingerprint": exc_obj.fingerprint,
                "created_at": exc_obj.created_at.isoformat() if exc_obj.created_at else None,
                "reconciliation_result_ids": occurrence_ids,
            }
        except SQLAlchemyError as exc:
            return {"found": False, "error": f"Database error fetching exception: {type(exc).__name__}"}

    @tool
    def get_payment_details(payment_id: str) -> dict[str, Any]:
        """Fetch internal payment record including amount, currency, merchant_reference, and status."""
        parsed_id, err = _parse_uuid(payment_id, "payment_id")
        if err:
            return err
        try:
            payment = db.get(Payment, parsed_id)
            if payment is None:
                return {"found": False, "error": f"Payment {payment_id} not found."}
            return {
                "found": True,
                "payment_id": str(payment.id),
                "merchant_reference": payment.merchant_reference,
                "amount": str(payment.amount),
                "currency": payment.currency,
                "status": payment.status,
                "created_at": payment.created_at.isoformat() if payment.created_at else None,
                "updated_at": payment.updated_at.isoformat() if payment.updated_at else None,
            }
        except SQLAlchemyError as exc:
            return {"found": False, "error": f"Database error fetching payment: {type(exc).__name__}"}

    @tool
    def get_gateway_transactions(payment_id: str) -> dict[str, Any]:
        """Fetch all gateway transaction attempts associated with a payment_id."""
        parsed_id, err = _parse_uuid(payment_id, "payment_id")
        if err:
            return err
        try:
            txns = db.scalars(
                select(GatewayTransaction)
                .where(GatewayTransaction.payment_id == parsed_id)
                .order_by(GatewayTransaction.transaction_time.asc())
            ).all()
            if not txns:
                return {"found": False, "payment_id": payment_id, "transactions": []}
            return {
                "found": True,
                "payment_id": payment_id,
                "count": len(txns),
                "transactions": [
                    {
                        "id": str(t.id),
                        "merchant_transaction_id": t.merchant_transaction_id,
                        "payu_transaction_id": t.payu_transaction_id,
                        "amount": str(t.amount),
                        "currency": t.currency,
                        "status": t.status,
                        "transaction_time": t.transaction_time.isoformat() if t.transaction_time else None,
                    }
                    for t in txns
                ],
            }
        except SQLAlchemyError as exc:
            return {"found": False, "error": f"Database error fetching gateway transactions: {type(exc).__name__}"}

    @tool
    def get_settlement_records(
        payment_id: str | None = None,
        merchant_reference: str | None = None,
    ) -> dict[str, Any]:
        """Fetch settlement records by payment_id (via reconciliation results) or merchant_reference."""
        if not payment_id and not merchant_reference:
            return {
                "found": False,
                "error": "Provide either payment_id or merchant_reference.",
                "records": [],
            }
        try:
            records: list[SettlementRecord] = []
            if payment_id:
                parsed_id, err = _parse_uuid(payment_id, "payment_id")
                if err:
                    return err
                stmt = (
                    select(SettlementRecord)
                    .join(
                        ReconciliationResult,
                        ReconciliationResult.settlement_record_id == SettlementRecord.id,
                    )
                    .where(ReconciliationResult.payment_id == parsed_id)
                )
                records = list(db.scalars(stmt).all())

            if not records and merchant_reference:
                records = list(
                    db.scalars(
                        select(SettlementRecord).where(
                            SettlementRecord.merchant_reference == merchant_reference.strip()
                        )
                    ).all()
                )

            if not records:
                return {"found": False, "records": []}

            return {
                "found": True,
                "count": len(records),
                "records": [
                    {
                        "id": str(r.id),
                        "batch_id": str(r.batch_id),
                        "gateway_transaction_reference": r.gateway_transaction_reference,
                        "merchant_reference": r.merchant_reference,
                        "gross_amount": str(r.gross_amount),
                        "fee_amount": str(r.fee_amount),
                        "tax_amount": str(r.tax_amount),
                        "net_amount": str(r.net_amount),
                        "currency": r.currency,
                        "settled_at": r.settled_at.isoformat() if r.settled_at else None,
                    }
                    for r in records
                ],
            }
        except SQLAlchemyError as exc:
            return {"found": False, "error": f"Database error fetching settlement records: {type(exc).__name__}"}

    @tool
    def get_reconciliation_evidence(exception_id: str) -> dict[str, Any]:
        """Fetch reconciliation results and run metadata linked to an exception_id."""
        parsed_id, err = _parse_uuid(exception_id, "exception_id")
        if err:
            return err
        try:
            rows = db.execute(
                select(ReconciliationResult, ReconciliationRun)
                .join(
                    ExceptionOccurrence,
                    ExceptionOccurrence.reconciliation_result_id == ReconciliationResult.id,
                )
                .join(
                    ReconciliationRun,
                    ReconciliationRun.id == ReconciliationResult.run_id,
                )
                .where(ExceptionOccurrence.exception_id == parsed_id)
            ).all()

            if not rows:
                return {"found": False, "exception_id": exception_id, "results": []}

            return {
                "found": True,
                "exception_id": exception_id,
                "count": len(rows),
                "results": [
                    {
                        "reconciliation_result_id": str(res.id),
                        "run_id": str(run.id),
                        "run_status": run.status,
                        "result_status": res.result_status,
                        "payment_id": str(res.payment_id) if res.payment_id else None,
                        "gateway_transaction_id": str(res.gateway_transaction_id)
                        if res.gateway_transaction_id
                        else None,
                        "settlement_record_id": str(res.settlement_record_id)
                        if res.settlement_record_id
                        else None,
                        "expected_amount": str(res.expected_amount)
                        if res.expected_amount is not None
                        else None,
                        "actual_amount": str(res.actual_amount)
                        if res.actual_amount is not None
                        else None,
                        "evidence": res.evidence,
                    }
                    for res, run in rows
                ],
            }
        except SQLAlchemyError as exc:
            return {"found": False, "error": f"Database error fetching reconciliation evidence: {type(exc).__name__}"}

    @tool
    def search_payment_policies(query: str, top_k: int = 3) -> dict[str, Any]:
        """Search uploaded payment policy PDFs for rules, SLAs, fees, or settlement procedures."""
        try:
            chunks = search_policy_chunks(db, question=query, top_k=min(max(top_k, 1), 5))
        except PolicyRetrievalError as exc:
            return {"found": False, "error": exc.message, "chunks": []}

        if not chunks:
            return {"found": False, "chunks": []}

        return {
            "found": True,
            "count": len(chunks),
            "chunks": [
                {
                    "document_id": str(c.document_id),
                    "document_name": c.document_name,
                    "document_type": c.document_type,
                    "page_number": c.page_number,
                    "chunk_index": c.chunk_index,
                    "similarity_score": c.similarity_score,
                    "chunk_text": c.chunk_text,
                }
                for c in chunks
            ],
        }

    return [
        get_exception_details,
        get_payment_details,
        get_gateway_transactions,
        get_settlement_records,
        get_reconciliation_evidence,
        search_payment_policies,
    ]
