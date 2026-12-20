import { useCallback, useEffect, useMemo, useState } from "react";
import {
  fetchInvestigationsPageData,
  submitInvestigationReview,
  triggerInvestigation,
} from "../api/client.js";
import InvestigationDetailDrawer, {
  ExecBadge,
  ReviewBadge,
} from "../components/InvestigationDetailDrawer.jsx";
import InvestigationReviewModal from "../components/InvestigationReviewModal.jsx";
import StartInvestigationModal from "../components/StartInvestigationModal.jsx";

const DEMO_INVESTIGATIONS = [
  {
    id: "INV-2026-0118",
    excId: "EXC-2026-0412",
    excType: "Missing Settlement",
    txRef: "ORD-2026-90409",
    startedAt: "Dec 20 · 06:05 IST",
    completedAt: "Dec 20 · 06:05 IST",
    duration: "17.4s",
    confidence: "94%",
    execStatus: "Completed",
    reviewStatus: "Pending Review",
    reviewer: "Pending assignment",
    reviewTime: "—",
    reviewNotes: "",
    dateGroup: "today",
    model: "gemini-2.5-flash · Read-Only",
    progress: [
      { label: "Loading exception details", state: "Completed" },
      { label: "Collecting payment and gateway evidence", state: "Completed" },
      { label: "Checking settlement records", state: "Completed" },
      { label: "Searching relevant payment policies", state: "Completed" },
      { label: "Preparing investigation findings", state: "Completed" },
    ],
    summary:
      "Internal payment and PayU gateway capture both confirm ₹48,500.00 on Dec 19 at 18:42 IST, but no corresponding payout line was found in the Dec 20 Settlement CSV batch.",
    hypothesis:
      "Transaction was captured prior to the 21:00 IST cut-off, so exclusion from the Dec 20 CSV batch indicates either a bank clearing delay or a missing batch row.",
    supporting: [
      "Internal order ORD-2026-90409 recorded ₹48,500.00 Captured (Dec 19 · 18:42 IST)",
      "PayU mihpayid 403993715532018412 confirmed ₹48,500.00 Captured",
      "Payment Settlement Policy (Page 4) specifies T+1 settlement for pre-21:00 IST captures",
    ],
    missing:
      "Settlement CSV batch imported Dec 20 at 05:30 IST contains 0 records matching mihpayid 403993715532018412.",
    nextActions: [
      "Verify whether Dec 20 bank payout batch was partially imported.",
      "If absent from the next T+2 batch, escalate to PayU settlement desk with mihpayid 403993715532018412.",
    ],
    sources: "Payment Settlement Policy (p. 4) · Gateway Guidelines (p. 7)",
    limitations: "Read-only access; cannot query live bank UTR feeds outside uploaded Settlement CSVs.",
    evidence: [
      {
        type: "Exception Details",
        ref: "EXC-2026-0412",
        finding: "Flagged as Missing Settlement in RUN-2026-1220-01.",
        source: "Exceptions Queue",
      },
      {
        type: "Payment Details",
        ref: "payu_9948210389",
        finding: "₹48,500.00 INR · Status: Captured at Dec 19 · 18:42 IST.",
        source: "Internal Ledger",
      },
      {
        type: "Settlement Records",
        ref: "Batch Dec 20 05:30",
        finding: "No matching UTR or mihpayid found in CSV rows.",
        source: "Settlement CSV",
      },
    ],
    tools: [
      {
        name: "get_exception_details",
        purpose: "Load exception metadata",
        status: "Success",
        result: "Loaded EXC-2026-0412",
      },
      {
        name: "search_payment_policies",
        purpose: "Retrieve T+1 SLA rules",
        status: "Success",
        result: "2 passages cited",
      },
    ],
  },
  {
    id: "INV-2026-0117",
    excId: "EXC-2026-0411",
    excType: "Missing Gateway",
    txRef: "ORD-2026-90398",
    startedAt: "Dec 20 · 08:40 IST",
    completedAt: "—",
    duration: "12s…",
    confidence: "—",
    execStatus: "Running",
    reviewStatus: "Pending Review",
    reviewer: "Awaiting completion",
    reviewTime: "—",
    reviewNotes: "",
    dateGroup: "today",
    model: "gemini-2.5-flash · Read-Only",
    progress: [
      { label: "Loading exception details", state: "Completed" },
      { label: "Collecting payment and gateway evidence", state: "Completed" },
      { label: "Checking settlement records", state: "Active" },
      { label: "Searching relevant payment policies", state: "Pending" },
      { label: "Preparing investigation findings", state: "Pending" },
    ],
    summary:
      "Investigation is currently running. Checking settlement records and searching payment policies for timeout recovery procedures.",
    hypothesis: "Pending completion of evidence collection.",
    supporting: ["Internal order ORD-2026-90398 (₹1,48,200.00) loaded."],
    missing: "Gateway and settlement checks in progress.",
    nextActions: ["Wait for investigation to finish before reviewing."],
    sources: "In progress…",
    limitations: "Investigation has not completed yet.",
    evidence: [
      {
        type: "Exception Details",
        ref: "EXC-2026-0411",
        finding: "Flagged as Missing Gateway (₹1,48,200.00).",
        source: "Exceptions Queue",
      },
    ],
    tools: [
      {
        name: "get_exception_details",
        purpose: "Load exception metadata",
        status: "Success",
        result: "Loaded EXC-2026-0411",
      },
    ],
  },
  {
    id: "INV-2026-0116",
    excId: "EXC-2026-0409",
    excType: "Duplicate Transaction",
    txRef: "ORD-2026-90312",
    startedAt: "Dec 19 · 14:15 IST",
    completedAt: "Dec 19 · 14:15 IST",
    duration: "19.1s",
    confidence: "97%",
    execStatus: "Completed",
    reviewStatus: "Accepted",
    reviewer: "R. Sharma",
    reviewTime: "Dec 19 · 14:30 IST",
    reviewNotes:
      "Verified two PayU captures 4s apart. Approved recommendation to queue refund on second capture.",
    dateGroup: "7d",
    model: "gemini-2.5-flash · Read-Only",
    progress: [
      { label: "Loading exception details", state: "Completed" },
      { label: "Collecting payment and gateway evidence", state: "Completed" },
      { label: "Checking settlement records", state: "Completed" },
      { label: "Searching relevant payment policies", state: "Completed" },
      { label: "Preparing investigation findings", state: "Completed" },
    ],
    summary:
      "Two identical ₹64,500.00 PayU captures were processed 4 seconds apart for order ORD-2026-90312.",
    hypothesis: "Client retry without idempotency key triggered a duplicate PayU capture.",
    supporting: [
      "Internal ledger shows single ₹64,500.00 order",
      "PayU feed shows two ₹64,500.00 captures",
    ],
    missing: "None — all three sources are present.",
    nextActions: ["Initiate ₹64,500.00 refund for the second capture in PayU Dashboard."],
    sources: "Refund & Cancellation Policy (p. 3)",
    limitations: "Read-only agent cannot initiate refunds directly.",
    evidence: [
      {
        type: "Exception Details",
        ref: "EXC-2026-0409",
        finding: "Duplicate Transaction (+₹64,500.00 variance).",
        source: "Exceptions Queue",
      },
    ],
    tools: [],
  },
];

const DEMO_EXCEPTIONS_SELECT = [
  { id: "EXC-2026-0412", label: "EXC-2026-0412 · Missing Settlement (ORD-2026-90409)" },
  { id: "EXC-2026-0410", label: "EXC-2026-0410 · Amount Mismatch (ORD-2026-90381)" },
  { id: "EXC-2026-0408", label: "EXC-2026-0408 · Unknown Settlement (UTR-63550190884)" },
];

function formatDateShort(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return (
    d.toLocaleDateString("en-US", { month: "short", day: "numeric" }) +
    " · " +
    d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: false }) +
    " IST"
  );
}

function mapExecStatus(s) {
  const u = (s || "").toUpperCase();
  if (u === "COMPLETED") return "Completed";
  if (u === "FAILED") return "Failed";
  return "Running";
}

function mapReviewStatus(s) {
  const u = (s || "").toUpperCase();
  if (u === "ACCEPTED") return "Accepted";
  if (u === "REJECTED") return "Rejected";
  return "Pending Review";
}

function humanizeType(t) {
  if (!t) return "Exception";
  return t
    .toLowerCase()
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

function mapApiRunToUi(run, excById) {
  const exc = excById[run.exception_id];
  const report = run.structured_report || {};
  const ev = run.evidence || {};
  const execStatus = mapExecStatus(run.status);
  const reviewStatus = mapReviewStatus(run.review_status);

  const evidenceItems = Object.entries(ev).map(([key, val]) => ({
    type: humanizeType(key),
    ref: val?.payment_id || val?.exception_id || key,
    finding:
      val?.error ||
      (typeof val === "object" ? JSON.stringify(val).slice(0, 140) : String(val)),
    source: "Read-only Tool",
  }));

  const sourceRefs = (report.source_references || [])
    .map((s) => `${s.document_name}${s.page_number ? ` (p. ${s.page_number})` : ""}`)
    .join(" · ");

  return {
    rawId: run.id,
    id: `INV-${String(run.id).slice(0, 8).toUpperCase()}`,
    excId: `EXC-${String(run.exception_id).slice(0, 8).toUpperCase()}`,
    excType: exc ? humanizeType(exc.exception_type) : "Exception",
    txRef: exc?.fingerprint ? exc.fingerprint.slice(0, 14) : String(run.exception_id).slice(0, 12),
    startedAt: formatDateShort(run.started_at),
    completedAt: formatDateShort(run.completed_at),
    duration: run.duration_ms !== null && run.duration_ms !== undefined ? `${(run.duration_ms / 1000).toFixed(1)}s` : "—",
    confidence:
      run.confidence !== null && run.confidence !== undefined
        ? `${Math.round(Number(run.confidence) * 100)}%`
        : "—",
    execStatus,
    reviewStatus,
    reviewer: run.reviewed_by || (execStatus === "Running" ? "Awaiting completion" : "Pending assignment"),
    reviewTime: formatDateShort(run.reviewed_at),
    reviewNotes: run.review_notes || "",
    dateGroup: "today",
    model: `${run.model_name || "gemini-2.5-flash"} · Read-Only`,
    progress: [
      { label: "Loading exception details", state: "Completed" },
      { label: "Collecting payment and gateway evidence", state: execStatus === "Failed" ? "Failed" : "Completed" },
      { label: "Checking settlement records", state: execStatus === "Completed" ? "Completed" : execStatus === "Failed" ? "Failed" : "Active" },
      { label: "Generating structured investigation report", state: execStatus === "Completed" ? "Completed" : "Pending" },
    ],
    summary:
      report.investigation_summary ||
      run.error_message ||
      "Investigation summary unavailable.",
    hypothesis: report.possible_root_cause || run.root_cause || "No root-cause hypothesis recorded.",
    supporting: report.supporting_evidence || [],
    missing:
      (report.missing_or_conflicting_evidence || []).join("; ") ||
      "No missing or conflicting evidence flagged.",
    nextActions:
      report.recommended_next_actions ||
      (run.recommendation ? run.recommendation.split("\n").filter(Boolean) : ["Review evidence before taking action."]),
    sources: sourceRefs || "No policy citations",
    limitations: (report.limitations || []).join("; ") || "Read-only investigation agent.",
    evidence: evidenceItems,
    tools: [],
  };
}

export default function InvestigationsPage({ onOpenMenu }) {
  const [connected, setConnected] = useState(false);
  const [liveRuns, setLiveRuns] = useState([]);
  const [liveExceptions, setLiveExceptions] = useState([]);

  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [reviewFilter, setReviewFilter] = useState("all");
  const [dateFilter, setDateFilter] = useState("all");

  const [selectedInv, setSelectedInv] = useState(null);
  const [reviewDecision, setReviewDecision] = useState(null);
  const [reviewSubmitting, setReviewSubmitting] = useState(false);
  const [reviewError, setReviewError] = useState("");

  const [startOpen, setStartOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState("");

  const loadData = useCallback(async () => {
    const res = await fetchInvestigationsPageData();
    setConnected(res.connected);
    if (res.connected) {
      const excById = Object.fromEntries((res.exceptions || []).map((e) => [e.id, e]));
      setLiveRuns((res.investigations || []).map((r) => mapApiRunToUi(r, excById)));
      setLiveExceptions(
        (res.exceptions || []).map((e) => ({
          rawId: e.id,
          id: `EXC-${String(e.id).slice(0, 8).toUpperCase()}`,
          label: `EXC-${String(e.id).slice(0, 8).toUpperCase()} · ${humanizeType(e.exception_type)} (${e.severity})`,
        }))
      );
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const list = connected ? liveRuns : DEMO_INVESTIGATIONS;
  const selectableExceptions =
    connected && liveExceptions.length > 0 ? liveExceptions : DEMO_EXCEPTIONS_SELECT;

  const kpis = useMemo(() => {
    const total = list.length;
    const running = list.filter((i) => i.execStatus === "Running").length;
    const awaitingReview = list.filter(
      (i) => i.execStatus === "Completed" && i.reviewStatus === "Pending Review"
    ).length;
    const completed = list.filter((i) => i.execStatus === "Completed").length;
    const accepted = list.filter((i) => i.reviewStatus === "Accepted").length;
    const reviewed = list.filter(
      (i) => i.reviewStatus === "Accepted" || i.reviewStatus === "Rejected"
    ).length;
    const acceptPct = reviewed > 0 ? `${((accepted / reviewed) * 100).toFixed(1)}% accepted` : "0% accepted";
    return { total, running, awaitingReview, completed, acceptPct };
  }, [list]);

  const hasActiveFilters =
    Boolean(searchQuery.trim()) ||
    statusFilter !== "all" ||
    reviewFilter !== "all" ||
    dateFilter !== "all";

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return list.filter((item) => {
      if (
        q &&
        !item.id.toLowerCase().includes(q) &&
        !item.excId.toLowerCase().includes(q) &&
        !item.txRef.toLowerCase().includes(q)
      ) {
        return false;
      }
      if (statusFilter !== "all" && item.execStatus !== statusFilter) return false;
      if (reviewFilter !== "all" && item.reviewStatus !== reviewFilter) return false;
      if (dateFilter === "today" && item.dateGroup !== "today") return false;
      if (dateFilter === "7d" && item.dateGroup === "all") return false;
      return true;
    });
  }, [list, searchQuery, statusFilter, reviewFilter, dateFilter]);

  const handleSubmitReview = async ({ decision, reviewerId, notes }) => {
    if (!selectedInv) return;
    setReviewError("");
    setReviewSubmitting(true);
    try {
      if (connected && selectedInv.rawId) {
        await submitInvestigationReview(
          selectedInv.rawId,
          decision.toUpperCase(),
          reviewerId,
          notes
        );
        await loadData();
        setSelectedInv((prev) =>
          prev
            ? {
                ...prev,
                reviewStatus: decision,
                reviewer: reviewerId,
                reviewTime: "Just now",
                reviewNotes: notes,
              }
            : null
        );
      } else {
        selectedInv.reviewStatus = decision;
        selectedInv.reviewer = reviewerId;
        selectedInv.reviewTime = "Just now";
        selectedInv.reviewNotes = notes;
        setSelectedInv({ ...selectedInv });
      }
      setReviewDecision(null);
    } catch (err) {
      setReviewError(err instanceof Error ? err.message : "Failed to submit review.");
    } finally {
      setReviewSubmitting(false);
    }
  };

  const handleStartInvestigation = async ({ exceptionId, question }) => {
    setStartError("");
    setStarting(true);
    try {
      if (connected) {
        const created = await triggerInvestigation(exceptionId, question);
        await loadData();
        setStartOpen(false);
        setSelectedInv(mapApiRunToUi(created, {}));
      } else {
        setStartOpen(false);
      }
    } catch (err) {
      setStartError(err instanceof Error ? err.message : "Failed to start investigation.");
    } finally {
      setStarting(false);
    }
  };

  return (
    <div className="p-5 sm:p-6 lg:p-8 flex flex-col gap-6 max-w-[1440px] w-full mx-auto">
      {/* Page Header */}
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
              AI Investigation
            </h1>
            <p className="mt-1 text-[12px] text-ink-muted">
              Investigate reconciliation exceptions using financial evidence and payment policies.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setStartError("");
              setStartOpen(true);
            }}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 whitespace-nowrap transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              play_arrow
            </span>
            <span>Start Investigation</span>
          </button>

          <button
            type="button"
            onClick={loadData}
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

      {/* Summary Cards */}
      <section
        aria-label="Investigation summary metrics"
        className="bg-surface border border-border rounded-card grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-border"
      >
        <div className="p-6 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Total Investigations</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {kpis.total}
            </span>
            <span className="inline-flex items-center px-2 py-0.5 rounded bg-neutral-tint text-neutral-ink font-mono text-[11px] font-medium tabular-nums">
              {connected ? "Live" : "Demo"}
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono">Read-only evidence agent</span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Running</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {kpis.running}
            </span>
            <span className="inline-flex items-center px-2 py-0.5 rounded bg-teal-tint text-teal-accent font-mono text-[11px] font-medium">
              Active
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono">LangGraph workflow</span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2 sm:border-t xl:border-t-0 border-border">
          <span className="text-[12px] font-medium text-ink-muted">Awaiting Review</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {kpis.awaitingReview}
            </span>
            <span className="inline-flex items-center px-2 py-0.5 rounded bg-warning-tint text-warning font-mono text-[11px] font-medium">
              Human Sign-Off
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono">Pending operator decision</span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2 sm:border-t xl:border-t-0 border-border">
          <span className="text-[12px] font-medium text-ink-muted">Completed</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {kpis.completed}
            </span>
            <span className="inline-flex items-center px-2 py-0.5 rounded bg-success-tint text-success font-mono text-[11px] font-medium tabular-nums">
              {kpis.acceptPct}
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono">Auditable reports</span>
        </div>
      </section>

      {/* Investigation Queue */}
      <section
        aria-label="Investigation queue"
        className="bg-surface border border-border rounded-card overflow-hidden flex flex-col"
      >
        <div className="px-5 py-4 border-b border-border flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[14px] font-semibold text-ink">Investigation Queue</h2>
            <p className="text-[12px] text-ink-muted mt-0.5">
              Select any investigation to review collected evidence, root-cause hypotheses, and submit a human review decision.
            </p>
          </div>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={() => {
                setSearchQuery("");
                setStatusFilter("all");
                setReviewFilter("all");
                setDateFilter("all");
              }}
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
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search Investigation ID, Exception ID, or Ref…"
              aria-label="Search investigations"
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink placeholder:text-ink-muted focus:border-ink focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter by investigation status"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="all">Execution: All</option>
              <option value="Running">Running</option>
              <option value="Completed">Completed</option>
              <option value="Failed">Failed</option>
            </select>

            <select
              value={reviewFilter}
              onChange={(e) => setReviewFilter(e.target.value)}
              aria-label="Filter by human review status"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="all">Review: All</option>
              <option value="Pending Review">Pending Review</option>
              <option value="Accepted">Accepted</option>
              <option value="Rejected">Rejected</option>
            </select>

            <select
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              aria-label="Filter by date range"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="all">Nov 21 – Dec 20</option>
              <option value="7d">Last 7 days</option>
              <option value="today">Today (Dec 20)</option>
            </select>
          </div>
        </div>

        <div className="w-full overflow-x-auto bg-surface">
          <table className="w-full min-w-[1040px] text-left border-collapse bg-surface">
            <thead className="bg-surface">
              <tr className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                <th className="px-5 py-3 bg-surface">Investigation ID</th>
                <th className="px-3 py-3 bg-surface">Exception ID</th>
                <th className="px-3 py-3 bg-surface">Exception Type</th>
                <th className="px-3 py-3 bg-surface">Transaction Ref</th>
                <th className="px-3 py-3 bg-surface">Started At</th>
                <th className="px-3 py-3 text-right bg-surface">Duration</th>
                <th className="px-3 py-3 text-right bg-surface">Confidence</th>
                <th className="px-3 py-3 bg-surface">Execution Status</th>
                <th className="px-3 py-3 bg-surface">Human Review</th>
                <th className="px-5 py-3 text-right bg-surface">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border text-[13px] bg-surface">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={10} className="px-5 py-8 text-center text-[13px] text-ink-muted">
                    No investigations match the current filters.
                  </td>
                </tr>
              ) : (
                filtered.map((item) => (
                  <tr
                    key={item.id}
                    onClick={() => setSelectedInv(item)}
                    className="h-11 hover:bg-surface-subtle transition-colors cursor-pointer"
                  >
                    <td className="px-5 py-2.5 font-mono text-[12px] font-medium text-ink whitespace-nowrap">
                      {item.id}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[12px] text-ink whitespace-nowrap">
                      {item.excId}
                    </td>
                    <td className="px-3 py-2.5 text-[12px] text-ink whitespace-nowrap">
                      {item.excType}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[12px] text-ink-muted whitespace-nowrap">
                      {item.txRef}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px] text-ink-muted tabular-nums whitespace-nowrap">
                      {item.startedAt}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-[12px] text-ink tabular-nums whitespace-nowrap">
                      {item.duration}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-[12px] font-medium text-ink tabular-nums whitespace-nowrap">
                      {item.confidence}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <ExecBadge status={item.execStatus} />
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <ReviewBadge status={item.reviewStatus} />
                    </td>
                    <td className="px-5 py-2.5 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setSelectedInv(item);
                        }}
                        className="text-[12px] font-medium text-teal-accent hover:underline cursor-pointer"
                      >
                        {item.execStatus === "Completed" ? "View Report" : "View Details"}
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
            Showing {filtered.length} of {list.length}{" "}
            {connected ? "live investigations" : "illustrative demo investigations"}
          </span>
          <span className="font-mono">Read-only LangGraph agent · Human sign-off required</span>
        </footer>
      </section>

      <InvestigationDetailDrawer
        investigation={selectedInv}
        onClose={() => setSelectedInv(null)}
        onRequestReview={(decision) => {
          setReviewError("");
          setReviewDecision(decision);
        }}
      />

      <InvestigationReviewModal
        open={Boolean(reviewDecision)}
        investigationId={selectedInv?.id}
        decision={reviewDecision}
        submitting={reviewSubmitting}
        error={reviewError}
        onClose={() => setReviewDecision(null)}
        onSubmit={handleSubmitReview}
      />

      <StartInvestigationModal
        open={startOpen}
        exceptions={selectableExceptions}
        starting={starting}
        error={startError}
        onClose={() => setStartOpen(false)}
        onStart={handleStartInvestigation}
      />
    </div>
  );
}
