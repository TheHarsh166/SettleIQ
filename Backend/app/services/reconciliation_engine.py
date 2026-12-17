import uuid
from collections import defaultdict
from decimal import Decimal
from typing import Iterable

from app.schemas.reconciliation import (
    GatewayTransactionInput,
    PaymentInput,
    ReconciliationOutcome,
    RefundInput,
    SettlementRecordInput,
)


def normalize_ref(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().upper()
    return cleaned if cleaned else None


def _sum_successful_refunds(
    refunds: Iterable[RefundInput],
) -> dict[uuid.UUID, Decimal]:
    totals: dict[uuid.UUID, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for r in refunds:
        if r.status == "SUCCESS":
            totals[r.payment_id] += r.amount
    return totals


def _index_settlements(
    settlements: Iterable[SettlementRecordInput],
) -> tuple[
    dict[str, list[SettlementRecordInput]],
    dict[str, list[SettlementRecordInput]],
]:
    by_gw_ref: dict[str, list[SettlementRecordInput]] = defaultdict(list)
    by_merch_ref: dict[str, list[SettlementRecordInput]] = defaultdict(list)
    for s in settlements:
        gw_ref = normalize_ref(s.gateway_transaction_reference)
        merch_ref = normalize_ref(s.merchant_reference)
        if gw_ref:
            by_gw_ref[gw_ref].append(s)
        if merch_ref:
            by_merch_ref[merch_ref].append(s)
    return by_gw_ref, by_merch_ref


def _find_matching_settlements(
    payment: PaymentInput | None,
    gw: GatewayTransactionInput,
    by_gw_ref: dict[str, list[SettlementRecordInput]],
    by_merch_ref: dict[str, list[SettlementRecordInput]],
) -> list[SettlementRecordInput]:
    payu_ref = normalize_ref(gw.payu_transaction_id)
    if payu_ref and payu_ref in by_gw_ref:
        return by_gw_ref[payu_ref]

    mtx_ref = normalize_ref(gw.merchant_transaction_id)
    if mtx_ref and mtx_ref in by_gw_ref:
        return by_gw_ref[mtx_ref]

    if payment is not None:
        p_ref = normalize_ref(payment.merchant_reference)
        if p_ref and p_ref in by_merch_ref:
            return by_merch_ref[p_ref]

    return []


def _compare_financials(
    payment: PaymentInput,
    gw: GatewayTransactionInput,
    settlement: SettlementRecordInput,
    refunded_amount: Decimal,
) -> tuple[bool, list[str]]:
    discrepancies: list[str] = []

    if payment.currency != gw.currency:
        discrepancies.append(
            f"Currency mismatch between payment ({payment.currency}) and gateway ({gw.currency})"
        )
    if gw.currency != settlement.currency:
        discrepancies.append(
            f"Currency mismatch between gateway ({gw.currency}) and settlement ({settlement.currency})"
        )
    if payment.amount != gw.amount:
        discrepancies.append(
            f"Amount mismatch between payment ({payment.amount}) and gateway ({gw.amount})"
        )
    if gw.amount != settlement.gross_amount:
        discrepancies.append(
            f"Gross amount mismatch between gateway ({gw.amount}) and settlement ({settlement.gross_amount})"
        )
    expected_net = settlement.gross_amount - settlement.fee_amount - settlement.tax_amount
    if expected_net != settlement.net_amount:
        discrepancies.append(
            f"Settlement net math mismatch: {settlement.gross_amount} - {settlement.fee_amount} - {settlement.tax_amount} != {settlement.net_amount}"
        )
    if refunded_amount > payment.amount:
        discrepancies.append(
            f"Refunded amount ({refunded_amount}) exceeds payment amount ({payment.amount})"
        )

    return len(discrepancies) == 0, discrepancies


def reconcile_records(
    payments: Iterable[PaymentInput],
    gateway_transactions: Iterable[GatewayTransactionInput],
    settlement_records: Iterable[SettlementRecordInput],
    refunds: Iterable[RefundInput] = (),
) -> list[ReconciliationOutcome]:
    """Deterministically reconcile payments, gateway transactions, and settlements."""
    outcomes: list[ReconciliationOutcome] = []

    payment_map: dict[uuid.UUID, PaymentInput] = {p.id: p for p in payments}
    refund_totals = _sum_successful_refunds(refunds)
    by_gw_ref, by_merch_ref = _index_settlements(settlement_records)

    gw_by_payment: dict[uuid.UUID, list[GatewayTransactionInput]] = defaultdict(list)
    orphan_gateways: list[GatewayTransactionInput] = []

    for gw in gateway_transactions:
        if gw.payment_id is not None and gw.payment_id in payment_map:
            gw_by_payment[gw.payment_id].append(gw)
        else:
            orphan_gateways.append(gw)

    matched_settlement_ids: set[uuid.UUID] = set()

    for payment in payment_map.values():
        attempts = gw_by_payment.get(payment.id, [])
        refunded = refund_totals.get(payment.id, Decimal("0.00"))

        if not attempts:
            if payment.status in {"SUCCESS", "PARTIALLY_REFUNDED", "REFUNDED"}:
                outcomes.append(
                    ReconciliationOutcome(
                        result_status="MISSING_GATEWAY",
                        payment_id=payment.id,
                        expected_amount=payment.amount,
                        actual_amount=None,
                        evidence={"reason": "No gateway transaction found for payment"},
                    )
                )
            continue

        successful_attempts = [a for a in attempts if a.status == "SUCCESS"]

        if len(successful_attempts) > 1:
            for dup_gw in successful_attempts:
                outcomes.append(
                    ReconciliationOutcome(
                        result_status="DUPLICATE",
                        payment_id=payment.id,
                        gateway_transaction_id=dup_gw.id,
                        expected_amount=payment.amount,
                        actual_amount=dup_gw.amount,
                        evidence={
                            "reason": "Multiple successful gateway attempts for single payment",
                            "successful_attempt_count": len(successful_attempts),
                        },
                    )
                )
            continue

        if not successful_attempts:
            # Payment has only FAILED/PENDING attempts
            if payment.status in {"SUCCESS", "PARTIALLY_REFUNDED", "REFUNDED"}:
                outcomes.append(
                    ReconciliationOutcome(
                        result_status="MISMATCHED",
                        payment_id=payment.id,
                        gateway_transaction_id=attempts[0].id,
                        expected_amount=payment.amount,
                        actual_amount=attempts[0].amount,
                        evidence={
                            "reason": f"Payment status is {payment.status} but no SUCCESS gateway attempt exists"
                        },
                    )
                )
            else:
                # Check if a failed/pending attempt unexpectedly settled
                for att in attempts:
                    s_matches = _find_matching_settlements(
                        payment, att, by_gw_ref, by_merch_ref
                    )
                    for s in s_matches:
                        matched_settlement_ids.add(s.id)
                        outcomes.append(
                            ReconciliationOutcome(
                                result_status="MISMATCHED",
                                payment_id=payment.id,
                                gateway_transaction_id=att.id,
                                settlement_record_id=s.id,
                                expected_amount=Decimal("0.00"),
                                actual_amount=s.gross_amount,
                                evidence={
                                    "reason": f"Unexpected settlement for {payment.status} payment"
                                },
                            )
                        )
            continue

        primary_gw = successful_attempts[0]

        if payment.status == "FAILED":
            outcomes.append(
                ReconciliationOutcome(
                    result_status="MISMATCHED",
                    payment_id=payment.id,
                    gateway_transaction_id=primary_gw.id,
                    expected_amount=Decimal("0.00"),
                    actual_amount=primary_gw.amount,
                    evidence={
                        "reason": "Payment marked FAILED but gateway transaction succeeded"
                    },
                )
            )
            continue

        s_matches = _find_matching_settlements(
            payment, primary_gw, by_gw_ref, by_merch_ref
        )

        if not s_matches:
            outcomes.append(
                ReconciliationOutcome(
                    result_status="MISSING_SETTLEMENT",
                    payment_id=payment.id,
                    gateway_transaction_id=primary_gw.id,
                    expected_amount=primary_gw.amount,
                    actual_amount=None,
                    evidence={
                        "reason": "Captured gateway transaction has no settlement record (may be delayed)",
                        "refunded_amount": str(refunded),
                    },
                )
            )
            continue

        if len(s_matches) > 1:
            for s in s_matches:
                matched_settlement_ids.add(s.id)
                outcomes.append(
                    ReconciliationOutcome(
                        result_status="DUPLICATE",
                        payment_id=payment.id,
                        gateway_transaction_id=primary_gw.id,
                        settlement_record_id=s.id,
                        expected_amount=primary_gw.amount,
                        actual_amount=s.gross_amount,
                        evidence={
                            "reason": "Multiple settlement records matched single gateway transaction",
                            "duplicate_count": len(s_matches),
                        },
                    )
                )
            continue

        settlement = s_matches[0]
        matched_settlement_ids.add(settlement.id)
        is_ok, discrepancies = _compare_financials(
            payment, primary_gw, settlement, refunded
        )

        outcomes.append(
            ReconciliationOutcome(
                result_status="MATCHED" if is_ok else "MISMATCHED",
                payment_id=payment.id,
                gateway_transaction_id=primary_gw.id,
                settlement_record_id=settlement.id,
                expected_amount=payment.amount,
                actual_amount=settlement.gross_amount,
                evidence={
                    "discrepancies": discrepancies,
                    "fee_amount": str(settlement.fee_amount),
                    "tax_amount": str(settlement.tax_amount),
                    "net_amount": str(settlement.net_amount),
                    "refunded_amount": str(refunded),
                },
            )
        )

    for gw in orphan_gateways:
        outcomes.append(
            ReconciliationOutcome(
                result_status="UNKNOWN_GATEWAY",
                gateway_transaction_id=gw.id,
                expected_amount=None,
                actual_amount=gw.amount,
                evidence={"reason": "Gateway transaction has no matching internal payment"},
            )
        )

    for s in settlement_records:
        if s.id not in matched_settlement_ids:
            outcomes.append(
                ReconciliationOutcome(
                    result_status="UNKNOWN_SETTLEMENT",
                    settlement_record_id=s.id,
                    expected_amount=None,
                    actual_amount=s.gross_amount,
                    evidence={
                        "reason": "Settlement record has no matching gateway transaction or payment"
                    },
                )
            )

    return outcomes
