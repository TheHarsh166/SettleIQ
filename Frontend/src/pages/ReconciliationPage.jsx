import { useCallback, useEffect, useMemo, useState } from "react";
import {
  fetchReconciliationPageData,
  triggerReconciliationRun,
} from "../api/client.js";

const DEMO_RUNS = [
  {
    id: "RUN-2026-1220-01",
    datetime: "Dec 20, 2026 · 06:00 IST",
    processed: "10,248",
    matched: "9,912",
    exceptions: "120",
    duration: "14.2s",
    status: "Completed",
  },
  {
    id: "RUN-2026-1219-02",
    datetime: "Dec 19, 2026 · 18:00 IST",
    processed: "9,840",
    matched: "9,510",
    exceptions: "98",
    duration: "12.8s",
    status: "Partial Data",
  },
  {
    id: "RUN-2026-1219-01",
    datetime: "Dec 19, 2026 · 06:00 IST",
    processed: "9,612",
    matched: "9,388",
    exceptions: "84",
    duration: "11.5s",
    status: "Completed",
  },
  {
    id: "RUN-2026-1218-02",
    datetime: "Dec 18, 2026 · 21:15 IST",
    processed: "4,120",
    matched: "—",
    exceptions: "—",
    duration: "03.1s",
    status: "Failed",
  },
  {
    id: "RUN-2026-1218-01",
    datetime: "Dec 18, 2026 · 06:00 IST",
    processed: "9,105",
    matched: "8,890",
    exceptions: "79",
    duration: "10.9s",
    status: "Running",
  },
];

const DEMO_RESULTS = [
  {
    ref: "ORD-2026-90412",
    txId: "payu_9948210472",
    runId: "RUN-2026-1220-01",
    dateGroup: "today",
    internalAmt: "₹48,500.00",
    gatewayAmt: "₹48,500.00",
    settlementAmt: "₹48,500.00",
    result: "Matched",
    discrepancy: "None",
    variance: "INR · ₹0.00",
    intStatus: "Captured",
    intTime: "Dec 20, 2026 · 05:42 IST",
    gwId: "403993715532018412",
    gwStatus: "Captured",
    gwTime: "Dec 20, 2026 · 05:42 IST",
    stlId: "UTR-63550192841",
    stlStatus: "Settled",
    stlTime: "Dec 20, 2026 · 05:50 IST",
    reason:
      "Internal order amount, PayU capture amount, and Settlement CSV payout match to the paisa with identical transaction references.",
    evidence: [
      "Order reference ORD-2026-90412 matched across all 3 sources",
      "PayU mihpayid 403993715532018412 verified",
      "Batch CSV checksum verified in RUN-2026-1220-01",
    ],
  },
  {
    ref: "ORD-2026-90409",
    txId: "payu_9948210389",
    runId: "RUN-2026-1220-01",
    dateGroup: "today",
    internalAmt: "₹12,999.00",
    gatewayAmt: "₹12,999.00",
    settlementAmt: "₹12,739.02",
    result: "Amount Mismatch",
    discrepancy: "Fee Variance",
    variance: "INR · -₹259.98",
    intStatus: "Captured",
    intTime: "Dec 20, 2026 · 05:18 IST",
    gwId: "403993715532018390",
    gwStatus: "Captured",
    gwTime: "Dec 20, 2026 · 05:18 IST",
    stlId: "UTR-63550192775",
    stlStatus: "Settled (Net)",
    stlTime: "Dec 20, 2026 · 05:30 IST",
    reason:
      "Settlement CSV payout is ₹259.98 lower than the PayU capture amount due to an unrecorded 2.0% MDR and GST deduction in the settlement file.",
    evidence: [
      "Internal & PayU agree at ₹12,999.00",
      "Settlement CSV row #418 reflects ₹12,739.02 net credit",
      "Flagged for fee schedule check under Policy §4.2",
    ],
  },
  {
    ref: "ORD-2026-90398",
    txId: "payu_9948209941",
    runId: "RUN-2026-1220-01",
    dateGroup: "7d",
    internalAmt: "₹1,48,200.00",
    gatewayAmt: "—",
    settlementAmt: "—",
    result: "Missing Gateway",
    discrepancy: "Gateway Timeout",
    variance: "INR · -₹1,48,200.00",
    intStatus: "Pending",
    intTime: "Dec 19, 2026 · 19:24 IST",
    gwId: "Not found",
    gwStatus: "Missing",
    gwTime: "—",
    stlId: "Not found",
    stlStatus: "Missing",
    stlTime: "—",
    reason:
      "Internal payment record was created, but no matching PayU gateway transaction was returned within the webhook timeout window.",
    evidence: [
      "Internal order ORD-2026-90398 logged at 19:24 IST",
      "No PayU mihpayid found in Test Mode feed",
      "No settlement entry present in Dec 20 CSV batch",
    ],
  },
  {
    ref: "ORD-2026-90381",
    txId: "payu_9948209710",
    runId: "RUN-2026-1219-02",
    dateGroup: "7d",
    internalAmt: "₹7,850.00",
    gatewayAmt: "₹7,850.00",
    settlementAmt: "—",
    result: "Missing Settlement",
    discrepancy: "T+1 Settlement Lag",
    variance: "INR · -₹7,850.00",
    intStatus: "Captured",
    intTime: "Dec 19, 2026 · 16:05 IST",
    gwId: "403993715532017904",
    gwStatus: "Captured",
    gwTime: "Dec 19, 2026 · 16:05 IST",
    stlId: "Not found",
    stlStatus: "Awaiting CSV",
    stlTime: "—",
    reason:
      "Payment is captured in both Internal Ledger and PayU Gateway, but does not appear in the Dec 20 Settlement CSV batch.",
    evidence: [
      "Captured in PayU at Dec 19 · 16:05 IST",
      "Excluded from Dec 20 05:30 IST CSV import",
      "Expected in next T+1 settlement batch",
    ],
  },
  {
    ref: "ORD-2026-90364",
    txId: "payu_9948209402",
    runId: "RUN-2026-1219-02",
    dateGroup: "7d",
    internalAmt: "—",
    gatewayAmt: "₹24,500.00",
    settlementAmt: "₹24,500.00",
    result: "Unknown Gateway",
    discrepancy: "Orphaned Record",
    variance: "INR · +₹24,500.00",
    intStatus: "Not found",
    intTime: "—",
    gwId: "403993715532017611",
    gwStatus: "Captured",
    gwTime: "Dec 18, 2026 · 14:11 IST",
    stlId: "UTR-63550191102",
    stlStatus: "Settled",
    stlTime: "Dec 19, 2026 · 05:30 IST",
    reason:
      "PayU gateway and Settlement CSV both show a ₹24,500.00 capture, but no corresponding internal payment order exists in SettleIQ.",
    evidence: [
      "PayU mihpayid 403993715532017611 present in gateway feed",
      "Settled via UTR-63550191102",
      "Internal order lookup returned 0 matches",
    ],
  },
  {
    ref: "ORD-2026-90312",
    txId: "payu_9948208815",
    runId: "RUN-2026-1219-01",
    dateGroup: "7d",
    internalAmt: "₹64,500.00",
    gatewayAmt: "₹1,29,000.00",
    settlementAmt: "₹1,29,000.00",
    result: "Duplicate Transaction",
    discrepancy: "Duplicate Capture",
    variance: "INR · +₹64,500.00",
    intStatus: "Captured (1x)",
    intTime: "Dec 16, 2026 · 11:30 IST",
    gwId: "403993715532016220 (x2)",
    gwStatus: "Captured (2x)",
    gwTime: "Dec 16, 2026 · 11:30 IST",
    stlId: "UTR-63550188410",
    stlStatus: "Settled (2x)",
    stlTime: "Dec 17, 2026 · 05:30 IST",
    reason:
      "PayU processed two identical ₹64,500.00 captures for the same merchant order reference within 4 seconds.",
    evidence: [
      "Internal order records single ₹64,500.00 charge",
      "Two PayU captures detected for ORD-2026-90312",
      "Requires refund initiation for second capture",
    ],
  },
];

function formatNum(n) {
  return Number(n || 0).toLocaleString("en-IN");
}

function formatInr(val) {
  if (val === null || val === undefined) return "—";
  return "₹" + Number(val).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatTimestamp(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return (
    d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) +
    " · " +
    d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: false }) +
    " IST"
  );
}

function mapApiRunStatus(status) {
  const s = (status || "").toUpperCase();
  if (s === "COMPLETED") return "Completed";
  if (s === "RUNNING") return "Running";
  if (s === "FAILED") return "Failed";
  return "Partial Data";
}

function mapApiResultCategory(resultStatus) {
  const map = {
    MATCHED: "Matched",
    MISMATCHED: "Amount Mismatch",
    MISSING_GATEWAY: "Missing Gateway",
    MISSING_SETTLEMENT: "Missing Settlement",
    UNKNOWN_GATEWAY: "Unknown Gateway",
    UNKNOWN_SETTLEMENT: "Unknown Settlement",
    DUPLICATE: "Duplicate Transaction",
  };
  return map[(resultStatus || "").toUpperCase()] || "Amount Mismatch";
}

function mapDiscrepancyLabel(resultStatus) {
  const map = {
    MATCHED: "None",
    MISMATCHED: "Fee Variance",
    MISSING_GATEWAY: "Gateway Timeout",
    MISSING_SETTLEMENT: "T+1 Settlement Lag",
    UNKNOWN_GATEWAY: "Orphaned Record",
    UNKNOWN_SETTLEMENT: "Orphaned Record",
    DUPLICATE: "Duplicate Capture",
  };
  return map[(resultStatus || "").toUpperCase()] || "Variance";
}

function RunStatusBadge({ status }) {
  const map = {
    Completed: { bg: "bg-success-tint text-success", dot: "bg-success" },
    Running: { bg: "bg-teal-tint text-teal-accent", dot: "bg-teal-accent" },
    "Partial Data": { bg: "bg-warning-tint text-warning", dot: "bg-warning" },
    Failed: { bg: "bg-danger-tint text-danger", dot: "bg-danger" },
  };
  const s = map[status] || { bg: "bg-neutral-tint text-neutral-ink", dot: "bg-neutral-ink" };
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-mono text-[11px] font-medium ${s.bg}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${s.dot}`} />
      {status}
    </span>
  );
}

function ResultBadge({ result }) {
  const map = {
    Matched: { bg: "bg-success-tint text-success", dot: "bg-success" },
    "Delayed Settlement": { bg: "bg-teal-tint text-teal-accent", dot: "bg-teal-accent" },
    "Amount Mismatch": { bg: "bg-danger-tint text-danger", dot: "bg-danger" },
    "Duplicate Transaction": { bg: "bg-danger-tint text-danger", dot: "bg-danger" },
    "Missing Gateway": { bg: "bg-warning-tint text-warning", dot: "bg-warning" },
    "Missing Settlement": { bg: "bg-warning-tint text-warning", dot: "bg-warning" },
    "Unknown Gateway": { bg: "bg-neutral-tint text-neutral-ink", dot: "bg-neutral-ink" },
    "Unknown Settlement": { bg: "bg-neutral-tint text-neutral-ink", dot: "bg-neutral-ink" },
  };
  const s = map[result] || { bg: "bg-neutral-tint text-neutral-ink", dot: "bg-neutral-ink" };
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-mono text-[11px] font-medium whitespace-nowrap ${s.bg}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${s.dot}`} />
      {result}
    </span>
  );
}

export default function ReconciliationPage({ onOpenMenu }) {
  const [connected, setConnected] = useState(false);
  const [apiData, setApiData] = useState({
    overview: null,
    runs: [],
    results: [],
    payments: [],
    gatewayTransactions: [],
  });

  const [headerDateRange, setHeaderDateRange] = useState("Nov 21 – Dec 20, 2026");
  const [searchQuery, setSearchQuery] = useState("");
  const [resultFilter, setResultFilter] = useState("all");
  const [discrepancyFilter, setDiscrepancyFilter] = useState("all");
  const [dateFilter, setDateFilter] = useState("all");
  const [runFilter, setRunFilter] = useState("all");
  const [currentPage, setCurrentPage] = useState(1);

  const [selectedResult, setSelectedResult] = useState(null);
  const [runModalStep, setRunModalStep] = useState(null); // null | "confirm" | "running" | "complete"
  const [lastTriggeredRun, setLastTriggeredRun] = useState(null);
  const [runError, setRunError] = useState("");
  const [modalDateRange, setModalDateRange] = useState("Nov 21 – Dec 20, 2026");

  const pageSize = 6;

  const loadReconciliation = useCallback(async (targetRunId = null) => {
    const res = await fetchReconciliationPageData(targetRunId);
    setConnected(res.connected);
    if (res.connected) {
      setApiData({
        overview: res.overview,
        runs: res.runs,
        results: res.results,
        payments: res.payments,
        gatewayTransactions: res.gatewayTransactions,
      });
    }
  }, []);

  useEffect(() => {
    loadReconciliation();
  }, [loadReconciliation]);

  const kpis = useMemo(() => {
    if (!connected || !apiData.overview) {
      return {
        processed: 10248,
        matched: 9912,
        matchRate: "96.7%",
        unmatched: 216,
        unmatchedPct: "2.1%",
        exceptions: 120,
        exceptionsPct: "1.2%",
        paymentsAvailable: 10248,
        gatewayAvailable: 10194,
        settlementAvailable: 9988,
        missingGateway: 54,
        missingSettlement: 190,
      };
    }
    const r = apiData.overview.reconciliation;
    const e = apiData.overview.exceptions;
    const processed = r.total_records_processed || 0;
    const matched = r.matched_records || 0;
    const unmatched = Math.max(0, processed - matched);
    const exceptions = e.total_exceptions || 0;
    const pct = (n) => (processed > 0 ? ((n / processed) * 100).toFixed(1) + "%" : "0.0%");

    return {
      processed,
      matched,
      matchRate: pct(matched),
      unmatched,
      unmatchedPct: pct(unmatched),
      exceptions,
      exceptionsPct: pct(exceptions),
      paymentsAvailable: apiData.payments.length || processed,
      gatewayAvailable: apiData.gatewayTransactions.length || Math.max(0, processed - (r.missing_gateway_records || 0)),
      settlementAvailable: Math.max(0, processed - (r.missing_settlement_records || 0)),
      missingGateway: r.missing_gateway_records || 0,
      missingSettlement: r.missing_settlement_records || 0,
    };
  }, [connected, apiData]);

  const runsRows = useMemo(() => {
    if (!connected) return DEMO_RUNS;
    return apiData.runs.slice(0, 5).map((r) => {
      let duration = "—";
      if (r.started_at && r.completed_at) {
        const secs = Math.max(0, (new Date(r.completed_at) - new Date(r.started_at)) / 1000);
        duration = `${secs.toFixed(1)}s`;
      }
      return {
        rawId: r.id,
        id: `RUN-${String(r.id).slice(0, 8).toUpperCase()}`,
        datetime: formatTimestamp(r.started_at),
        processed: r.status === "FAILED" ? "—" : formatNum(r.total_results),
        matched: r.status === "FAILED" ? "—" : formatNum(r.matched_count),
        exceptions: r.status === "FAILED" ? "—" : formatNum(r.exception_count),
        duration,
        status: mapApiRunStatus(r.status),
      };
    });
  }, [connected, apiData.runs]);

  const resultsRows = useMemo(() => {
    if (!connected) return DEMO_RESULTS;
    const paymentById = Object.fromEntries((apiData.payments || []).map((p) => [p.id, p]));
    const txnById = Object.fromEntries((apiData.gatewayTransactions || []).map((t) => [t.id, t]));

    return (apiData.results || []).map((res) => {
      const payment = res.payment_id ? paymentById[res.payment_id] : null;
      const txn = res.gateway_transaction_id ? txnById[res.gateway_transaction_id] : null;
      const category = mapApiResultCategory(res.result_status);
      const discrepancy = mapDiscrepancyLabel(res.result_status);
      const runLabel = `RUN-${String(res.run_id).slice(0, 8).toUpperCase()}`;
      const ev = res.evidence || {};
      const exp = res.expected_amount !== null ? Number(res.expected_amount) : null;
      const act = res.actual_amount !== null ? Number(res.actual_amount) : null;
      const diff = exp !== null && act !== null ? act - exp : null;

      return {
        ref: payment?.merchant_reference || txn?.merchant_transaction_id || String(res.id).slice(0, 12),
        txId: res.payment_id ? `pay_${String(res.payment_id).slice(0, 8)}` : String(res.id).slice(0, 10),
        runId: runLabel,
        dateGroup: "today",
        internalAmt: payment ? formatInr(payment.amount) : formatInr(exp),
        gatewayAmt: txn ? formatInr(txn.amount) : "—",
        settlementAmt: formatInr(act),
        result: category,
        discrepancy,
        variance: diff !== null ? `INR · ${diff >= 0 ? "+" : "-"}${formatInr(Math.abs(diff))}` : "INR · —",
        intStatus: payment?.status || "N/A",
        intTime: formatTimestamp(payment?.created_at),
        gwId: txn?.payu_transaction_id || txn?.merchant_transaction_id || "Not found",
        gwStatus: txn?.status || "Missing",
        gwTime: formatTimestamp(txn?.transaction_time),
        stlId: res.settlement_record_id ? `STL-${String(res.settlement_record_id).slice(0, 8)}` : "Not found",
        stlStatus: res.settlement_record_id ? "Settled" : "Missing",
        stlTime: formatTimestamp(res.created_at),
        reason: ev.reason || ev.message || `Classified as ${category} during reconciliation run ${runLabel}.`,
        evidence: Object.entries(ev).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`),
      };
    });
  }, [connected, apiData]);

  const hasActiveFilters =
    Boolean(searchQuery.trim()) ||
    resultFilter !== "all" ||
    discrepancyFilter !== "all" ||
    dateFilter !== "all" ||
    runFilter !== "all";

  const filteredResults = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return resultsRows.filter((item) => {
      if (q && !item.ref.toLowerCase().includes(q) && !item.txId.toLowerCase().includes(q)) return false;
      if (resultFilter !== "all" && item.result !== resultFilter) return false;
      if (discrepancyFilter !== "all" && item.discrepancy !== discrepancyFilter) return false;
      if (dateFilter === "today" && item.dateGroup !== "today") return false;
      if (dateFilter === "7d" && item.dateGroup === "all") return false;
      if (runFilter !== "all" && item.runId !== runFilter) return false;
      return true;
    });
  }, [resultsRows, searchQuery, resultFilter, discrepancyFilter, dateFilter, runFilter]);

  const totalPages = Math.max(1, Math.ceil(filteredResults.length / pageSize));
  const safePage = Math.min(currentPage, totalPages);
  const startIdx = (safePage - 1) * pageSize;
  const pagedResults = filteredResults.slice(startIdx, startIdx + pageSize);

  const resetFilters = () => {
    setSearchQuery("");
    setResultFilter("all");
    setDiscrepancyFilter("all");
    setDateFilter("all");
    setRunFilter("all");
    setCurrentPage(1);
  };

  const handleFilterByRun = async (run) => {
    if (connected && run.rawId) {
      await loadReconciliation(run.rawId);
    } else {
      setRunFilter(run.id);
    }
    setCurrentPage(1);
    document.getElementById("results-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const handleConfirmRun = async () => {
    setRunError("");
    setRunModalStep("running");
    try {
      const created = await triggerReconciliationRun();
      setLastTriggeredRun(created);
      await loadReconciliation(created.id);
      setRunModalStep("complete");
    } catch (err) {
      setRunError(err instanceof Error ? err.message : "Failed to run reconciliation.");
      setRunModalStep("confirm");
    }
  };

  return (
    <div className="p-5 sm:p-6 lg:p-8 flex flex-col gap-6 max-w-[1440px] w-full mx-auto">
      {/* 1. Page Header */}
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onOpenMenu}
            aria-label="Open navigation"
            className="lg:hidden inline-flex items-center justify-center w-9 h-9 rounded-lg border border-border bg-surface text-ink"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              menu
            </span>
          </button>
          <div className="min-w-0">
            <h1 className="font-serif text-[30px] leading-tight tracking-tight text-ink font-normal">
              Reconciliation
            </h1>
            <p className="mt-1 text-[12px] text-ink-muted">
              Compare internal payments, gateway transactions and settlement records to identify discrepancies.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={headerDateRange}
            onChange={(e) => setHeaderDateRange(e.target.value)}
            aria-label="Select reconciliation date range"
            className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
          >
            <option value="Nov 21 – Dec 20, 2026">Nov 21 – Dec 20</option>
            <option value="Dec 14 – Dec 20, 2026">Last 7 days</option>
            <option value="Dec 20, 2026">Today (Dec 20)</option>
          </select>

          <button
            type="button"
            onClick={() => {
              setRunError("");
              setRunModalStep("confirm");
            }}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 whitespace-nowrap transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              play_arrow
            </span>
            <span>Run Reconciliation</span>
          </button>

          <button
            type="button"
            onClick={() => loadReconciliation()}
            aria-label="Notifications"
            className="relative inline-flex items-center justify-center w-9 h-9 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink hover:border-border-strong transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              notifications
            </span>
            <span className="absolute top-2 right-2 w-1.5 h-1.5 rounded-full bg-danger" />
          </button>

          <button
            type="button"
            aria-label="Account profile"
            className="w-9 h-9 rounded-lg border border-border bg-ink text-[12px] font-semibold text-white flex items-center justify-center hover:bg-ink/90 transition-colors"
          >
            RS
          </button>
        </div>
      </header>

      {/* 2. Summary KPI Cards (Unified 4-cell card matching all pages) */}
      <section
        aria-label="Reconciliation summary metrics"
        className="bg-surface border border-border rounded-card grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-border"
      >
        <div className="p-6 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Total Records Processed</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNum(kpis.processed)}
            </span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-neutral-tint text-neutral-ink font-mono text-[11px] font-medium tabular-nums">
              {connected ? "Live" : "+3.8%"}
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono tabular-nums">
            {runsRows[0] ? `Last run ${runsRows[0].datetime}` : "No runs recorded"}
          </span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Matched Records</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNum(kpis.matched)}
            </span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-success-tint text-success font-mono text-[11px] font-medium tabular-nums">
              {kpis.matchRate}
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono tabular-nums">
            +0.4 pt match rate vs prior
          </span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2 sm:border-t xl:border-t-0 border-border">
          <span className="text-[12px] font-medium text-ink-muted">Unmatched Records</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNum(kpis.unmatched)}
            </span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-warning-tint text-warning font-mono text-[11px] font-medium tabular-nums">
              {kpis.unmatchedPct}
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono tabular-nums">
            Pending gateway or CSV link
          </span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2 sm:border-t xl:border-t-0 border-border">
          <span className="text-[12px] font-medium text-ink-muted">Exceptions Detected</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNum(kpis.exceptions)}
            </span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-danger-tint text-danger font-mono text-[11px] font-medium tabular-nums">
              {kpis.exceptionsPct}
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono tabular-nums">
            Amount, missing &amp; duplicate flags
          </span>
        </div>
      </section>

      {/* 3. Three-Way Source Coverage */}
      <section
        aria-label="Three-way source coverage"
        className="bg-surface border border-border rounded-card overflow-hidden"
      >
        <div className="px-5 py-4 border-b border-border flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[14px] font-semibold text-ink">Three-Way Source Coverage</h2>
            <p className="text-[12px] text-ink-muted mt-0.5">
              Internal payments are cross-checked against PayU gateway records and Settlement CSV batches.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setRunError("");
              setRunModalStep("confirm");
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-border bg-surface text-[12px] font-medium text-ink hover:border-border-strong whitespace-nowrap transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
              sync
            </span>
            <span>Run 3-way check</span>
          </button>
        </div>

        <div className="p-5 grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="border border-border rounded-lg bg-surface-subtle p-4 flex flex-col justify-between gap-3">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <span className="w-8 h-8 rounded-lg bg-surface border border-border flex items-center justify-center text-ink shrink-0">
                  <span className="material-symbols-outlined text-[17px]" aria-hidden="true">
                    receipt_long
                  </span>
                </span>
                <div>
                  <h3 className="text-[13px] font-semibold text-ink">Internal Payments</h3>
                  <span className="text-[11px] text-ink-muted font-mono">Source 1 · Order Ledger</span>
                </div>
              </div>
              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-teal-tint text-teal-accent font-mono text-[11px] font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-teal-accent" />
                Synced
              </span>
            </div>
            <div className="grid grid-cols-2 gap-3 pt-2 border-t border-border">
              <div>
                <span className="block text-[11px] uppercase tracking-wider text-ink-muted">Available</span>
                <span className="font-mono text-[18px] font-medium text-ink tabular-nums">
                  {formatNum(kpis.paymentsAvailable)}
                </span>
              </div>
              <div>
                <span className="block text-[11px] uppercase tracking-wider text-ink-muted">Unmatched</span>
                <span className="font-mono text-[18px] font-medium text-warning tabular-nums">
                  {formatNum(kpis.unmatched)}
                </span>
              </div>
            </div>
            <div className="flex items-center justify-between text-[11px] text-ink-muted font-mono pt-1">
              <span>{connected ? "Live PostgreSQL" : "Dec 20 · 05:58 IST"}</span>
              <span>Compare ↔ PayU</span>
            </div>
          </div>

          <div className="border border-border rounded-lg bg-surface-subtle p-4 flex flex-col justify-between gap-3">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <span className="w-8 h-8 rounded-lg bg-surface border border-border flex items-center justify-center text-ink shrink-0">
                  <span className="material-symbols-outlined text-[17px]" aria-hidden="true">
                    account_balance_wallet
                  </span>
                </span>
                <div>
                  <h3 className="text-[13px] font-semibold text-ink">PayU Gateway Transactions</h3>
                  <span className="text-[11px] text-ink-muted font-mono">Source 2 · Test Mode Feed</span>
                </div>
              </div>
              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-teal-tint text-teal-accent font-mono text-[11px] font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-teal-accent" />
                Synced
              </span>
            </div>
            <div className="grid grid-cols-2 gap-3 pt-2 border-t border-border">
              <div>
                <span className="block text-[11px] uppercase tracking-wider text-ink-muted">Available</span>
                <span className="font-mono text-[18px] font-medium text-ink tabular-nums">
                  {formatNum(kpis.gatewayAvailable)}
                </span>
              </div>
              <div>
                <span className="block text-[11px] uppercase tracking-wider text-ink-muted">
                  Missing / Unmatched
                </span>
                <span className="font-mono text-[18px] font-medium text-danger tabular-nums">
                  {formatNum(kpis.missingGateway)}
                </span>
              </div>
            </div>
            <div className="flex items-center justify-between text-[11px] text-ink-muted font-mono pt-1">
              <span>{connected ? "Live PostgreSQL" : "Dec 20 · 05:55 IST"}</span>
              <span>Compare ↔ CSV</span>
            </div>
          </div>

          <div className="border border-border rounded-lg bg-surface-subtle p-4 flex flex-col justify-between gap-3">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <span className="w-8 h-8 rounded-lg bg-surface border border-border flex items-center justify-center text-ink shrink-0">
                  <span className="material-symbols-outlined text-[17px]" aria-hidden="true">
                    upload_file
                  </span>
                </span>
                <div>
                  <h3 className="text-[13px] font-semibold text-ink">Settlement Records (CSV)</h3>
                  <span className="text-[11px] text-ink-muted font-mono">Source 3 · Bank Payout Batch</span>
                </div>
              </div>
              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-warning-tint text-warning font-mono text-[11px] font-medium whitespace-nowrap shrink-0">
                <span className="w-1.5 h-1.5 rounded-full bg-warning" />
                Partial Batch
              </span>
            </div>
            <div className="grid grid-cols-2 gap-3 pt-2 border-t border-border">
              <div>
                <span className="block text-[11px] uppercase tracking-wider text-ink-muted">Available</span>
                <span className="font-mono text-[18px] font-medium text-ink tabular-nums">
                  {formatNum(kpis.settlementAvailable)}
                </span>
              </div>
              <div>
                <span className="block text-[11px] uppercase tracking-wider text-ink-muted">
                  Pending / Missing
                </span>
                <span className="font-mono text-[18px] font-medium text-warning tabular-nums">
                  {formatNum(kpis.missingSettlement)}
                </span>
              </div>
            </div>
            <div className="flex items-center justify-between text-[11px] text-ink-muted font-mono pt-1">
              <span>{connected ? "Live PostgreSQL" : "Dec 20 · 05:30 IST"}</span>
              <span>T+1 payout lag</span>
            </div>
          </div>
        </div>
      </section>

      {/* 5. Reconciliation Runs History */}
      <section
        aria-label="Reconciliation runs history"
        className="bg-surface border border-border rounded-card overflow-hidden"
      >
        <div className="px-5 py-4 border-b border-border flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[14px] font-semibold text-ink">Reconciliation Runs History</h2>
            <p className="text-[12px] text-ink-muted mt-0.5">
              Recent scheduled and manual three-way reconciliation runs.
            </p>
          </div>
          <span className="text-[12px] font-mono text-ink-muted">{runsRows.length} recent runs</span>
        </div>

        <div className="w-full overflow-x-auto bg-surface">
          <table className="w-full min-w-[860px] text-left border-collapse bg-surface">
            <thead className="bg-surface">
              <tr className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                <th className="px-5 py-3 bg-surface">Run ID</th>
                <th className="px-3 py-3 bg-surface">Date and Time</th>
                <th className="px-3 py-3 text-right bg-surface">Records Processed</th>
                <th className="px-3 py-3 text-right bg-surface">Matched</th>
                <th className="px-3 py-3 text-right bg-surface">Exceptions</th>
                <th className="px-3 py-3 text-right bg-surface">Duration</th>
                <th className="px-3 py-3 bg-surface">Status</th>
                <th className="px-5 py-3 text-right bg-surface">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border text-[13px] bg-surface">
              {runsRows.map((r) => (
                <tr key={r.id} className="h-11 hover:bg-surface-subtle transition-colors">
                  <td className="px-5 py-2.5 font-mono text-[12px] font-medium text-ink whitespace-nowrap">
                    {r.id}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[12px] text-ink-muted whitespace-nowrap tabular-nums">
                    {r.datetime}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[12px] text-ink tabular-nums">
                    {r.processed}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[12px] text-ink tabular-nums">
                    {r.matched}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[12px] text-ink tabular-nums">
                    {r.exceptions}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-[12px] text-ink-muted tabular-nums">
                    {r.duration}
                  </td>
                  <td className="px-3 py-2.5 whitespace-nowrap">
                    <RunStatusBadge status={r.status} />
                  </td>
                  <td className="px-5 py-2.5 text-right whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => handleFilterByRun(r)}
                      className="text-[12px] font-medium text-teal-accent hover:underline cursor-pointer"
                    >
                      View details
                    </button>
                  </td>
                </tr>
              ))}
              {runsRows.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-5 py-8 text-center text-ink-muted">
                    No reconciliation runs recorded yet. Click "Run Reconciliation" to start one.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* 6 & 7. Reconciliation Results */}
      <section
        id="results-section"
        aria-label="Reconciliation results"
        className="bg-surface border border-border rounded-card overflow-hidden flex flex-col"
      >
        <div className="px-5 py-4 border-b border-border flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[14px] font-semibold text-ink">Reconciliation Results</h2>
            <p className="text-[12px] text-ink-muted mt-0.5">
              Line-by-line comparison across internal orders, PayU gateway captures, and settlement CSV payouts.
            </p>
          </div>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={resetFilters}
              className="text-[12px] font-medium text-teal-accent hover:underline cursor-pointer"
            >
              Reset filters
            </button>
          )}
        </div>

        <div className="px-5 py-3.5 border-b border-border bg-surface-subtle flex flex-wrap items-center justify-between gap-3">
          <div className="relative flex-1 min-w-[240px] max-w-sm">
            <span
              className="material-symbols-outlined text-[16px] text-ink-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            >
              search
            </span>
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setCurrentPage(1);
              }}
              placeholder="Search merchant or transaction ref…"
              aria-label="Search by merchant reference or transaction reference"
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink placeholder:text-ink-muted focus:border-ink focus:outline-none transition-colors"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={resultFilter}
              onChange={(e) => {
                setResultFilter(e.target.value);
                setCurrentPage(1);
              }}
              aria-label="Filter by reconciliation result"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="all">Result: All</option>
              <option value="Matched">Matched</option>
              <option value="Amount Mismatch">Amount Mismatch</option>
              <option value="Missing Gateway">Missing Gateway</option>
              <option value="Missing Settlement">Missing Settlement</option>
              <option value="Unknown Gateway">Unknown Gateway</option>
              <option value="Unknown Settlement">Unknown Settlement</option>
              <option value="Duplicate Transaction">Duplicate Transaction</option>
              <option value="Delayed Settlement">Delayed Settlement</option>
            </select>

            <select
              value={discrepancyFilter}
              onChange={(e) => {
                setDiscrepancyFilter(e.target.value);
                setCurrentPage(1);
              }}
              aria-label="Filter by discrepancy type"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="all">Discrepancy: All</option>
              <option value="Fee Variance">Fee Variance</option>
              <option value="Gateway Timeout">Gateway Timeout</option>
              <option value="T+1 Settlement Lag">T+1 Settlement Lag</option>
              <option value="Orphaned Record">Orphaned Record</option>
              <option value="Duplicate Capture">Duplicate Capture</option>
              <option value="None">None</option>
            </select>

            <select
              value={dateFilter}
              onChange={(e) => {
                setDateFilter(e.target.value);
                setCurrentPage(1);
              }}
              aria-label="Filter by date range"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="all">Nov 21 – Dec 20</option>
              <option value="7d">Last 7 days</option>
              <option value="today">Today (Dec 20)</option>
            </select>

            <select
              value={runFilter}
              onChange={(e) => {
                setRunFilter(e.target.value);
                setCurrentPage(1);
              }}
              aria-label="Filter by Run ID"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="all">Run ID: All</option>
              {runsRows.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.id}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="w-full overflow-x-auto bg-surface">
          <table className="w-full min-w-[920px] text-left border-collapse bg-surface">
            <thead className="bg-surface">
              <tr className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                <th className="px-5 py-3 bg-surface">Transaction / Merchant Reference</th>
                <th className="px-3 py-3 text-right bg-surface">Internal Payment Amount</th>
                <th className="px-3 py-3 text-right bg-surface">Gateway Amount</th>
                <th className="px-3 py-3 text-right bg-surface">Settlement Amount</th>
                <th className="px-3 py-3 bg-surface">Reconciliation Result</th>
                <th className="px-3 py-3 bg-surface">Discrepancy Type</th>
                <th className="px-5 py-3 text-right bg-surface">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border text-[13px] bg-surface">
              {pagedResults.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-[13px] text-ink-muted">
                    No reconciliation records match the current filters.
                  </td>
                </tr>
              ) : (
                pagedResults.map((item, idx) => (
                  <tr
                    key={`${item.ref}-${idx}`}
                    onClick={() => setSelectedResult(item)}
                    className="h-11 hover:bg-surface-subtle transition-colors cursor-pointer"
                  >
                    <td className="px-5 py-2.5 whitespace-nowrap">
                      <span className="block font-mono text-[12px] font-medium text-ink">
                        {item.ref}
                      </span>
                      <span className="block font-mono text-[11px] text-ink-muted">
                        {item.txId}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-[12px] text-ink tabular-nums whitespace-nowrap">
                      {item.internalAmt}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-[12px] text-ink tabular-nums whitespace-nowrap">
                      {item.gatewayAmt}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-[12px] text-ink tabular-nums whitespace-nowrap">
                      {item.settlementAmt}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <ResultBadge result={item.result} />
                    </td>
                    <td className="px-3 py-2.5 text-[12px] text-ink-muted whitespace-nowrap">
                      {item.discrepancy}
                    </td>
                    <td className="px-5 py-2.5 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setSelectedResult(item);
                        }}
                        className="text-[12px] font-medium text-teal-accent hover:underline cursor-pointer"
                      >
                        View details
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <footer className="px-5 py-3 bg-surface-subtle border-t border-border flex flex-wrap items-center justify-between gap-3 text-[12px] text-ink-muted">
          <span className="font-mono tabular-nums">
            Showing {filteredResults.length === 0 ? 0 : startIdx + 1}–
            {Math.min(startIdx + pageSize, filteredResults.length)} of {filteredResults.length}{" "}
            {connected ? "live reconciliation records" : "illustrative demo records"}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              className="px-2.5 py-1 rounded border border-border bg-surface text-ink hover:border-border-strong disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              Previous
            </button>
            <span className="px-2 font-mono tabular-nums text-ink">
              Page {safePage} of {totalPages}
            </span>
            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              className="px-2.5 py-1 rounded border border-border bg-surface text-ink hover:border-border-strong disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              Next
            </button>
          </div>
        </footer>
      </section>

      {/* 8. Reconciliation Result Details Side Panel */}
      {selectedResult && (
        <>
          <div className="fixed inset-0 bg-ink/35 z-40" onClick={() => setSelectedResult(null)} />
          <aside
            role="dialog"
            aria-modal="true"
            aria-labelledby="drawer-title"
            className="fixed inset-y-0 right-0 z-50 w-full max-w-[540px] bg-surface border-l border-border flex flex-col overflow-y-auto"
          >
            <div className="px-6 py-5 border-b border-border flex items-start justify-between gap-4 sticky top-0 bg-surface z-10">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                    Reconciliation Evidence
                  </span>
                  <span className="text-[11px] font-mono text-ink-muted">
                    {selectedResult.runId}
                  </span>
                </div>
                <h2 id="drawer-title" className="font-mono text-[17px] font-medium text-ink mt-1">
                  {selectedResult.ref}
                </h2>
              </div>
              <div className="flex items-center gap-2">
                <ResultBadge result={selectedResult.result} />
                <button
                  type="button"
                  onClick={() => setSelectedResult(null)}
                  aria-label="Close details panel"
                  className="w-8 h-8 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink flex items-center justify-center cursor-pointer"
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    close
                  </span>
                </button>
              </div>
            </div>

            <div className="p-6 flex flex-col gap-5">
              <section className="p-4 rounded-lg border border-border bg-surface-subtle">
                <span className="block text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-1.5">
                  Why Marked: <span className="text-ink">{selectedResult.discrepancy}</span>
                </span>
                <p className="text-[13px] text-ink leading-relaxed">{selectedResult.reason}</p>
              </section>

              <section>
                <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-2.5">
                  Amount &amp; Currency Comparison
                </h3>
                <div className="border border-border rounded-lg divide-y divide-border bg-surface">
                  <div className="grid grid-cols-3 divide-x divide-border">
                    <div className="p-3">
                      <span className="block text-[11px] text-ink-muted">Internal</span>
                      <span className="font-mono text-[14px] font-medium text-ink tabular-nums mt-0.5 block">
                        {selectedResult.internalAmt}
                      </span>
                    </div>
                    <div className="p-3">
                      <span className="block text-[11px] text-ink-muted">PayU Gateway</span>
                      <span className="font-mono text-[14px] font-medium text-ink tabular-nums mt-0.5 block">
                        {selectedResult.gatewayAmt}
                      </span>
                    </div>
                    <div className="p-3">
                      <span className="block text-[11px] text-ink-muted">Settlement CSV</span>
                      <span className="font-mono text-[14px] font-medium text-ink tabular-nums mt-0.5 block">
                        {selectedResult.settlementAmt}
                      </span>
                    </div>
                  </div>
                  <div className="px-3.5 py-2.5 flex items-center justify-between text-[12px] bg-surface-subtle">
                    <span className="text-ink-muted">Currency &amp; Net Variance</span>
                    <span className="font-mono font-medium text-ink tabular-nums">
                      {selectedResult.variance}
                    </span>
                  </div>
                </div>
              </section>

              <section className="flex flex-col gap-3">
                <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                  Source Record Breakdown
                </h3>

                <div className="border border-border rounded-lg p-3.5 flex flex-col gap-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[12px] font-semibold text-ink">1. Internal Payment</span>
                    <span className="font-mono text-[11px] text-ink-muted">
                      {selectedResult.intStatus}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="text-ink-muted">Payment ID</span>
                    <span className="font-mono text-ink">{selectedResult.txId}</span>
                  </div>
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="text-ink-muted">Created Timestamp</span>
                    <span className="font-mono text-ink tabular-nums">
                      {selectedResult.intTime}
                    </span>
                  </div>
                </div>

                <div className="border border-border rounded-lg p-3.5 flex flex-col gap-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[12px] font-semibold text-ink">
                      2. PayU Gateway Transaction
                    </span>
                    <span className="font-mono text-[11px] text-ink-muted">
                      {selectedResult.gwStatus}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="text-ink-muted">mihpayid / Gateway Ref</span>
                    <span className="font-mono text-ink">{selectedResult.gwId}</span>
                  </div>
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="text-ink-muted">Gateway Timestamp</span>
                    <span className="font-mono text-ink tabular-nums">
                      {selectedResult.gwTime}
                    </span>
                  </div>
                </div>

                <div className="border border-border rounded-lg p-3.5 flex flex-col gap-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[12px] font-semibold text-ink">
                      3. Settlement CSV Record
                    </span>
                    <span className="font-mono text-[11px] text-ink-muted">
                      {selectedResult.stlStatus}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="text-ink-muted">UTR / Batch Reference</span>
                    <span className="font-mono text-ink">{selectedResult.stlId}</span>
                  </div>
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="text-ink-muted">Settlement Timestamp</span>
                    <span className="font-mono text-ink tabular-nums">
                      {selectedResult.stlTime}
                    </span>
                  </div>
                </div>
              </section>

              <section>
                <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-2">
                  Supporting Reconciliation Evidence
                </h3>
                <ul className="border border-border rounded-lg divide-y divide-border text-[12px] bg-surface">
                  {selectedResult.evidence.length === 0 ? (
                    <li className="px-3.5 py-2.5 text-ink-muted">No extra evidence metadata.</li>
                  ) : (
                    selectedResult.evidence.map((ev, idx) => (
                      <li key={idx} className="px-3.5 py-2.5 flex items-start gap-2">
                        <span
                          className="material-symbols-outlined text-[15px] text-teal-accent mt-0.5 shrink-0"
                          aria-hidden="true"
                        >
                          check
                        </span>
                        <span className="text-ink">{ev}</span>
                      </li>
                    ))
                  )}
                </ul>
              </section>
            </div>
          </aside>
        </>
      )}

      {/* 4. Run Reconciliation Confirmation Modal */}
      {runModalStep && (
        <>
          <div className="fixed inset-0 bg-ink/40 z-40" onClick={() => setRunModalStep(null)} />
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="run-modal-title"
            className="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none"
          >
            <div className="w-full max-w-[480px] bg-surface border border-border rounded-card pointer-events-auto overflow-hidden">
              <div className="px-6 py-4 border-b border-border flex items-center justify-between">
                <div>
                  <h2 id="run-modal-title" className="text-[15px] font-semibold text-ink">
                    Run Three-Way Reconciliation
                  </h2>
                  <p className="text-[12px] text-ink-muted mt-0.5">
                    {connected ? "Live SettleIQ Engine · POST /api/v1/reconciliation/runs" : "PayU Test Mode"}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setRunModalStep(null)}
                  aria-label="Close modal"
                  className="w-8 h-8 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink flex items-center justify-center cursor-pointer"
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    close
                  </span>
                </button>
              </div>

              {runModalStep === "confirm" && (
                <div className="p-6 flex flex-col gap-4">
                  {runError && (
                    <div className="px-3 py-2 rounded-lg bg-danger-tint text-danger text-[12px]">
                      {runError}
                    </div>
                  )}

                  <div>
                    <label
                      htmlFor="modal-date-range"
                      className="block text-[12px] font-medium text-ink mb-1"
                    >
                      Reconciliation Date Range
                    </label>
                    <select
                      id="modal-date-range"
                      value={modalDateRange}
                      onChange={(e) => setModalDateRange(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
                    >
                      <option value="Nov 21 – Dec 20, 2026">Nov 21 – Dec 20, 2026 (30 days)</option>
                      <option value="Dec 14 – Dec 20, 2026">Dec 14 – Dec 20, 2026 (7 days)</option>
                      <option value="Dec 20, 2026">Dec 20, 2026 (Today)</option>
                    </select>
                  </div>

                  <div className="border border-border rounded-lg divide-y divide-border bg-surface-subtle">
                    <div className="px-4 py-2.5 flex items-center justify-between text-[13px]">
                      <span className="text-ink-muted">Available Internal Payments</span>
                      <span className="font-mono font-medium text-ink tabular-nums">
                        {formatNum(kpis.paymentsAvailable)} records
                      </span>
                    </div>
                    <div className="px-4 py-2.5 flex items-center justify-between text-[13px]">
                      <span className="text-ink-muted">Available PayU Gateway Records</span>
                      <span className="font-mono font-medium text-ink tabular-nums">
                        {formatNum(kpis.gatewayAvailable)} records
                      </span>
                    </div>
                    <div className="px-4 py-2.5 flex items-center justify-between text-[13px]">
                      <span className="text-ink-muted">Available Settlement CSV Records</span>
                      <span className="font-mono font-medium text-ink tabular-nums">
                        {formatNum(kpis.settlementAvailable)} records
                      </span>
                    </div>
                  </div>

                  <div className="pt-2 flex items-center justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setRunModalStep(null)}
                      className="px-4 py-2 rounded-lg border border-border bg-surface text-[13px] font-medium text-ink hover:border-border-strong cursor-pointer"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      onClick={handleConfirmRun}
                      className="px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 cursor-pointer"
                    >
                      Confirm &amp; Run
                    </button>
                  </div>
                </div>
              )}

              {runModalStep === "running" && (
                <div className="p-6 flex flex-col gap-4">
                  <div className="flex items-center gap-3">
                    <span className="w-8 h-8 rounded-full bg-teal-tint text-teal-accent flex items-center justify-center shrink-0">
                      <span className="material-symbols-outlined text-[18px] animate-spin" aria-hidden="true">
                        sync
                      </span>
                    </span>
                    <div>
                      <h3 className="text-[14px] font-semibold text-ink">
                        Running three-way reconciliation…
                      </h3>
                      <p className="text-[12px] text-ink-muted font-mono">
                        Executing SettleIQ reconciliation engine
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {runModalStep === "complete" && (
                <div className="p-6 flex flex-col gap-4">
                  <div className="flex items-center gap-3">
                    <span className="w-8 h-8 rounded-full bg-success-tint text-success flex items-center justify-center shrink-0">
                      <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                        check_circle
                      </span>
                    </span>
                    <div>
                      <h3 className="text-[14px] font-semibold text-ink">
                        Reconciliation Run Completed
                      </h3>
                      <p className="text-[12px] text-ink-muted font-mono">
                        {lastTriggeredRun
                          ? `RUN-${String(lastTriggeredRun.id).slice(0, 8).toUpperCase()}`
                          : "Completed"}
                      </p>
                    </div>
                  </div>
                  <div className="grid grid-cols-3 gap-3 border border-border rounded-lg p-3.5 bg-surface-subtle text-center">
                    <div>
                      <span className="block text-[11px] text-ink-muted">Processed</span>
                      <span className="font-mono text-[16px] font-medium text-ink tabular-nums">
                        {formatNum(lastTriggeredRun?.total_results ?? kpis.processed)}
                      </span>
                    </div>
                    <div>
                      <span className="block text-[11px] text-ink-muted">Matched</span>
                      <span className="font-mono text-[16px] font-medium text-success tabular-nums">
                        {formatNum(lastTriggeredRun?.matched_count ?? kpis.matched)}
                      </span>
                    </div>
                    <div>
                      <span className="block text-[11px] text-ink-muted">Exceptions</span>
                      <span className="font-mono text-[16px] font-medium text-danger tabular-nums">
                        {formatNum(lastTriggeredRun?.exception_count ?? kpis.exceptions)}
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center justify-end">
                    <button
                      type="button"
                      onClick={() => setRunModalStep(null)}
                      className="px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 cursor-pointer"
                    >
                      Done
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
