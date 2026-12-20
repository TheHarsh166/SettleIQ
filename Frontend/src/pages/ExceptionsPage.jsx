import { useCallback, useEffect, useMemo, useState } from "react";
import {
  fetchExceptionDetails,
  fetchExceptionsPageData,
  startExceptionInvestigation,
  updateExceptionStatus,
} from "../api/client.js";

const DEMO_EXCEPTIONS = [
  {
    id: "EXC-2026-0412",
    ref: "ORD-2026-90409",
    txId: "payu_9948210389",
    amountNum: 48500,
    amount: "₹48,500.00",
    type: "Missing Settlement",
    priority: "Critical",
    status: "Open",
    firstDetected: "Dec 20, 2026 · 06:00",
    lastUpdated: "Dec 20, 2026 · 06:00",
    dateGroup: "today",
    description:
      "Internal payment and PayU gateway capture both confirm ₹48,500.00, but no matching settlement line exists in the Dec 20 Settlement CSV batch.",
    intAmt: "₹48,500.00 (INR)",
    intRef: "payu_9948210389 · ORD-2026-90409",
    intTime: "Dec 19 · 18:42 IST",
    gwAmt: "₹48,500.00 (INR)",
    gwRef: "mihpayid 403993715532018412",
    gwTime: "Dec 19 · 18:42 IST",
    stlAmt: "Not found",
    stlRef: "Missing from Settlement CSV",
    stlTime: "—",
    expectedAmt: "₹48,500.00",
    cmpGw: "₹48,500.00",
    cmpStl: "Not found",
    analysis:
      "Expected ₹48,500.00 based on Internal Ledger and PayU capture confirmation. Settlement CSV batch imported at 05:30 IST contains 0 records matching mihpayid 403993715532018412.",
    occurrences: [
      {
        runId: "RUN-2026-1220-01",
        date: "Dec 20, 06:00",
        discrepancy: "Settlement record missing",
        status: "Open",
      },
    ],
    audit: [
      {
        from: "—",
        to: "Open",
        by: "System (Reconciliation Engine)",
        reason: "Detected missing settlement record in RUN-2026-1220-01",
        time: "Dec 20, 2026 · 06:00 IST",
      },
    ],
  },
  {
    id: "EXC-2026-0411",
    ref: "ORD-2026-90398",
    txId: "payu_9948209941",
    amountNum: 148200,
    amount: "₹1,48,200.00",
    type: "Missing Gateway",
    priority: "Critical",
    status: "Investigating",
    firstDetected: "Dec 19, 2026 · 18:00",
    lastUpdated: "Dec 20, 2026 · 05:45",
    dateGroup: "today",
    description:
      "High-value order recorded as pending in Internal Ledger, but no corresponding PayU gateway transaction was found.",
    intAmt: "₹1,48,200.00 (INR)",
    intRef: "payu_9948209941 · ORD-2026-90398",
    intTime: "Dec 19 · 17:24 IST",
    gwAmt: "Not found",
    gwRef: "No PayU mihpayid",
    gwTime: "—",
    stlAmt: "Not found",
    stlRef: "No CSV entry",
    stlTime: "—",
    expectedAmt: "₹1,48,200.00",
    cmpGw: "Not found",
    cmpStl: "Not found",
    analysis:
      "Internal payment initiated at 17:24 IST timed out awaiting PayU webhook callback. No gateway capture or settlement payout exists.",
    occurrences: [
      {
        runId: "RUN-2026-1220-01",
        date: "Dec 20, 06:00",
        discrepancy: "Gateway record missing",
        status: "Investigating",
      },
      {
        runId: "RUN-2026-1219-02",
        date: "Dec 19, 18:00",
        discrepancy: "Gateway record missing",
        status: "Open",
      },
    ],
    audit: [
      {
        from: "Open",
        to: "Investigating",
        by: "Operator (R. Sharma)",
        reason: "Checking PayU webhook retry logs",
        time: "Dec 20, 2026 · 05:45 IST",
      },
      {
        from: "—",
        to: "Open",
        by: "System (Reconciliation Engine)",
        reason: "Gateway record not found in RUN-2026-1219-02",
        time: "Dec 19, 2026 · 18:00 IST",
      },
    ],
  },
  {
    id: "EXC-2026-0410",
    ref: "ORD-2026-90381",
    txId: "payu_9948209710",
    amountNum: 12999,
    amount: "₹12,999.00",
    type: "Amount Mismatch",
    priority: "High",
    status: "Open",
    firstDetected: "Dec 19, 2026 · 18:00",
    lastUpdated: "Dec 20, 2026 · 06:00",
    dateGroup: "today",
    description: "Settlement CSV payout is ₹259.98 lower than the PayU gateway capture amount.",
    intAmt: "₹12,999.00 (INR)",
    intRef: "payu_9948209710 · ORD-2026-90381",
    intTime: "Dec 19 · 16:05 IST",
    gwAmt: "₹12,999.00 (INR)",
    gwRef: "mihpayid 403993715532018390",
    gwTime: "Dec 19 · 16:05 IST",
    stlAmt: "₹12,739.02 (INR)",
    stlRef: "UTR-63550192775",
    stlTime: "Dec 20 · 05:30 IST",
    expectedAmt: "₹12,999.00",
    cmpGw: "₹12,999.00",
    cmpStl: "₹12,739.02",
    analysis:
      "Net settlement variance of -₹259.98 (2.0%) detected between PayU capture and bank payout CSV. Likely unrecorded MDR + GST deduction.",
    occurrences: [
      {
        runId: "RUN-2026-1220-01",
        date: "Dec 20, 06:00",
        discrepancy: "-₹259.98 variance",
        status: "Open",
      },
    ],
    audit: [
      {
        from: "—",
        to: "Open",
        by: "System (Reconciliation Engine)",
        reason: "Amount variance exceeded ₹1.00 tolerance",
        time: "Dec 20, 2026 · 06:00 IST",
      },
    ],
  },
  {
    id: "EXC-2026-0409",
    ref: "ORD-2026-90312",
    txId: "payu_9948208815",
    amountNum: 64500,
    amount: "₹64,500.00",
    type: "Duplicate Transaction",
    priority: "Critical",
    status: "Investigating",
    firstDetected: "Dec 17, 2026 · 06:00",
    lastUpdated: "Dec 19, 2026 · 14:20",
    dateGroup: "7d",
    description:
      "Two identical ₹64,500.00 PayU captures were settled for a single internal order reference.",
    intAmt: "₹64,500.00 (INR)",
    intRef: "payu_9948208815 · ORD-2026-90312",
    intTime: "Dec 16 · 11:30 IST",
    gwAmt: "₹1,29,000.00 (2x)",
    gwRef: "mihpayid 403993715532016220 (x2)",
    gwTime: "Dec 16 · 11:30 IST",
    stlAmt: "₹1,29,000.00 (2x)",
    stlRef: "UTR-63550188410",
    stlTime: "Dec 17 · 05:30 IST",
    expectedAmt: "₹64,500.00",
    cmpGw: "₹1,29,000.00",
    cmpStl: "₹1,29,000.00",
    analysis:
      "PayU processed two identical captures within 4 seconds for ORD-2026-90312. Internal ledger only holds one ₹64,500.00 order.",
    occurrences: [
      {
        runId: "RUN-2026-1220-01",
        date: "Dec 20, 06:00",
        discrepancy: "Duplicate capture (+₹64,500)",
        status: "Investigating",
      },
      {
        runId: "RUN-2026-1219-01",
        date: "Dec 19, 06:00",
        discrepancy: "Duplicate capture (+₹64,500)",
        status: "Investigating",
      },
    ],
    audit: [
      {
        from: "Open",
        to: "Investigating",
        by: "AI Agent (SettleIQ)",
        reason: "Confirmed 2x capture timestamps 4s apart; refund draft prepared",
        time: "Dec 19, 2026 · 14:20 IST",
      },
      {
        from: "—",
        to: "Open",
        by: "System (Reconciliation Engine)",
        reason: "Duplicate gateway capture flagged",
        time: "Dec 17, 2026 · 06:00 IST",
      },
    ],
  },
  {
    id: "EXC-2026-0408",
    ref: "ORD-2026-90350",
    txId: "UTR-63550190884",
    amountNum: 19400,
    amount: "₹19,400.00",
    type: "Unknown Settlement",
    priority: "High",
    status: "Open",
    firstDetected: "Dec 19, 2026 · 06:00",
    lastUpdated: "Dec 19, 2026 · 06:00",
    dateGroup: "7d",
    description:
      "Settlement CSV contains a ₹19,400.00 bank payout that cannot be matched to any internal order or PayU transaction.",
    intAmt: "Not found",
    intRef: "No matching order",
    intTime: "—",
    gwAmt: "Not found",
    gwRef: "No matching mihpayid",
    gwTime: "—",
    stlAmt: "₹19,400.00 (INR)",
    stlRef: "UTR-63550190884",
    stlTime: "Dec 19 · 05:30 IST",
    expectedAmt: "Not found",
    cmpGw: "Not found",
    cmpStl: "₹19,400.00",
    analysis:
      "Orphaned credit in Settlement CSV row #892. Neither Internal Payments nor PayU Gateway contains a matching reference.",
    occurrences: [
      {
        runId: "RUN-2026-1219-01",
        date: "Dec 19, 06:00",
        discrepancy: "Orphaned settlement credit",
        status: "Open",
      },
    ],
    audit: [
      {
        from: "—",
        to: "Open",
        by: "System (Reconciliation Engine)",
        reason: "Unmatched CSV settlement credit detected",
        time: "Dec 19, 2026 · 06:00 IST",
      },
    ],
  },
  {
    id: "EXC-2026-0406",
    ref: "ORD-2026-90188",
    txId: "payu_9948207912",
    amountNum: 32000,
    amount: "₹32,000.00",
    type: "Partial Settlement",
    priority: "Medium",
    status: "Resolved",
    firstDetected: "Dec 15, 2026 · 06:00",
    lastUpdated: "Dec 16, 2026 · 11:10",
    dateGroup: "all",
    description:
      "Initial settlement batch credited ₹20,000.00 of ₹32,000.00; remaining ₹12,000.00 arrived in subsequent batch.",
    intAmt: "₹32,000.00 (INR)",
    intRef: "payu_9948207912 · ORD-2026-90188",
    intTime: "Dec 14 · 19:10 IST",
    gwAmt: "₹32,000.00 (INR)",
    gwRef: "mihpayid 403993715532014992",
    gwTime: "Dec 14 · 19:10 IST",
    stlAmt: "₹32,000.00 (2 batches)",
    stlRef: "UTR-63550185002 / 85411",
    stlTime: "Dec 16 · 05:30 IST",
    expectedAmt: "₹32,000.00",
    cmpGw: "₹32,000.00",
    cmpStl: "₹32,000.00",
    analysis: "Split payout across two settlement batches reconciled in full after Dec 16 CSV import.",
    occurrences: [
      {
        runId: "RUN-2026-1216-01",
        date: "Dec 16, 06:00",
        discrepancy: "Remaining ₹12,000 settled",
        status: "Resolved",
      },
    ],
    audit: [
      {
        from: "Investigating",
        to: "Resolved",
        by: "Operator (R. Sharma)",
        reason: "Second batch UTR-63550185411 confirmed full ₹32,000.00",
        time: "Dec 16, 2026 · 11:10 IST",
      },
    ],
  },
];

const PRIORITY_RANK = { Critical: 4, High: 3, Medium: 2, Low: 1 };

function formatNum(n) {
  return Number(n || 0).toLocaleString("en-IN");
}

function formatDateShort(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return (
    d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) +
    " · " +
    d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: false })
  );
}

function humanizeType(t) {
  if (!t) return "Unknown";
  return t
    .toLowerCase()
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

function capitalizeWord(s) {
  if (!s) return "";
  return s.charAt(0).toUpperCase() + s.slice(1).toLowerCase();
}

function PriorityBadge({ priority }) {
  const styles = {
    Critical: "bg-danger-tint text-danger",
    High: "bg-warning-tint text-warning",
    Medium: "bg-neutral-tint text-neutral-ink",
    Low: "bg-surface-subtle text-ink-muted border border-border",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded font-mono text-[11px] font-medium ${styles[priority] || ""}`}>
      {priority}
    </span>
  );
}

function StatusBadge({ status }) {
  const styles = {
    Open: { bg: "bg-danger-tint text-danger", dot: "bg-danger" },
    Investigating: { bg: "bg-teal-tint text-teal-accent", dot: "bg-teal-accent" },
    Resolved: { bg: "bg-success-tint text-success", dot: "bg-success" },
    Dismissed: { bg: "bg-neutral-tint text-neutral-ink", dot: "bg-neutral-ink" },
  };
  const s = styles[status] || styles.Open;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-mono text-[11px] font-medium ${s.bg}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${s.dot}`} />
      {status}
    </span>
  );
}

export default function ExceptionsPage({ onOpenMenu }) {
  const [connected, setConnected] = useState(false);
  const [overview, setOverview] = useState(null);
  const [liveExceptions, setLiveExceptions] = useState([]);

  const [searchQuery, setSearchQuery] = useState("");
  const [headerDateFilter, setHeaderDateFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [typeFilter, setTypeFilter] = useState("all");
  const [sortBy, setSortBy] = useState("updated-desc");
  const [currentPage, setCurrentPage] = useState(1);

  const [selectedExc, setSelectedExc] = useState(null);
  const [drawerHistory, setDrawerHistory] = useState([]);
  const [drawerOccurrences, setDrawerOccurrences] = useState([]);
  const [aiBanner, setAiBanner] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);

  const [actionModal, setActionModal] = useState(null); // { targetStatus, requireReason }
  const [actionReason, setActionReason] = useState("");
  const [actionError, setActionError] = useState("");
  const [actionSaving, setActionSaving] = useState(false);

  const pageSize = 6;

  const loadExceptions = useCallback(async () => {
    const res = await fetchExceptionsPageData();
    setConnected(res.connected);
    setOverview(res.overview);
    if (res.connected) {
      const mapped = res.exceptions.map((ex) => ({
        rawId: ex.id,
        id: `EXC-${String(ex.id).slice(0, 8).toUpperCase()}`,
        ref: ex.fingerprint ? ex.fingerprint.slice(0, 14) : String(ex.id).slice(0, 12),
        txId: String(ex.id).slice(0, 12),
        amountNum: 0,
        amount: "—",
        type: humanizeType(ex.exception_type),
        priority: capitalizeWord(ex.severity),
        status: capitalizeWord(ex.status),
        firstDetected: formatDateShort(ex.created_at),
        lastUpdated: formatDateShort(ex.resolved_at || ex.created_at),
        dateGroup: "today",
        description: ex.description,
        intAmt: "See reconciliation result",
        intRef: ex.fingerprint?.slice(0, 16) || "—",
        intTime: formatDateShort(ex.created_at),
        gwAmt: "—",
        gwRef: "—",
        gwTime: "—",
        stlAmt: "—",
        stlRef: "—",
        stlTime: "—",
        expectedAmt: "—",
        cmpGw: "—",
        cmpStl: "—",
        analysis: ex.description,
        occurrences: [],
        audit: [],
      }));
      setLiveExceptions(mapped);
    }
  }, []);

  useEffect(() => {
    loadExceptions();
  }, [loadExceptions]);

  const exceptionsList = connected ? liveExceptions : DEMO_EXCEPTIONS;

  const kpis = useMemo(() => {
    if (!connected || !overview?.exceptions) {
      return {
        total: 120,
        open: 68,
        openPct: "56.7%",
        investigating: 24,
        investigatingPct: "20.0%",
        resolved: 28,
        resolvedPct: "23.3%",
        highCrit: "14 Critical · 26 High priority",
      };
    }
    const e = overview.exceptions;
    const total = e.total_exceptions || 0;
    const open = e.open_exceptions || 0;
    const investigating = e.investigating_exceptions || 0;
    const resolved = e.resolved_exceptions || 0;
    const sev = e.severity_distribution || {};
    const pct = (n) => (total > 0 ? ((n / total) * 100).toFixed(1) + "%" : "0.0%");

    return {
      total,
      open,
      openPct: pct(open),
      investigating,
      investigatingPct: pct(investigating),
      resolved,
      resolvedPct: pct(resolved),
      highCrit: `${sev.CRITICAL || 0} Critical · ${sev.HIGH || 0} High priority`,
    };
  }, [connected, overview]);

  const hasActiveFilters =
    Boolean(searchQuery.trim()) ||
    statusFilter !== "all" ||
    priorityFilter !== "all" ||
    typeFilter !== "all" ||
    headerDateFilter !== "all";

  const filteredList = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    let list = exceptionsList.filter((item) => {
      if (
        q &&
        !item.id.toLowerCase().includes(q) &&
        !item.ref.toLowerCase().includes(q) &&
        !item.txId.toLowerCase().includes(q)
      ) {
        return false;
      }
      if (statusFilter !== "all" && item.status !== statusFilter) return false;
      if (priorityFilter !== "all" && item.priority !== priorityFilter) return false;
      if (typeFilter !== "all" && item.type !== typeFilter) return false;
      if (headerDateFilter === "today" && item.dateGroup !== "today") return false;
      if (headerDateFilter === "7d" && item.dateGroup === "all") return false;
      return true;
    });

    if (sortBy === "priority-desc") {
      list = [...list].sort(
        (a, b) => (PRIORITY_RANK[b.priority] || 0) - (PRIORITY_RANK[a.priority] || 0)
      );
    } else if (sortBy === "amount-desc") {
      list = [...list].sort((a, b) => b.amountNum - a.amountNum);
    } else if (sortBy === "detected-asc") {
      list = [...list].reverse();
    }
    return list;
  }, [exceptionsList, searchQuery, statusFilter, priorityFilter, typeFilter, headerDateFilter, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filteredList.length / pageSize));
  const safePage = Math.min(currentPage, totalPages);
  const startIdx = (safePage - 1) * pageSize;
  const pagedList = filteredList.slice(startIdx, startIdx + pageSize);

  const openDrawer = async (item) => {
    setSelectedExc(item);
    setAiBanner(null);
    if (connected && item.rawId) {
      const details = await fetchExceptionDetails(item.rawId);
      setDrawerHistory(
        details.history.map((h) => ({
          from: h.old_status ? capitalizeWord(h.old_status) : "—",
          to: capitalizeWord(h.new_status),
          by: h.changed_by,
          reason: h.notes || "Status transition recorded",
          time: formatDateShort(h.created_at),
        }))
      );
      setDrawerOccurrences(
        details.occurrences.map((o) => ({
          runId: `RES-${String(o.reconciliation_result_id).slice(0, 8).toUpperCase()}`,
          date: formatDateShort(o.detected_at),
          discrepancy: item.type,
          status: item.status,
        }))
      );
    } else {
      setDrawerHistory(item.audit || []);
      setDrawerOccurrences(item.occurrences || []);
    }
  };

  const handleStartAiInvestigation = async () => {
    if (!selectedExc) return;
    if (!connected || !selectedExc.rawId) {
      setAiBanner({
        type: "info",
        title: "AI Investigation Queued (Demo Preview)",
        text: "LangGraph investigation workflow will trace PayU & Settlement CSV evidence once connected to backend.",
      });
      return;
    }
    setAiLoading(true);
    setAiBanner(null);
    try {
      const run = await startExceptionInvestigation(selectedExc.rawId);
      setAiBanner({
        type: "info",
        title: `AI Investigation ${run.status} (${String(run.id).slice(0, 8)})`,
        text: run.root_cause || "Investigation completed and saved for human review.",
      });
    } catch (err) {
      setAiBanner({
        type: "error",
        title: "AI Investigation Failed",
        text: err instanceof Error ? err.message : "Could not trigger AI investigation.",
      });
    } finally {
      setAiLoading(false);
    }
  };

  const handleConfirmAction = async (e) => {
    e.preventDefault();
    if (!selectedExc || !actionModal) return;
    setActionError("");
    setActionSaving(true);
    try {
      if (connected && selectedExc.rawId) {
        await updateExceptionStatus(selectedExc.rawId, {
          status: actionModal.targetStatus.toUpperCase(),
          notes: actionReason.trim() || `Status updated to ${actionModal.targetStatus}`,
        });
        await loadExceptions();
        const updated = { ...selectedExc, status: actionModal.targetStatus };
        await openDrawer(updated);
      } else {
        selectedExc.status = actionModal.targetStatus;
        const entry = {
          from: selectedExc.status,
          to: actionModal.targetStatus,
          by: "Operator (R. Sharma)",
          reason: actionReason.trim() || `Status updated to ${actionModal.targetStatus}`,
          time: "Just now",
        };
        setDrawerHistory((prev) => [entry, ...prev]);
      }
      setActionModal(null);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to update exception.");
    } finally {
      setActionSaving(false);
    }
  };

  const resetFilters = () => {
    setSearchQuery("");
    setHeaderDateFilter("all");
    setStatusFilter("all");
    setPriorityFilter("all");
    setTypeFilter("all");
    setSortBy("updated-desc");
    setCurrentPage(1);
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
              Exceptions
            </h1>
            <p className="mt-1 text-[12px] text-ink-muted">
              Review, investigate and manage payment reconciliation discrepancies.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative hidden sm:block w-56">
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
              placeholder="Search exceptions…"
              aria-label="Quick search exceptions"
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink placeholder:text-ink-muted focus:border-ink focus:outline-none"
            />
          </div>

          <select
            value={headerDateFilter}
            onChange={(e) => {
              setHeaderDateFilter(e.target.value);
              setCurrentPage(1);
            }}
            aria-label="Filter by date range"
            className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
          >
            <option value="all">Nov 21 – Dec 20</option>
            <option value="7d">Last 7 days</option>
            <option value="today">Today (Dec 20)</option>
          </select>

          <button
            type="button"
            onClick={loadExceptions}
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

      {/* Summary KPI Cards: Unified 4-cell card matching all pages */}
      <section
        aria-label="Exception summary metrics"
        className="bg-surface border border-border rounded-card grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-border"
      >
        <div className="p-6 flex flex-col justify-between gap-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[12px] font-medium text-ink-muted">Total Exceptions</span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-neutral-tint text-neutral-ink font-mono text-[11px] font-medium tabular-nums">
              {connected ? "Live" : "+4 today"}
            </span>
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNum(kpis.total)}
            </span>
            <span className="text-[12px] text-ink-muted font-mono tabular-nums">
              All discrepancies
            </span>
          </div>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[12px] font-medium text-ink-muted">Open</span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-danger-tint text-danger font-mono text-[11px] font-medium tabular-nums">
              {kpis.openPct}
            </span>
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNum(kpis.open)}
            </span>
            <span className="text-[12px] text-ink-muted font-mono tabular-nums">
              {kpis.highCrit}
            </span>
          </div>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2.5 sm:border-t xl:border-t-0 border-border">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[12px] font-medium text-ink-muted">Investigating</span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-teal-tint text-teal-accent font-mono text-[11px] font-medium tabular-nums">
              {kpis.investigatingPct}
            </span>
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNum(kpis.investigating)}
            </span>
            <span className="text-[12px] text-ink-muted font-mono tabular-nums">
              Active investigations
            </span>
          </div>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2.5 sm:border-t xl:border-t-0 border-border">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[12px] font-medium text-ink-muted">Resolved</span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-success-tint text-success font-mono text-[11px] font-medium tabular-nums">
              {kpis.resolvedPct}
            </span>
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNum(kpis.resolved)}
            </span>
            <span className="text-[12px] text-ink-muted font-mono tabular-nums">
              Avg. 3.4 hrs
            </span>
          </div>
        </div>
      </section>

      {/* Exception Queue Table */}
      <section aria-label="Exception queue" className="bg-surface border border-border rounded-card overflow-hidden flex flex-col">
        <div className="px-5 py-4 border-b border-border flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-[14px] font-semibold text-ink">Exception Queue</h2>
            <p className="text-[12px] text-ink-muted mt-0.5">
              Select any discrepancy to inspect source records, occurrence history, and audit trail.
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
              placeholder="Search by Exception ID or Merchant Ref…"
              aria-label="Search by Exception ID or Merchant Reference"
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink placeholder:text-ink-muted focus:border-ink focus:outline-none transition-colors"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setCurrentPage(1);
              }}
              aria-label="Filter by status"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="all">Status: All</option>
              <option value="Open">Open</option>
              <option value="Investigating">Investigating</option>
              <option value="Resolved">Resolved</option>
              <option value="Dismissed">Dismissed</option>
            </select>

            <select
              value={priorityFilter}
              onChange={(e) => {
                setPriorityFilter(e.target.value);
                setCurrentPage(1);
              }}
              aria-label="Filter by priority"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="all">Priority: All</option>
              <option value="Critical">Critical</option>
              <option value="High">High</option>
              <option value="Medium">Medium</option>
              <option value="Low">Low</option>
            </select>

            <select
              value={typeFilter}
              onChange={(e) => {
                setTypeFilter(e.target.value);
                setCurrentPage(1);
              }}
              aria-label="Filter by exception type"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="all">Type: All</option>
              <option value="Missing Settlement">Missing Settlement</option>
              <option value="Amount Mismatch">Amount Mismatch</option>
              <option value="Missing Gateway">Missing Gateway</option>
              <option value="Unknown Settlement">Unknown Settlement</option>
              <option value="Duplicate Transaction">Duplicate Transaction</option>
              <option value="Status Mismatch">Status Mismatch</option>
              <option value="Partial Settlement">Partial Settlement</option>
              <option value="Delayed Settlement">Delayed Settlement</option>
            </select>

            <select
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value);
                setCurrentPage(1);
              }}
              aria-label="Sort exceptions"
              className="pl-3 pr-8 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
            >
              <option value="updated-desc">Sort: Last Updated</option>
              <option value="priority-desc">Sort: Priority (High–Low)</option>
              <option value="amount-desc">Sort: Amount (High–Low)</option>
              <option value="detected-asc">Sort: Oldest Detected</option>
            </select>
          </div>
        </div>

        <div className="w-full overflow-x-auto bg-surface">
          <table className="w-full min-w-[960px] text-left border-collapse bg-surface">
            <thead className="bg-surface">
              <tr className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                <th className="px-5 py-3 bg-surface">Exception ID</th>
                <th className="px-3 py-3 bg-surface">Transaction / Merchant Ref</th>
                <th className="px-3 py-3 text-right bg-surface">Amount</th>
                <th className="px-3 py-3 bg-surface">Exception Type</th>
                <th className="px-3 py-3 bg-surface">Priority</th>
                <th className="px-3 py-3 bg-surface">Status</th>
                <th className="px-3 py-3 bg-surface">First Detected</th>
                <th className="px-3 py-3 bg-surface">Last Updated</th>
                <th className="px-5 py-3 text-right bg-surface">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border text-[13px] bg-surface">
              {pagedList.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-5 py-8 text-center text-[13px] text-ink-muted">
                    No exceptions match the current filters.
                  </td>
                </tr>
              ) : (
                pagedList.map((item) => (
                  <tr
                    key={item.id}
                    onClick={() => openDrawer(item)}
                    className="h-11 hover:bg-surface-subtle transition-colors cursor-pointer"
                  >
                    <td className="px-5 py-2.5 font-mono text-[12px] font-medium text-ink whitespace-nowrap">
                      {item.id}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <span className="block font-mono text-[12px] text-ink">{item.ref}</span>
                      <span className="block font-mono text-[11px] text-ink-muted">{item.txId}</span>
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-[12px] font-medium text-ink tabular-nums whitespace-nowrap">
                      {item.amount}
                    </td>
                    <td className="px-3 py-2.5 text-[12px] text-ink whitespace-nowrap">{item.type}</td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <PriorityBadge priority={item.priority} />
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <StatusBadge status={item.status} />
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px] text-ink-muted tabular-nums whitespace-nowrap">
                      {item.firstDetected}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px] text-ink-muted tabular-nums whitespace-nowrap">
                      {item.lastUpdated}
                    </td>
                    <td className="px-5 py-2.5 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          openDrawer(item);
                        }}
                        className="text-[12px] font-medium text-teal-accent hover:underline cursor-pointer"
                      >
                        Review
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
            Showing {filteredList.length === 0 ? 0 : startIdx + 1}–
            {Math.min(startIdx + pageSize, filteredList.length)} of {filteredList.length}{" "}
            {connected ? "live exception records" : "illustrative demo records"}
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

      {/* Exception Details Side Panel */}
      {selectedExc && (
        <>
          <div className="fixed inset-0 bg-ink/35 z-40" onClick={() => setSelectedExc(null)} />
          <aside
            role="dialog"
            aria-modal="true"
            aria-labelledby="drawer-exc-id"
            className="fixed inset-y-0 right-0 z-50 w-full max-w-[580px] bg-surface border-l border-border flex flex-col overflow-y-auto"
          >
            <div className="px-6 py-4 border-b border-border flex items-start justify-between gap-4 sticky top-0 bg-surface z-10">
              <div>
                <div className="flex items-center gap-2">
                  <span id="drawer-exc-id" className="font-mono text-[16px] font-medium text-ink">
                    {selectedExc.id}
                  </span>
                  <PriorityBadge priority={selectedExc.priority} />
                  <StatusBadge status={selectedExc.status} />
                </div>
                <p className="text-[12px] text-ink-muted mt-1">
                  {selectedExc.type} · Ref {selectedExc.ref}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedExc(null)}
                aria-label="Close exception details"
                className="w-8 h-8 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink flex items-center justify-center shrink-0 cursor-pointer"
              >
                <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                  close
                </span>
              </button>
            </div>

            <div className="px-6 py-3 bg-surface-subtle border-b border-border flex flex-wrap items-center justify-between gap-2">
              <button
                type="button"
                disabled={aiLoading}
                onClick={handleStartAiInvestigation}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-teal-accent text-white text-[12px] font-medium hover:bg-teal-accent/90 disabled:opacity-60 transition-colors cursor-pointer"
              >
                <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                  troubleshoot
                </span>
                <span>{aiLoading ? "Investigating…" : "Start AI Investigation"}</span>
              </button>

              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => {
                    setActionError("");
                    setActionReason("");
                    setActionModal({ targetStatus: "Investigating", requireReason: false });
                  }}
                  className="px-2.5 py-1.5 rounded-lg border border-border bg-surface text-[12px] font-medium text-ink hover:border-border-strong transition-colors cursor-pointer"
                >
                  Mark as Investigating
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setActionError("");
                    setActionReason("");
                    setActionModal({ targetStatus: "Resolved", requireReason: true });
                  }}
                  className="px-2.5 py-1.5 rounded-lg border border-border bg-surface text-[12px] font-medium text-success hover:border-success/40 transition-colors cursor-pointer"
                >
                  Resolve
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setActionError("");
                    setActionReason("");
                    setActionModal({ targetStatus: "Dismissed", requireReason: true });
                  }}
                  className="px-2.5 py-1.5 rounded-lg border border-border bg-surface text-[12px] font-medium text-ink-muted hover:text-ink hover:border-border-strong transition-colors cursor-pointer"
                >
                  Dismiss
                </button>
              </div>
            </div>

            {aiBanner && (
              <div
                className={`mx-6 mt-4 p-3.5 rounded-lg border flex items-start gap-2.5 text-[12px] ${
                  aiBanner.type === "error"
                    ? "border-danger/30 bg-danger-tint text-danger"
                    : "border-teal-accent/30 bg-teal-tint text-teal-accent"
                }`}
              >
                <span className="material-symbols-outlined text-[18px] mt-0.5 shrink-0" aria-hidden="true">
                  troubleshoot
                </span>
                <div>
                  <span className="font-semibold block">{aiBanner.title}</span>
                  <span className="block mt-0.5">{aiBanner.text}</span>
                </div>
              </div>
            )}

            <div className="p-6 flex flex-col gap-6">
              <section>
                <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-2.5">
                  A. Exception Overview
                </h3>
                <div className="border border-border rounded-lg bg-surface p-4 flex flex-col gap-3">
                  <p className="text-[13px] text-ink leading-relaxed">{selectedExc.description}</p>
                  <div className="grid grid-cols-2 gap-3 pt-3 border-t border-border text-[12px]">
                    <div>
                      <span className="block text-ink-muted">First Detected</span>
                      <span className="font-mono text-ink tabular-nums mt-0.5 block">
                        {selectedExc.firstDetected}
                      </span>
                    </div>
                    <div>
                      <span className="block text-ink-muted">Last Updated</span>
                      <span className="font-mono text-ink tabular-nums mt-0.5 block">
                        {selectedExc.lastUpdated}
                      </span>
                    </div>
                  </div>
                </div>
              </section>

              <section>
                <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-2.5">
                  B. Financial Transaction Information
                </h3>
                <div className="flex flex-col gap-2.5">
                  <div className="border border-border rounded-lg p-3.5 bg-surface">
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-[12px] font-semibold text-ink">Internal Payment</span>
                      <span className="font-mono text-[13px] font-medium text-ink tabular-nums">
                        {selectedExc.intAmt}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[12px] text-ink-muted font-mono">
                      <span>{selectedExc.intRef}</span>
                      <span className="tabular-nums">{selectedExc.intTime}</span>
                    </div>
                  </div>

                  <div className="border border-border rounded-lg p-3.5 bg-surface">
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-[12px] font-semibold text-ink">
                        PayU Gateway Transaction
                      </span>
                      <span className="font-mono text-[13px] font-medium text-ink tabular-nums">
                        {selectedExc.gwAmt}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[12px] text-ink-muted font-mono">
                      <span>{selectedExc.gwRef}</span>
                      <span className="tabular-nums">{selectedExc.gwTime}</span>
                    </div>
                  </div>

                  <div className="border border-border rounded-lg p-3.5 bg-surface">
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-[12px] font-semibold text-ink">Settlement Record</span>
                      <span className="font-mono text-[13px] font-medium text-ink tabular-nums">
                        {selectedExc.stlAmt}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[12px] text-ink-muted font-mono">
                      <span>{selectedExc.stlRef}</span>
                      <span className="tabular-nums">{selectedExc.stlTime}</span>
                    </div>
                  </div>
                </div>
              </section>

              <section>
                <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-2.5">
                  C. Discrepancy Analysis
                </h3>
                <div className="border border-border rounded-lg bg-surface-subtle p-4 flex flex-col gap-3">
                  <div className="grid grid-cols-3 gap-2 text-[12px] border-b border-border pb-3">
                    <div>
                      <span className="block text-ink-muted">Expected</span>
                      <span className="font-mono font-medium text-ink tabular-nums mt-0.5 block">
                        {selectedExc.expectedAmt}
                      </span>
                    </div>
                    <div>
                      <span className="block text-ink-muted">Gateway</span>
                      <span className="font-mono font-medium text-ink tabular-nums mt-0.5 block">
                        {selectedExc.cmpGw}
                      </span>
                    </div>
                    <div>
                      <span className="block text-ink-muted">Settlement</span>
                      <span className="font-mono font-medium text-ink tabular-nums mt-0.5 block">
                        {selectedExc.cmpStl}
                      </span>
                    </div>
                  </div>
                  <p className="text-[12px] text-ink leading-relaxed">{selectedExc.analysis}</p>
                </div>
              </section>

              <section>
                <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-2.5">
                  D. Occurrence History
                </h3>
                <div className="border border-border rounded-lg overflow-hidden bg-surface">
                  <table className="w-full text-left border-collapse text-[12px]">
                    <thead>
                      <tr className="border-b border-border bg-surface-subtle text-[11px] uppercase tracking-wider text-ink-muted">
                        <th className="px-3 py-2 font-medium">Run / Result</th>
                        <th className="px-3 py-2 font-medium">Detected</th>
                        <th className="px-3 py-2 font-medium">Discrepancy</th>
                        <th className="px-3 py-2 font-medium text-right">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {drawerOccurrences.length === 0 ? (
                        <tr>
                          <td colSpan={4} className="px-3 py-3 text-ink-muted">
                            No occurrence rows recorded.
                          </td>
                        </tr>
                      ) : (
                        drawerOccurrences.map((o, idx) => (
                          <tr key={idx}>
                            <td className="px-3 py-2 font-mono text-ink">{o.runId}</td>
                            <td className="px-3 py-2 font-mono text-ink-muted tabular-nums">
                              {o.date}
                            </td>
                            <td className="px-3 py-2 text-ink">{o.discrepancy}</td>
                            <td className="px-3 py-2 text-right">
                              <StatusBadge status={o.status} />
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </section>

              <section>
                <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-2.5">
                  E. Exception Audit History
                </h3>
                <ol className="border border-border rounded-lg divide-y divide-border bg-surface">
                  {drawerHistory.length === 0 ? (
                    <li className="p-3.5 text-[12px] text-ink-muted">
                      No status transitions recorded yet.
                    </li>
                  ) : (
                    drawerHistory.map((a, idx) => (
                      <li key={idx} className="p-3.5 flex flex-col gap-1">
                        <div className="flex items-center justify-between gap-2 text-[12px]">
                          <span className="font-medium text-ink">
                            {a.from} → {a.to}
                          </span>
                          <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                            {a.time}
                          </span>
                        </div>
                        <span className="text-[12px] text-ink-muted">{a.by}</span>
                        <p className="text-[12px] text-ink">{a.reason}</p>
                      </li>
                    ))
                  )}
                </ol>
              </section>
            </div>
          </aside>
        </>
      )}

      {/* Action Confirmation Modal */}
      {actionModal && (
        <>
          <div className="fixed inset-0 bg-ink/40 z-50" onClick={() => setActionModal(null)} />
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="action-modal-title"
            className="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none"
          >
            <div className="w-full max-w-[440px] bg-surface border border-border rounded-card pointer-events-auto overflow-hidden">
              <div className="px-5 py-4 border-b border-border flex items-center justify-between">
                <h2 id="action-modal-title" className="text-[15px] font-semibold text-ink">
                  {actionModal.targetStatus === "Investigating"
                    ? "Mark as Investigating"
                    : `${actionModal.targetStatus} Exception`}
                </h2>
                <button
                  type="button"
                  onClick={() => setActionModal(null)}
                  aria-label="Close confirmation dialog"
                  className="w-8 h-8 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink flex items-center justify-center cursor-pointer"
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    close
                  </span>
                </button>
              </div>
              <form onSubmit={handleConfirmAction} className="p-5 flex flex-col gap-4">
                {actionError && (
                  <div className="px-3 py-2 rounded-lg bg-danger-tint text-danger text-[12px]">
                    {actionError}
                  </div>
                )}
                <p className="text-[13px] text-ink-muted">
                  Update {selectedExc?.id} status to {actionModal.targetStatus}.
                </p>
                {actionModal.requireReason && (
                  <div>
                    <label
                      htmlFor="action-reason-input"
                      className="block text-[12px] font-medium text-ink mb-1"
                    >
                      Reason / Operator Note
                    </label>
                    <textarea
                      id="action-reason-input"
                      rows={3}
                      value={actionReason}
                      onChange={(e) => setActionReason(e.target.value)}
                      placeholder="Enter reason for audit log…"
                      className="w-full px-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink placeholder:text-ink-muted focus:border-ink focus:outline-none"
                    />
                  </div>
                )}
                <div className="flex items-center justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setActionModal(null)}
                    className="px-4 py-2 rounded-lg border border-border bg-surface text-[13px] font-medium text-ink hover:border-border-strong cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={actionSaving}
                    className="px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 disabled:opacity-60 cursor-pointer"
                  >
                    {actionSaving ? "Saving…" : "Confirm"}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
