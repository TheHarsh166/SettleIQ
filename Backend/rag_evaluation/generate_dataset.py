"""Generate 3 synthetic payment policy PDFs and a 50-question ground-truth RAG evaluation dataset.

All policies are explicitly labeled SYNTHETIC TEST POLICIES for evaluating SettleIQ's
existing RAG pipeline. This script does NOT upload policies, call Gemini, or run evaluation.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import fitz  # PyMuPDF

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.policy_ingestion_service import (  # noqa: E402
    extract_pages_from_pdf,
    split_pages_into_chunks,
)

EVAL_DIR = BACKEND_ROOT / "rag_evaluation"
POLICIES_DIR = EVAL_DIR / "policies"

POLICIES = [
    {
        "document_id": "SYN-POL-SETTLEMENT-001",
        "filename": "SYNTHETIC_Payment_Settlement_Policy_v1.0.pdf",
        "document_type": "SETTLEMENT",
        "version": "1.0",
        "title": "SettleIQ Synthetic Payment Settlement Policy",
        "pages": [
            (
                "SYNTHETIC TEST POLICY — FOR EVALUATION ONLY (NOT A REAL PROVIDER POLICY)\n"
                "Document ID: SYN-POL-SETTLEMENT-001 | Version: 1.0 | Category: SETTLEMENT\n"
                "Title: SettleIQ Synthetic Payment Settlement Policy\n\n"
                "Section 1.1 Standard Settlement Timelines\n"
                "Captured domestic UPI and domestic card transactions settle on a T+1 business day cycle "
                "when captured before 20:00 IST. Domestic UPI and card captures occurring at or after "
                "20:00 IST roll over to the next business day batch and settle on a T+2 business day cycle. "
                "Domestic netbanking transactions always settle on a T+2 business day cycle regardless of "
                "capture cut-off time. International card transactions settle on a T+5 business day cycle.\n\n"
                "Section 1.2 Business Days and Clearing Holidays\n"
                "A business day is defined as Monday through Friday, excluding national bank clearing "
                "holidays and the second and fourth Saturdays of each month. Transactions captured on "
                "weekends or bank clearing holidays enter the settlement queue on the next valid business day."
            ),
            (
                "SYNTHETIC TEST POLICY — FOR EVALUATION ONLY\n"
                "Document ID: SYN-POL-SETTLEMENT-001 | Version: 1.0 | Page 2\n\n"
                "Section 2.1 Delayed Settlement Thresholds\n"
                "If a T+1 domestic transaction remains unsettled past T+2 business days, the system emits "
                "an automated delay warning. Unsettled transactions exceeding T+3 business days require "
                "Finance Operations review. Any settlement delayed beyond T+5 business days must be "
                "escalated to the Tier-2 Settlement Desk with the settlement batch reference and payment ID.\n\n"
                "Section 2.2 Settlement Status Definitions\n"
                "Settlement records use four statuses: PENDING_CLEARING (awaiting bank batch), "
                "SETTLED (funds credited to merchant bank account), ON_HOLD (payout paused due to KYC "
                "review, risk hold, or negative reserve balance), and FAILED_PAYOUT (bank transfer rejected "
                "due to invalid IFSC or closed account)."
            ),
            (
                "SYNTHETIC TEST POLICY — FOR EVALUATION ONLY\n"
                "Document ID: SYN-POL-SETTLEMENT-001 | Version: 1.0 | Page 3\n\n"
                "Section 3.1 Daily Reconciliation Procedures\n"
                "Daily reconciliation runs execute after the 06:00 IST batch cut-off for the prior "
                "business day. Reconciliation performs a three-way comparison across internal payment "
                "records, gateway capture records, and settlement net amounts. Principal amount tolerance "
                "is INR 0.00. Contracted gateway MDR fee deductions up to 2.25% plus 18% GST are permitted.\n\n"
                "Section 3.2 Unmatched Settlement Handling\n"
                "Settlement records that have no matching internal payment ID or gateway transaction "
                "reference are classified as UNKNOWN_SETTLEMENT, quarantined for audit, and must be "
                "investigated by Finance Operations within 24 hours of detection."
            ),
        ],
    },
    {
        "document_id": "SYN-POL-REFUND-001",
        "filename": "SYNTHETIC_Refund_and_Cancellation_Policy_v1.0.pdf",
        "document_type": "REFUND",
        "version": "1.0",
        "title": "SettleIQ Synthetic Refund and Cancellation Policy",
        "pages": [
            (
                "SYNTHETIC TEST POLICY — FOR EVALUATION ONLY (NOT A REAL PROVIDER POLICY)\n"
                "Document ID: SYN-POL-REFUND-001 | Version: 1.0 | Category: REFUND\n"
                "Title: SettleIQ Synthetic Refund and Cancellation Policy\n\n"
                "Section 1.1 Refund Eligibility\n"
                "Refunds may only be initiated for payments in SUCCESS status. Eligible refund reasons "
                "are: (1) confirmed duplicate gateway capture, (2) pre-dispatch order cancellation, "
                "(3) verified merchant overcharge, and (4) failed service delivery. Refunds are strictly "
                "blocked while an active chargeback dispute is open on the transaction.\n\n"
                "Section 1.2 Cancellation Conditions\n"
                "Orders cancelled prior to shipment dispatch qualify for a 100% full refund. Orders "
                "cancelled after dispatch require merchant return verification within 7 calendar days "
                "before refund approval. Digital goods are non-refundable once delivered unless a "
                "duplicate capture occurred."
            ),
            (
                "SYNTHETIC TEST POLICY — FOR EVALUATION ONLY\n"
                "Document ID: SYN-POL-REFUND-001 | Version: 1.0 | Page 2\n\n"
                "Section 2.1 Refund Processing Timelines\n"
                "Approved refunds must be initiated within 24 hours of approval. After initiation, "
                "UPI refunds settle to the customer account within 1 to 2 business days, netbanking "
                "refunds settle within 3 to 5 business days, and debit or credit card refunds settle "
                "within 5 to 7 business days.\n\n"
                "Section 2.2 Partial Refunds\n"
                "Partial refunds are permitted up to the original captured amount minus any prior "
                "successful refunds. Cumulative successful refunds must never exceed 100% of the original "
                "payment amount. The minimum allowed partial refund amount is INR 1.00."
            ),
            (
                "SYNTHETIC TEST POLICY — FOR EVALUATION ONLY\n"
                "Document ID: SYN-POL-REFUND-001 | Version: 1.0 | Page 3\n\n"
                "Section 3.1 Failed Refunds and Retries\n"
                "If a refund attempt fails at the payment gateway, the system may retry up to 2 times "
                "within 48 hours. If the refund still fails after 2 retries, the case must be escalated "
                "to Payout Operations for manual NEFT bank transfer after verifying customer bank details. "
                "A failed refund does not revert or change the original payment's SUCCESS status."
            ),
        ],
    },
    {
        "document_id": "SYN-POL-EXCEPTION-001",
        "filename": "SYNTHETIC_Transaction_Exception_Policy_v1.0.pdf",
        "document_type": "EXCEPTION",
        "version": "1.0",
        "title": "SettleIQ Synthetic Transaction Exception Policy",
        "pages": [
            (
                "SYNTHETIC TEST POLICY — FOR EVALUATION ONLY (NOT A REAL PROVIDER POLICY)\n"
                "Document ID: SYN-POL-EXCEPTION-001 | Version: 1.0 | Category: EXCEPTION\n"
                "Title: SettleIQ Synthetic Transaction Exception Policy\n\n"
                "Section 1.1 Duplicate Transactions\n"
                "When two or more SUCCESS gateway transactions are linked to the same internal payment ID, "
                "the reconciliation engine flags the excess records as DUPLICATE. Excess duplicate captures "
                "must be refunded within 48 hours of confirmation. SHA-256 fingerprint deduplication "
                "ensures repeated reconciliation runs append occurrences without creating duplicate tickets.\n\n"
                "Section 1.2 Amount Mismatches\n"
                "Any non-zero variance between expected payment amount and gateway or settlement amount "
                "(after deducting successful refunds and contracted fees) is flagged as MISMATCHED. "
                "Mismatches with impact >= INR 50,000.00 are classified as CRITICAL; impact >= INR 10,000.00 "
                "and < INR 50,000.00 are HIGH; impact < INR 10,000.00 are MEDIUM."
            ),
            (
                "SYNTHETIC TEST POLICY — FOR EVALUATION ONLY\n"
                "Document ID: SYN-POL-EXCEPTION-001 | Version: 1.0 | Page 2\n\n"
                "Section 2.1 Failed Transactions with Unexpected Capture\n"
                "If an internal payment is marked FAILED but an associated gateway transaction shows "
                "SUCCESS, the discrepancy is flagged as MISMATCHED and prioritized for review within "
                "24 hours. Operators must either confirm order fulfillment or trigger a full refund.\n\n"
                "Section 2.2 Missing Settlements and Missing Gateway Records\n"
                "An internal SUCCESS payment with no gateway transaction record is flagged as "
                "MISSING_GATEWAY (severity HIGH if amount >= INR 10,000.00, otherwise MEDIUM). "
                "A gateway SUCCESS transaction with no settlement record past T+3 business days is "
                "flagged as MISSING_SETTLEMENT (severity MEDIUM if amount >= INR 10,000.00, otherwise LOW)."
            ),
            (
                "SYNTHETIC TEST POLICY — FOR EVALUATION ONLY\n"
                "Document ID: SYN-POL-EXCEPTION-001 | Version: 1.0 | Page 3\n\n"
                "Section 3.1 Exception Investigation and Escalation\n"
                "The AI investigation assistant operates strictly in read-only mode and cannot modify "
                "payments, refunds, settlement records, or exception statuses. Every completed AI "
                "investigation report enters PENDING human review. SLA resolution targets are: CRITICAL "
                "within 4 business hours (Tier-2 Finance Lead sign-off required), HIGH within 1 business "
                "day, and MEDIUM or LOW within 3 business days."
            ),
        ],
    },
]


def _q(
    qid: str,
    question: str,
    expected_answer: str,
    doc_id: str | None,
    doc_name: str | None,
    pages: list[int],
    section: str | None,
    evidence: str | None,
    category: str,
) -> dict:
    return {
        "question_id": qid,
        "question": question,
        "expected_answer": expected_answer,
        "expected_document_id": doc_id,
        "expected_document_name": doc_name,
        "expected_page_numbers": pages,
        "expected_section": section,
        "expected_evidence": evidence,
        "category": category,
    }


S_ID = "SYN-POL-SETTLEMENT-001"
S_FILE = "SYNTHETIC_Payment_Settlement_Policy_v1.0.pdf"
R_ID = "SYN-POL-REFUND-001"
R_FILE = "SYNTHETIC_Refund_and_Cancellation_Policy_v1.0.pdf"
E_ID = "SYN-POL-EXCEPTION-001"
E_FILE = "SYNTHETIC_Transaction_Exception_Policy_v1.0.pdf"

QUESTIONS: list[dict] = [
    # --- Direct Factual (18: 6 per doc) ---
    _q("Q01", "What is the settlement cycle for domestic UPI transactions captured before 20:00 IST?",
       "T+1 business day cycle.", S_ID, S_FILE, [1], "Section 1.1 Standard Settlement Timelines",
       "Captured domestic UPI and domestic card transactions settle on a T+1 business day cycle when captured before 20:00 IST.", "direct_factual"),
    _q("Q02", "What is the settlement cycle for international card transactions?",
       "T+5 business day cycle.", S_ID, S_FILE, [1], "Section 1.1 Standard Settlement Timelines",
       "International card transactions settle on a T+5 business day cycle.", "direct_factual"),
    _q("Q03", "Which Saturdays are excluded from business days?",
       "The second and fourth Saturdays of each month.", S_ID, S_FILE, [1], "Section 1.2 Business Days and Clearing Holidays",
       "A business day is defined as Monday through Friday, excluding national bank clearing holidays and the second and fourth Saturdays of each month.", "direct_factual"),
    _q("Q04", "What triggers escalation to the Tier-2 Settlement Desk for delayed settlements?",
       "Any settlement delayed beyond T+5 business days must be escalated with the settlement batch reference and payment ID.", S_ID, S_FILE, [2], "Section 2.1 Delayed Settlement Thresholds",
       "Any settlement delayed beyond T+5 business days must be escalated to the Tier-2 Settlement Desk with the settlement batch reference and payment ID.", "direct_factual"),
    _q("Q05", "What are the four settlement record statuses?",
       "PENDING_CLEARING, SETTLED, ON_HOLD, and FAILED_PAYOUT.", S_ID, S_FILE, [2], "Section 2.2 Settlement Status Definitions",
       "Settlement records use four statuses: PENDING_CLEARING, SETTLED, ON_HOLD, and FAILED_PAYOUT.", "direct_factual"),
    _q("Q06", "What is the permitted MDR fee deduction and GST rate during daily reconciliation?",
       "Up to 2.25% MDR plus 18% GST.", S_ID, S_FILE, [3], "Section 3.1 Daily Reconciliation Procedures",
       "Contracted gateway MDR fee deductions up to 2.25% plus 18% GST are permitted.", "direct_factual"),

    _q("Q07", "Which payment status is required to initiate a refund?",
       "SUCCESS status.", R_ID, R_FILE, [1], "Section 1.1 Refund Eligibility",
       "Refunds may only be initiated for payments in SUCCESS status.", "direct_factual"),
    _q("Q08", "What are the four eligible reasons for a refund?",
       "Confirmed duplicate gateway capture, pre-dispatch order cancellation, verified merchant overcharge, and failed service delivery.", R_ID, R_FILE, [1], "Section 1.1 Refund Eligibility",
       "Eligible refund reasons are: (1) confirmed duplicate gateway capture, (2) pre-dispatch order cancellation, (3) verified merchant overcharge, and (4) failed service delivery.", "direct_factual"),
    _q("Q09", "How many calendar days are allowed for merchant return verification on post-dispatch cancellations?",
       "7 calendar days.", R_ID, R_FILE, [1], "Section 1.2 Cancellation Conditions",
       "Orders cancelled after dispatch require merchant return verification within 7 calendar days before refund approval.", "direct_factual"),
    _q("Q10", "How long do UPI refunds take to settle after initiation?",
       "1 to 2 business days.", R_ID, R_FILE, [2], "Section 2.1 Refund Processing Timelines",
       "UPI refunds settle to the customer account within 1 to 2 business days", "direct_factual"),
    _q("Q11", "What is the minimum allowed partial refund amount?",
       "INR 1.00.", R_ID, R_FILE, [2], "Section 2.2 Partial Refunds",
       "The minimum allowed partial refund amount is INR 1.00.", "direct_factual"),
    _q("Q12", "How many automatic retries are allowed for a failed refund at the gateway?",
       "Up to 2 retries within 48 hours.", R_ID, R_FILE, [3], "Section 3.1 Failed Refunds and Retries",
       "If a refund attempt fails at the payment gateway, the system may retry up to 2 times within 48 hours.", "direct_factual"),

    _q("Q13", "Within how many hours must excess duplicate captures be refunded after confirmation?",
       "Within 48 hours of confirmation.", E_ID, E_FILE, [1], "Section 1.1 Duplicate Transactions",
       "Excess duplicate captures must be refunded within 48 hours of confirmation.", "direct_factual"),
    _q("Q14", "What mechanism prevents duplicate exception tickets across repeated reconciliation runs?",
       "SHA-256 fingerprint deduplication.", E_ID, E_FILE, [1], "Section 1.1 Duplicate Transactions",
       "SHA-256 fingerprint deduplication ensures repeated reconciliation runs append occurrences without creating duplicate tickets.", "direct_factual"),
    _q("Q15", "What impact amount classifies an amount mismatch as CRITICAL?",
       "Impact >= INR 50,000.00.", E_ID, E_FILE, [1], "Section 1.2 Amount Mismatches",
       "Mismatches with impact >= INR 50,000.00 are classified as CRITICAL", "direct_factual"),
    _q("Q16", "What is the review SLA for a FAILED internal payment that has a SUCCESS gateway transaction?",
       "Within 24 hours.", E_ID, E_FILE, [2], "Section 2.1 Failed Transactions with Unexpected Capture",
       "the discrepancy is flagged as MISMATCHED and prioritized for review within 24 hours.", "direct_factual"),
    _q("Q17", "Can the AI investigation assistant modify payment or exception statuses?",
       "No, it operates strictly in read-only mode.", E_ID, E_FILE, [3], "Section 3.1 Exception Investigation and Escalation",
       "The AI investigation assistant operates strictly in read-only mode and cannot modify payments, refunds, settlement records, or exception statuses.", "direct_factual"),
    _q("Q18", "What is the SLA resolution target for CRITICAL exceptions?",
       "Within 4 business hours, requiring Tier-2 Finance Lead sign-off.", E_ID, E_FILE, [3], "Section 3.1 Exception Investigation and Escalation",
       "CRITICAL within 4 business hours (Tier-2 Finance Lead sign-off required)", "direct_factual"),

    # --- Multi-Condition Questions (10) ---
    _q("Q19", "When does a domestic card transaction captured at 20:30 IST on a Tuesday settle?",
       "It rolls over to the next business day batch and settles on a T+2 business day cycle.", S_ID, S_FILE, [1], "Section 1.1 Standard Settlement Timelines",
       "Domestic UPI and card captures occurring at or after 20:00 IST roll over to the next business day batch and settle on a T+2 business day cycle.", "multi_condition"),
    _q("Q20", "Does a domestic netbanking payment captured before 20:00 IST settle on T+1 or T+2?",
       "T+2 business days, because netbanking always settles on T+2 regardless of cut-off time.", S_ID, S_FILE, [1], "Section 1.1 Standard Settlement Timelines",
       "Domestic netbanking transactions always settle on a T+2 business day cycle regardless of capture cut-off time.", "multi_condition"),
    _q("Q21", "What causes a settlement record to enter ON_HOLD status versus FAILED_PAYOUT?",
       "ON_HOLD is caused by KYC review, risk hold, or negative reserve balance; FAILED_PAYOUT is when bank transfer is rejected due to invalid IFSC or closed account.", S_ID, S_FILE, [2], "Section 2.2 Settlement Status Definitions",
       "ON_HOLD (payout paused due to KYC review, risk hold, or negative reserve balance), and FAILED_PAYOUT (bank transfer rejected due to invalid IFSC or closed account).", "multi_condition"),
    _q("Q22", "If a payment is in SUCCESS status but has an open chargeback dispute, can a refund be initiated?",
       "No, refunds are strictly blocked while an active chargeback dispute is open.", R_ID, R_FILE, [1], "Section 1.1 Refund Eligibility",
       "Refunds are strictly blocked while an active chargeback dispute is open on the transaction.", "multi_condition"),
    _q("Q23", "When are digital goods eligible for a refund after delivery?",
       "Only if a duplicate capture occurred; otherwise digital goods are non-refundable once delivered.", R_ID, R_FILE, [1], "Section 1.2 Cancellation Conditions",
       "Digital goods are non-refundable once delivered unless a duplicate capture occurred.", "multi_condition"),
    _q("Q24", "If a INR 1,000.00 payment already had a INR 400.00 successful refund, what is the maximum additional partial refund allowed?",
       "INR 600.00 (up to original captured amount minus prior successful refunds, never exceeding 100%).", R_ID, R_FILE, [2], "Section 2.2 Partial Refunds",
       "Partial refunds are permitted up to the original captured amount minus any prior successful refunds. Cumulative successful refunds must never exceed 100% of the original payment amount.", "multi_condition"),
    _q("Q25", "What happens to the original payment's status if a refund fails after 2 retries?",
       "The original payment's SUCCESS status does not revert or change, and the case is escalated to Payout Operations for manual NEFT.", R_ID, R_FILE, [3], "Section 3.1 Failed Refunds and Retries",
       "A failed refund does not revert or change the original payment's SUCCESS status.", "multi_condition"),
    _q("Q26", "What severity is assigned to a MISMATCHED exception with an impact of INR 25,000.00?",
       "HIGH (impact >= INR 10,000.00 and < INR 50,000.00).", E_ID, E_FILE, [1], "Section 1.2 Amount Mismatches",
       "impact >= INR 10,000.00 and < INR 50,000.00 are HIGH", "multi_condition"),
    _q("Q27", "Compare the severity rules for MISSING_GATEWAY versus MISSING_SETTLEMENT for a INR 5,000.00 payment.",
       "MISSING_GATEWAY is MEDIUM (below INR 10,000.00), while MISSING_SETTLEMENT is LOW (below INR 10,000.00).", E_ID, E_FILE, [2], "Section 2.2 Missing Settlements and Missing Gateway Records",
       "MISSING_GATEWAY (severity HIGH if amount >= INR 10,000.00, otherwise MEDIUM)... MISSING_SETTLEMENT (severity MEDIUM if amount >= INR 10,000.00, otherwise LOW).", "multi_condition"),
    _q("Q28", "If an internal payment is FAILED but the gateway captured SUCCESS, what two resolution options are permitted?",
       "Operators must either confirm order fulfillment or trigger a full refund.", E_ID, E_FILE, [2], "Section 2.1 Failed Transactions with Unexpected Capture",
       "Operators must either confirm order fulfillment or trigger a full refund.", "multi_condition"),

    # --- Paraphrased Questions (8) ---
    _q("Q29", "What happens to payments made on Sunday or a bank holiday?",
       "They wait in queue and enter settlement processing on the next valid business day.", S_ID, S_FILE, [1], "Section 1.2 Business Days and Clearing Holidays",
       "Transactions captured on weekends or bank clearing holidays enter the settlement queue on the next valid business day.", "paraphrased"),
    _q("Q30", "At what time does the daily reconciliation job run and what is the allowed principal discrepancy?",
       "It runs after the 06:00 IST cut-off with INR 0.00 principal tolerance.", S_ID, S_FILE, [3], "Section 3.1 Daily Reconciliation Procedures",
       "Daily reconciliation runs execute after the 06:00 IST batch cut-off for the prior business day... Principal amount tolerance is INR 0.00.", "paraphrased"),
    _q("Q31", "How quickly must Finance Ops investigate an unknown settlement with no internal payment?",
       "Within 24 hours of detection.", S_ID, S_FILE, [3], "Section 3.2 Unmatched Settlement Handling",
       "classified as UNKNOWN_SETTLEMENT, quarantined for audit, and must be investigated by Finance Operations within 24 hours of detection.", "paraphrased"),
    _q("Q32", "Once a refund is approved, how soon must it be triggered and how long do card refunds take?",
       "Initiated within 24 hours of approval; card refunds take 5 to 7 business days to settle.", R_ID, R_FILE, [2], "Section 2.1 Refund Processing Timelines",
       "Approved refunds must be initiated within 24 hours of approval... debit or credit card refunds settle within 5 to 7 business days.", "paraphrased"),
    _q("Q33", "What should operations do when gateway refund retries are exhausted?",
       "Escalate to Payout Operations for a manual NEFT bank transfer after verifying customer bank details.", R_ID, R_FILE, [3], "Section 3.1 Failed Refunds and Retries",
       "the case must be escalated to Payout Operations for manual NEFT bank transfer after verifying customer bank details.", "paraphrased"),
    _q("Q34", "How does SettleIQ detect double-charged payments?",
       "When two or more SUCCESS gateway transactions are linked to the same internal payment ID, excess records are flagged as DUPLICATE.", E_ID, E_FILE, [1], "Section 1.1 Duplicate Transactions",
       "When two or more SUCCESS gateway transactions are linked to the same internal payment ID, the reconciliation engine flags the excess records as DUPLICATE.", "paraphrased"),
    _q("Q35", "What review state do AI-generated investigation reports start in?",
       "PENDING human review.", E_ID, E_FILE, [3], "Section 3.1 Exception Investigation and Escalation",
       "Every completed AI investigation report enters PENDING human review.", "paraphrased"),
    _q("Q36", "How long do netbanking refunds take to reach the customer after initiation?",
       "3 to 5 business days.", R_ID, R_FILE, [2], "Section 2.1 Refund Processing Timelines",
       "netbanking refunds settle within 3 to 5 business days", "paraphrased"),

    # --- Multi-Section Questions (6) ---
    _q("Q37", "Explain the escalation progression when a T+1 domestic settlement is delayed at T+2, T+3, and past T+5.",
       "Past T+2 triggers an automated warning; past T+3 requires Finance Ops review; past T+5 escalates to Tier-2 Settlement Desk with batch reference and payment ID.", S_ID, S_FILE, [1, 2], "Section 1.1 & Section 2.1",
       "settled on a T+1 business day cycle... past T+2 business days, the system emits an automated delay warning... exceeding T+3 business days require Finance Operations review... beyond T+5 business days must be escalated to the Tier-2 Settlement Desk", "multi_section"),
    _q("Q38", "How does SettleIQ handle a settlement record that has no matching internal payment during daily reconciliation?",
       "Three-way reconciliation detects no internal match, classifies it as UNKNOWN_SETTLEMENT, quarantines it for audit, and requires Finance Ops investigation within 24 hours.", S_ID, S_FILE, [3], "Section 3.1 & Section 3.2",
       "Reconciliation performs a three-way comparison... Settlement records that have no matching internal payment ID or gateway transaction reference are classified as UNKNOWN_SETTLEMENT, quarantined for audit, and must be investigated by Finance Operations within 24 hours", "multi_section"),
    _q("Q39", "For a pre-dispatch order cancellation paid by UPI, what refund percentage applies and how long does settlement take?",
       "100% full refund, initiated within 24 hours of approval, settling in 1 to 2 business days.", R_ID, R_FILE, [1, 2], "Section 1.2 & Section 2.1",
       "Orders cancelled prior to shipment dispatch qualify for a 100% full refund... Approved refunds must be initiated within 24 hours of approval. After initiation, UPI refunds settle to the customer account within 1 to 2 business days", "multi_section"),
    _q("Q40", "If a refund for a duplicate capture fails twice at the gateway, what are the next steps and payment status impact?",
       "Escalate to Payout Ops for manual NEFT after verifying customer bank details; the original payment's SUCCESS status does not change.", R_ID, R_FILE, [1, 3], "Section 1.1 & Section 3.1",
       "confirmed duplicate gateway capture... If the refund still fails after 2 retries, the case must be escalated to Payout Operations for manual NEFT bank transfer... A failed refund does not revert or change the original payment's SUCCESS status.", "multi_section"),
    _q("Q41", "What is the severity and SLA resolution target for a INR 60,000.00 amount mismatch?",
       "CRITICAL severity (>= INR 50,000.00) with a 4 business hour resolution SLA and Tier-2 Finance Lead sign-off.", E_ID, E_FILE, [1, 3], "Section 1.2 & Section 3.1",
       "impact >= INR 50,000.00 are classified as CRITICAL... CRITICAL within 4 business hours (Tier-2 Finance Lead sign-off required)", "multi_section"),
    _q("Q42", "What is the severity and SLA target for a MISSING_SETTLEMENT exception of INR 15,000.00?",
       "MEDIUM severity (>= INR 10,000.00) with an SLA resolution target of 3 business days.", E_ID, E_FILE, [2, 3], "Section 2.2 & Section 3.1",
       "MISSING_SETTLEMENT (severity MEDIUM if amount >= INR 10,000.00, otherwise LOW)... MEDIUM or LOW within 3 business days.", "multi_section"),

    # --- Insufficient-Information Questions (8) ---
    _q("Q43", "What is SettleIQ's settlement timeline for cryptocurrency or stablecoin payouts?",
       "Insufficient information: the policies do not cover cryptocurrency or stablecoin payouts.", None, None, [], None, None, "insufficient_information"),
    _q("Q44", "What fee does SettleIQ charge merchants for chargeback arbitration?",
       "Insufficient information: chargeback arbitration fees are not defined in the policies.", None, None, [], None, None, "insufficient_information"),
    _q("Q45", "What is the foreign exchange markup percentage for EUR and USD wire transfers?",
       "Insufficient information: FX markup rates for EUR/USD wire transfers are not covered.", None, None, [], None, None, "insufficient_information"),
    _q("Q46", "What are the customer support phone helpline hours on Sundays?",
       "Insufficient information: customer support phone hours are not mentioned in the policies.", None, None, [], None, None, "insufficient_information"),
    _q("Q47", "What is the settlement SLA for Apple Pay and Samsung Pay wallets?",
       "Insufficient information: Apple Pay and Samsung Pay are not mentioned in the policies.", None, None, [], None, None, "insufficient_information"),
    _q("Q48", "What is the minimum merchant payout threshold in INR before a settlement batch is released?",
       "Insufficient information: minimum merchant payout threshold is not specified in the policies.", None, None, [], None, None, "insufficient_information"),
    _q("Q49", "What TDS tax withholding percentage is deducted from merchant settlements?",
       "Insufficient information: TDS withholding percentages are not covered in the policies.", None, None, [], None, None, "insufficient_information"),
    _q("Q50", "How many years are archived reconciliation logs retained under GDPR?",
       "Insufficient information: GDPR log retention periods are not defined in the policies.", None, None, [], None, None, "insufficient_information"),
]


def build_pdf(pages: list[str], out_path: Path) -> None:
    doc = fitz.open()
    for page_text in pages:
        page = doc.new_page(width=595, height=842)  # A4
        rect = fitz.Rect(50, 50, 545, 792)
        page.insert_textbox(rect, page_text, fontsize=11, fontname="helv", lineheight=1.35)
    doc.save(str(out_path))
    doc.close()


def main() -> None:
    POLICIES_DIR.mkdir(parents=True, exist_ok=True)

    for pol in POLICIES:
        pdf_path = POLICIES_DIR / pol["filename"]
        build_pdf(pol["pages"], pdf_path)

        # Verify compatibility with production ingestion functions
        pdf_bytes = pdf_path.read_bytes()
        page_count, extracted = extract_pages_from_pdf(pdf_bytes)
        chunks = split_pages_into_chunks(extracted)
        print(
            f"Generated {pol['filename']} ({len(pdf_bytes)} bytes, "
            f"{page_count} pages, {len(chunks)} chunks)"
        )

    dataset_payload = {
        "version": "1.0",
        "description": "50-question ground-truth RAG evaluation dataset derived exclusively from 3 synthetic SettleIQ test policies.",
        "policies": [
            {
                "document_id": p["document_id"],
                "filename": p["filename"],
                "document_type": p["document_type"],
                "version": p["version"],
                "page_count": len(p["pages"]),
            }
            for p in POLICIES
        ],
        "questions": QUESTIONS,
    }
    json_path = EVAL_DIR / "dataset.json"
    json_path.write_text(json.dumps(dataset_payload, indent=2), encoding="utf-8")

    csv_path = EVAL_DIR / "dataset.csv"
    fieldnames = [
        "question_id",
        "category",
        "question",
        "expected_answer",
        "expected_document_id",
        "expected_document_name",
        "expected_page_numbers",
        "expected_section",
        "expected_evidence",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for q in QUESTIONS:
            row = dict(q)
            row["expected_page_numbers"] = ",".join(str(p) for p in q["expected_page_numbers"])
            writer.writerow(row)

    print(f"Saved {len(QUESTIONS)} questions to {json_path} and {csv_path}")


if __name__ == "__main__":
    main()
