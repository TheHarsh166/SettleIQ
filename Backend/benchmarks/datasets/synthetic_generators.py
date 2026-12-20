import random
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.schemas.reconciliation import (
    GatewayTransactionInput,
    PaymentInput,
    RefundInput,
    SettlementRecordInput,
)

OutcomeKey = tuple[uuid.UUID | None, uuid.UUID | None, uuid.UUID | None]


@dataclass(frozen=True)
class ReconciliationDatasetInputs:
    """Input records passed directly to reconcile_records() or seeded into an isolated test DB."""

    payments: list[PaymentInput]
    gateway_transactions: list[GatewayTransactionInput]
    settlement_records: list[SettlementRecordInput]
    refunds: list[RefundInput] = field(default_factory=list)


@dataclass(frozen=True)
class ReconciliationGroundTruth:
    """Expected classifications stored separately from input records."""

    expected_by_key: dict[OutcomeKey, str]
    expected_counts: dict[str, int]
    scenario_counts: dict[str, int]


@dataclass(frozen=True)
class GeneratedReconciliationDataset:
    size: int
    seed: int
    inputs: ReconciliationDatasetInputs
    ground_truth: ReconciliationGroundTruth


def _det_uuid(rng: random.Random) -> uuid.UUID:
    return uuid.UUID(int=rng.getrandbits(128))


def generate_reconciliation_dataset(
    size: int = 1000,
    seed: int = 42,
) -> GeneratedReconciliationDataset:
    """Generate a deterministic synthetic reconciliation dataset with ground-truth labels.

    Covers all 7 result categories and controlled scenarios:
    - MATCHED (including multi-attempt retry FAILED->SUCCESS and delayed T+2 settlements)
    - MISMATCHED (amount mismatch and FAILED payment with SUCCESS gateway)
    - MISSING_GATEWAY
    - MISSING_SETTLEMENT
    - UNKNOWN_GATEWAY
    - UNKNOWN_SETTLEMENT
    - DUPLICATE (2 SUCCESS gateway attempts for a single payment)
    """
    if size < 10:
        raise ValueError("Dataset size must be at least 10 to cover all categories.")

    rng = random.Random(seed)
    base_time = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)

    payments: list[PaymentInput] = []
    gateways: list[GatewayTransactionInput] = []
    settlements: list[SettlementRecordInput] = []
    refunds: list[RefundInput] = []

    expected_by_key: dict[OutcomeKey, str] = {}
    scenario_counts: Counter[str] = Counter()

    # Exact category allocations summing to `size`
    n_mismatched = max(1, round(size * 0.08))
    n_missing_gw = max(1, round(size * 0.05))
    n_missing_stl = max(1, round(size * 0.06))
    n_unknown_gw = max(1, round(size * 0.04))
    n_unknown_stl = max(1, round(size * 0.04))
    n_duplicate = max(1, round(size * 0.03))
    n_matched = size - (
        n_mismatched
        + n_missing_gw
        + n_missing_stl
        + n_unknown_gw
        + n_unknown_stl
        + n_duplicate
    )

    idx = 0

    def next_amount() -> Decimal:
        rupees = rng.choice([499, 1299, 2450, 7800, 12999, 24500, 48500, 64500])
        return Decimal(f"{rupees}.00")

    # 1. MATCHED (includes multi-attempt retries & delayed T+2 settlements)
    for i in range(n_matched):
        idx += 1
        pid = _det_uuid(rng)
        gid = _det_uuid(rng)
        sid = _det_uuid(rng)
        amt = next_amount()
        fee = (amt * Decimal("0.02")).quantize(Decimal("0.01"))
        tax = (fee * Decimal("0.18")).quantize(Decimal("0.01"))
        net = amt - fee - tax
        ref = f"ORD-SYN-{seed}-{idx:06d}"
        mtx = f"MTX-SYN-{seed}-{idx:06d}"
        payu_id = f"MIH-SYN-{seed}-{idx:06d}"
        tx_time = base_time + timedelta(minutes=idx)

        payments.append(
            PaymentInput(
                id=pid,
                merchant_reference=ref,
                amount=amt,
                currency="INR",
                status="SUCCESS",
            )
        )

        # Every 5th matched payment has a prior FAILED gateway attempt (multi-attempt scenario)
        if i % 5 == 0:
            gateways.append(
                GatewayTransactionInput(
                    id=_det_uuid(rng),
                    payment_id=pid,
                    merchant_transaction_id=f"{mtx}-RETRY0",
                    payu_transaction_id=None,
                    amount=amt,
                    currency="INR",
                    status="FAILED",
                    transaction_time=tx_time - timedelta(seconds=30),
                )
            )
            scenario_counts["multi_attempt_retry"] += 1

        gateways.append(
            GatewayTransactionInput(
                id=gid,
                payment_id=pid,
                merchant_transaction_id=mtx,
                payu_transaction_id=payu_id,
                amount=amt,
                currency="INR",
                status="SUCCESS",
                transaction_time=tx_time,
            )
        )

        # Every 4th matched payment has a delayed T+2 settlement
        is_delayed = i % 4 == 0
        settled_at = tx_time + timedelta(days=2 if is_delayed else 1)
        if is_delayed:
            scenario_counts["delayed_settlement"] += 1

        settlements.append(
            SettlementRecordInput(
                id=sid,
                gateway_transaction_reference=payu_id,
                merchant_reference=ref,
                gross_amount=amt,
                fee_amount=fee,
                tax_amount=tax,
                net_amount=net,
                currency="INR",
                settled_at=settled_at,
            )
        )

        expected_by_key[(pid, gid, sid)] = "MATCHED"
        scenario_counts["matched"] += 1

    # 2. MISMATCHED (alternates between amount mismatch & FAILED payment with SUCCESS gateway)
    for i in range(n_mismatched):
        idx += 1
        pid = _det_uuid(rng)
        gid = _det_uuid(rng)
        amt = next_amount()
        ref = f"ORD-SYN-{seed}-{idx:06d}"
        mtx = f"MTX-SYN-{seed}-{idx:06d}"
        payu_id = f"MIH-SYN-{seed}-{idx:06d}"
        tx_time = base_time + timedelta(minutes=idx)

        if i % 3 == 0:
            # FAILED payment but SUCCESS gateway
            payments.append(
                PaymentInput(
                    id=pid,
                    merchant_reference=ref,
                    amount=amt,
                    currency="INR",
                    status="FAILED",
                )
            )
            gateways.append(
                GatewayTransactionInput(
                    id=gid,
                    payment_id=pid,
                    merchant_transaction_id=mtx,
                    payu_transaction_id=payu_id,
                    amount=amt,
                    currency="INR",
                    status="SUCCESS",
                    transaction_time=tx_time,
                )
            )
            expected_by_key[(pid, gid, None)] = "MISMATCHED"
            scenario_counts["failed_payment_success_gw"] += 1
        else:
            # Amount mismatch between payment/gateway and settlement
            sid = _det_uuid(rng)
            short_amt = amt - Decimal("100.00")
            payments.append(
                PaymentInput(
                    id=pid,
                    merchant_reference=ref,
                    amount=amt,
                    currency="INR",
                    status="SUCCESS",
                )
            )
            gateways.append(
                GatewayTransactionInput(
                    id=gid,
                    payment_id=pid,
                    merchant_transaction_id=mtx,
                    payu_transaction_id=payu_id,
                    amount=amt,
                    currency="INR",
                    status="SUCCESS",
                    transaction_time=tx_time,
                )
            )
            settlements.append(
                SettlementRecordInput(
                    id=sid,
                    gateway_transaction_reference=payu_id,
                    merchant_reference=ref,
                    gross_amount=short_amt,
                    fee_amount=Decimal("0.00"),
                    tax_amount=Decimal("0.00"),
                    net_amount=short_amt,
                    currency="INR",
                    settled_at=tx_time + timedelta(days=1),
                )
            )
            expected_by_key[(pid, gid, sid)] = "MISMATCHED"
            scenario_counts["amount_mismatch"] += 1

    # 3. MISSING_GATEWAY
    for _ in range(n_missing_gw):
        idx += 1
        pid = _det_uuid(rng)
        amt = next_amount()
        payments.append(
            PaymentInput(
                id=pid,
                merchant_reference=f"ORD-SYN-{seed}-{idx:06d}",
                amount=amt,
                currency="INR",
                status="SUCCESS",
            )
        )
        expected_by_key[(pid, None, None)] = "MISSING_GATEWAY"
        scenario_counts["missing_gateway"] += 1

    # 4. MISSING_SETTLEMENT
    for _ in range(n_missing_stl):
        idx += 1
        pid = _det_uuid(rng)
        gid = _det_uuid(rng)
        amt = next_amount()
        ref = f"ORD-SYN-{seed}-{idx:06d}"
        mtx = f"MTX-SYN-{seed}-{idx:06d}"
        payu_id = f"MIH-SYN-{seed}-{idx:06d}"
        tx_time = base_time + timedelta(minutes=idx)

        payments.append(
            PaymentInput(
                id=pid,
                merchant_reference=ref,
                amount=amt,
                currency="INR",
                status="SUCCESS",
            )
        )
        gateways.append(
            GatewayTransactionInput(
                id=gid,
                payment_id=pid,
                merchant_transaction_id=mtx,
                payu_transaction_id=payu_id,
                amount=amt,
                currency="INR",
                status="SUCCESS",
                transaction_time=tx_time,
            )
        )
        expected_by_key[(pid, gid, None)] = "MISSING_SETTLEMENT"
        scenario_counts["missing_settlement"] += 1

    # 5. UNKNOWN_GATEWAY (orphan gateway transaction)
    for _ in range(n_unknown_gw):
        idx += 1
        gid = _det_uuid(rng)
        amt = next_amount()
        tx_time = base_time + timedelta(minutes=idx)
        gateways.append(
            GatewayTransactionInput(
                id=gid,
                payment_id=None,
                merchant_transaction_id=f"MTX-ORPHAN-{seed}-{idx:06d}",
                payu_transaction_id=f"MIH-ORPHAN-{seed}-{idx:06d}",
                amount=amt,
                currency="INR",
                status="SUCCESS",
                transaction_time=tx_time,
            )
        )
        expected_by_key[(None, gid, None)] = "UNKNOWN_GATEWAY"
        scenario_counts["unknown_gateway"] += 1

    # 6. UNKNOWN_SETTLEMENT (unmatched settlement record)
    for _ in range(n_unknown_stl):
        idx += 1
        sid = _det_uuid(rng)
        amt = next_amount()
        tx_time = base_time + timedelta(minutes=idx)
        settlements.append(
            SettlementRecordInput(
                id=sid,
                gateway_transaction_reference=f"MIH-UNKNOWN-{seed}-{idx:06d}",
                merchant_reference=f"ORD-UNKNOWN-{seed}-{idx:06d}",
                gross_amount=amt,
                fee_amount=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                net_amount=amt,
                currency="INR",
                settled_at=tx_time + timedelta(days=1),
            )
        )
        expected_by_key[(None, None, sid)] = "UNKNOWN_SETTLEMENT"
        scenario_counts["unknown_settlement"] += 1

    # 7. DUPLICATE (2 SUCCESS gateway attempts for 1 payment -> 2 DUPLICATE outcomes)
    for _ in range(n_duplicate):
        idx += 1
        pid = _det_uuid(rng)
        gid1 = _det_uuid(rng)
        gid2 = _det_uuid(rng)
        amt = next_amount()
        ref = f"ORD-SYN-{seed}-{idx:06d}"
        mtx = f"MTX-SYN-{seed}-{idx:06d}"
        tx_time = base_time + timedelta(minutes=idx)

        payments.append(
            PaymentInput(
                id=pid,
                merchant_reference=ref,
                amount=amt,
                currency="INR",
                status="SUCCESS",
            )
        )
        gateways.append(
            GatewayTransactionInput(
                id=gid1,
                payment_id=pid,
                merchant_transaction_id=f"{mtx}-A",
                payu_transaction_id=f"MIH-DUPA-{idx}",
                amount=amt,
                currency="INR",
                status="SUCCESS",
                transaction_time=tx_time,
            )
        )
        gateways.append(
            GatewayTransactionInput(
                id=gid2,
                payment_id=pid,
                merchant_transaction_id=f"{mtx}-B",
                payu_transaction_id=f"MIH-DUPB-{idx}",
                amount=amt,
                currency="INR",
                status="SUCCESS",
                transaction_time=tx_time + timedelta(seconds=4),
            )
        )
        expected_by_key[(pid, gid1, None)] = "DUPLICATE"
        expected_by_key[(pid, gid2, None)] = "DUPLICATE"
        scenario_counts["duplicate_gateway"] += 1

    expected_counts = dict(Counter(expected_by_key.values()))

    return GeneratedReconciliationDataset(
        size=size,
        seed=seed,
        inputs=ReconciliationDatasetInputs(
            payments=payments,
            gateway_transactions=gateways,
            settlement_records=settlements,
            refunds=refunds,
        ),
        ground_truth=ReconciliationGroundTruth(
            expected_by_key=expected_by_key,
            expected_counts=expected_counts,
            scenario_counts=dict(scenario_counts),
        ),
    )
