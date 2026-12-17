import unittest
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from app.schemas.reconciliation import (
    GatewayTransactionInput,
    PaymentInput,
    RefundInput,
    SettlementRecordInput,
)
from app.services.reconciliation_engine import reconcile_records

NOW = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)


def make_payment(
    *,
    amount: str = "1000.00",
    currency: str = "INR",
    status: str = "SUCCESS",
    ref: str = "PAY-001",
) -> PaymentInput:
    return PaymentInput(
        id=uuid.uuid4(),
        merchant_reference=ref,
        amount=Decimal(amount),
        currency=currency,
        status=status,
    )


def make_gw(
    *,
    payment_id: uuid.UUID | None,
    amount: str = "1000.00",
    currency: str = "INR",
    status: str = "SUCCESS",
    mtx: str = "TXN-001",
    payu_id: str | None = "MIH-001",
) -> GatewayTransactionInput:
    return GatewayTransactionInput(
        id=uuid.uuid4(),
        payment_id=payment_id,
        merchant_transaction_id=mtx,
        payu_transaction_id=payu_id,
        amount=Decimal(amount),
        currency=currency,
        status=status,
        transaction_time=NOW,
    )


def make_settlement(
    *,
    gw_ref: str | None = "MIH-001",
    merch_ref: str | None = "PAY-001",
    gross: str = "1000.00",
    fee: str = "20.00",
    tax: str = "3.60",
    net: str = "976.40",
    currency: str = "INR",
) -> SettlementRecordInput:
    return SettlementRecordInput(
        id=uuid.uuid4(),
        gateway_transaction_reference=gw_ref,
        merchant_reference=merch_ref,
        gross_amount=Decimal(gross),
        fee_amount=Decimal(fee),
        tax_amount=Decimal(tax),
        net_amount=Decimal(net),
        currency=currency,
        settled_at=NOW,
    )


class TestReconciliationEngine(unittest.TestCase):
    def test_exact_match_with_normal_fee_deduction(self) -> None:
        p = make_payment()
        gw = make_gw(payment_id=p.id)
        s = make_settlement()

        outcomes = reconcile_records([p], [gw], [s])
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(outcomes[0].result_status, "MATCHED")
        self.assertEqual(outcomes[0].evidence["fee_amount"], "20.00")

    def test_missing_gateway_for_success_payment(self) -> None:
        p = make_payment(status="SUCCESS")
        outcomes = reconcile_records([p], [], [])
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(outcomes[0].result_status, "MISSING_GATEWAY")

    def test_unknown_gateway_and_unknown_settlement(self) -> None:
        gw = make_gw(payment_id=None, mtx="TXN-ORPHAN", payu_id="MIH-ORPHAN")
        s = make_settlement(gw_ref="MIH-UNKNOWN", merch_ref="PAY-UNKNOWN")

        outcomes = reconcile_records([], [gw], [s])
        statuses = {o.result_status for o in outcomes}
        self.assertEqual(statuses, {"UNKNOWN_GATEWAY", "UNKNOWN_SETTLEMENT"})

    def test_missing_settlement_delayed(self) -> None:
        p = make_payment()
        gw = make_gw(payment_id=p.id)
        outcomes = reconcile_records([p], [gw], [])
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(outcomes[0].result_status, "MISSING_SETTLEMENT")

    def test_duplicate_gateway_attempts(self) -> None:
        p = make_payment()
        gw1 = make_gw(payment_id=p.id, mtx="TXN-1", payu_id="MIH-1")
        gw2 = make_gw(payment_id=p.id, mtx="TXN-2", payu_id="MIH-2")
        outcomes = reconcile_records([p], [gw1, gw2], [])
        self.assertEqual(len(outcomes), 2)
        self.assertTrue(all(o.result_status == "DUPLICATE" for o in outcomes))

    def test_duplicate_settlement_records(self) -> None:
        p = make_payment()
        gw = make_gw(payment_id=p.id)
        s1 = make_settlement()
        s2 = make_settlement()
        outcomes = reconcile_records([p], [gw], [s1, s2])
        self.assertEqual(len(outcomes), 2)
        self.assertTrue(all(o.result_status == "DUPLICATE" for o in outcomes))

    def test_amount_and_currency_mismatch(self) -> None:
        p = make_payment(amount="1000.00", currency="INR")
        gw = make_gw(payment_id=p.id, amount="900.00", currency="USD")
        s = make_settlement(gross="900.00", fee="0.00", tax="0.00", net="900.00", currency="USD")
        outcomes = reconcile_records([p], [gw], [s])
        self.assertEqual(outcomes[0].result_status, "MISMATCHED")
        self.assertGreaterEqual(len(outcomes[0].evidence["discrepancies"]), 2)

    def test_failed_payment_with_unexpected_settlement(self) -> None:
        p = make_payment(status="FAILED")
        gw = make_gw(payment_id=p.id, status="FAILED")
        s = make_settlement()
        outcomes = reconcile_records([p], [gw], [s])
        self.assertEqual(outcomes[0].result_status, "MISMATCHED")

    def test_multiple_attempts_one_failed_one_success(self) -> None:
        p = make_payment()
        gw_fail = make_gw(payment_id=p.id, status="FAILED", mtx="TXN-1", payu_id=None)
        gw_ok = make_gw(payment_id=p.id, status="SUCCESS", mtx="TXN-2", payu_id="MIH-2")
        s = make_settlement(gw_ref="MIH-2")
        outcomes = reconcile_records([p], [gw_fail, gw_ok], [s])
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(outcomes[0].result_status, "MATCHED")

    def test_partial_refund_preserves_original_gross_match(self) -> None:
        p = make_payment(amount="1000.00", status="PARTIALLY_REFUNDED")
        gw = make_gw(payment_id=p.id, amount="1000.00")
        s = make_settlement(gross="1000.00", fee="20.00", tax="3.60", net="976.40")
        refund = RefundInput(
            id=uuid.uuid4(),
            payment_id=p.id,
            amount=Decimal("250.00"),
            status="SUCCESS",
        )
        outcomes = reconcile_records([p], [gw], [s], [refund])
        self.assertEqual(outcomes[0].result_status, "MATCHED")
        self.assertEqual(outcomes[0].evidence["refunded_amount"], "250.00")


if __name__ == "__main__":
    unittest.main()
