import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  fetchOverviewDashboardData,
  triggerReconciliationRun,
} from "../api/client.js";

const SAMPLE_EXCEPTIONS = [
  {
    id: "EX-1048",
    transaction: "pay_QxT4k82LmN",
    amount: "₹48,500.00",
    type: "Missing settlement",
    priority: "High",
    status: "Investigating",
  },
  {
    id: "EX-1047",
    transaction: "pay_QxS9d17HcW",
    amount: "₹12,999.00",
    type: "Amount mismatch",
    priority: "High",
    status: "Needs review",
  },
  {
    id: "EX-1046",
    transaction: "ORD-20931",
    amount: "₹2,450.00",
    type: "Duplicate transaction",
    priority: "Medium",
    status: "Open",
  },
  {
    id: "EX-1045",
    transaction: "pay_QxR2p60VeA",
    amount: "₹7,800.00",
    type: "Partial settlement",
    priority: "Medium",
    status: "Investigating",
  },
  {
    id: "EX-1044",
    transaction: "ORD-20917",
    amount: "₹1,199.00",
    type: "Missing gateway record",
    priority: "Low",
    status: "Open",
  },
  {
    id: "EX-1043",
    transaction: "pay_QxQ7w35ZtB",
    amount: "₹3,250.00",
    type: "Status mismatch",
    priority: "Low",
    status: "Resolved",
  },
];

const SAMPLE_INVESTIGATIONS = [
  {
    id: "EX-1048",
    status: "Running",
    subtitle: "Missing settlement · calling get_payout_batch",
    progress: 65,
  },
  {
    id: "EX-1047",
    status: "Awaiting review",
    subtitle: "Amount mismatch · report ready, 5 tools used",
    progress: 100,
  },
  {
    id: "EX-1045",
    status: "Running",
    subtitle: "Partial settlement · searching payment policy",
    progress: 45,
  },
];

const SAMPLE_RUNS = [
  {
    runId: "REC-2026-1220-01",
    date: "Dec 20, 06:00",
    processed: "412",
    matched: "398",
    exceptions: "14",
    status: "Completed",
  },
  {
    runId: "REC-2026-1219-02",
    date: "Dec 19, 18:00",
    processed: "1,126",
    matched: "1,094",
    exceptions: "32",
    status: "Completed",
  },
  {
    runId: "REC-2026-1219-01",
    date: "Dec 19, 06:00",
    processed: "988",
    matched: "951",
    exceptions: "37",
    status: "Partial data",
  },
  {
    runId: "REC-2026-1218-02",
    date: "Dec 18, 18:00",
    processed: "1,204",
    matched: "1,176",
    exceptions: "28",
    status: "Completed",
  },
  {
    runId: "REC-2026-1218-01",
    date: "Dec 18, 06:00",
    processed: "—",
    matched: "—",
    exceptions: "—",
    status: "Failed",
  },
];

const SAMPLE_CHART_POINTS = [
  { label: "Nov 21", value: 94.1 },
  { label: "Nov 24", value: 94.9 },
  { label: "Nov 26", value: 95.3 },
  { label: "Nov 28", value: 94.6 },
  { label: "Dec 1", value: 95.4 },
  { label: "Dec 3", value: 96.1 },
  { label: "Dec 5", value: 95.6 },
  { label: "Dec 8", value: 96.3 },
  { label: "Dec 10", value: 96.8 },
  { label: "Dec 12", value: 96.5 },
  { label: "Dec 15", value: 97.3 },
  { label: "Dec 18", value: 96.8 },
  { label: "Dec 20", value: 96.0 },
];

function formatNumber(n) {
  return Number(n || 0).toLocaleString("en-IN");
}

function formatShortId(uuidStr, prefix) {
  if (!uuidStr) return "—";
  const str = String(uuidStr);
  if (str.startsWith(prefix)) return str;
  return `${prefix}-${str.slice(0, 6).toUpperCase()}`;
}

function formatDateShort(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

function mapSeverityToPriority(severity) {
  const s = (severity || "").toUpperCase();
  if (s === "CRITICAL" || s === "HIGH") return "High";
  if (s === "MEDIUM") return "Medium";
  return "Low";
}

function mapExceptionStatus(status) {
  const s = (status || "").toUpperCase();
  if (s === "INVESTIGATING") return "Investigating";
  if (s === "RESOLVED" || s === "DISMISSED") return "Resolved";
  return "Open";
}

function mapRunStatus(status) {
  const s = (status || "").toUpperCase();
  if (s === "COMPLETED") return "Completed";
  if (s === "RUNNING") return "Running";
  if (s === "FAILED") return "Failed";
  return "Partial data";
}

function humanizeExceptionType(t) {
  if (!t) return "Unknown";
  return t
    .toLowerCase()
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

function PriorityBars({ priority }) {
  const activeBars = priority === "High" ? 3 : priority === "Medium" ? 2 : 1;
  const activeColor =
    priority === "High"
      ? "bg-danger"
      : priority === "Medium"
      ? "bg-warning"
      : "bg-ink-muted";

  return (
    <div className="inline-flex items-center gap-1.5 text-[12px] text-ink">
      <span className="inline-flex items-end gap-[2px] h-3">
        <span className={`w-[2.5px] h-1.5 rounded-[1px] ${activeBars >= 1 ? activeColor : "bg-border"}`} />
        <span className={`w-[2.5px] h-2 rounded-[1px] ${activeBars >= 2 ? activeColor : "bg-border"}`} />
        <span className={`w-[2.5px] h-3 rounded-[1px] ${activeBars >= 3 ? activeColor : "bg-border"}`} />
      </span>
      <span>{priority}</span>
    </div>
  );
}

function StatusPill({ status }) {
  const styles = {
    Investigating: { bg: "bg-success-tint", text: "text-success", dot: "bg-success" },
    Running: { bg: "bg-success-tint", text: "text-success", dot: "bg-success" },
    Completed: { bg: "bg-success-tint", text: "text-success", dot: "bg-success" },
    Resolved: { bg: "bg-success-tint", text: "text-success", dot: "bg-success" },
    Accepted: { bg: "bg-success-tint", text: "text-success", dot: "bg-success" },
    "Needs review": { bg: "bg-warning-tint", text: "text-warning", dot: "bg-warning" },
    "Awaiting review": { bg: "bg-warning-tint", text: "text-warning", dot: "bg-warning" },
    "Partial data": { bg: "bg-warning-tint", text: "text-warning", dot: "bg-warning" },
    Open: { bg: "bg-neutral-tint", text: "text-neutral-ink", dot: "bg-neutral-ink" },
    Failed: { bg: "bg-danger-tint", text: "text-danger", dot: "bg-danger" },
    Rejected: { bg: "bg-danger-tint", text: "text-danger", dot: "bg-danger" },
  };
  const s = styles[status] ?? styles.Open;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-medium whitespace-nowrap ${s.bg} ${s.text}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${s.dot}`} />
      {status}
    </span>
  );
}

function ReconciliationRateChart({ points }) {
  const [hoveredIdx, setHoveredIdx] = useState(null);
  const safePoints =
    points && points.length >= 2
      ? points
      : points && points.length === 1
      ? [points[0], points[0]]
      : SAMPLE_CHART_POINTS;

  const width = 560;
  const height = 172;
  const padLeft = 40;
  const padRight = 22;
  const padTop = 22;
  const padBottom = 26;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const minVal = Math.min(...safePoints.map((p) => p.value), 92);
  const yMin = minVal < 92 ? Math.max(0, Math.floor(minVal / 10) * 10) : 92;
  const yMax = 100;

  const toX = (idx) => padLeft + (idx / (safePoints.length - 1)) * plotW;
  const toY = (val) => padTop + ((yMax - val) / Math.max(1, yMax - yMin)) * plotH;

  const linePath = safePoints
    .map((pt, i) => `${i === 0 ? "M" : "L"} ${toX(i).toFixed(1)} ${toY(pt.value).toFixed(1)}`)
    .join(" ");

  const areaPath = `${linePath} L ${toX(safePoints.length - 1).toFixed(1)} ${(padTop + plotH).toFixed(1)} L ${toX(0).toFixed(1)} ${(padTop + plotH).toFixed(1)} Z`;

  const targetY = toY(97);
  const activeIdx = hoveredIdx !== null ? hoveredIdx : safePoints.length - 1;
  const activePt = safePoints[activeIdx];
  const activeX = toX(activeIdx);
  const activeY = toY(activePt.value);

  const step = (yMax - yMin) / 4;
  const yTicks = [yMax, yMax - step, yMax - step * 2, yMax - step * 3, yMin].map((v) =>
    Math.round(v)
  );
  const labelStep = Math.max(1, Math.floor((safePoints.length - 1) / 4));
  const xLabelIndices = safePoints
    .map((_, idx) => idx)
    .filter((idx) => idx === 0 || idx === safePoints.length - 1 || idx % labelStep === 0);

  return (
    <div className="w-full">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-auto block select-none">
        <defs>
          <linearGradient id="reconAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#0F1419" stopOpacity="0.10" />
            <stop offset="100%" stopColor="#0F1419" stopOpacity="0.01" />
          </linearGradient>
        </defs>

        {yTicks.map((tick, i) => {
          const y = toY(tick);
          return (
            <g key={`${tick}-${i}`}>
              <line x1={padLeft} y1={y} x2={width - padRight} y2={y} stroke="#E1DFD6" strokeWidth="1" />
              <text x={padLeft - 8} y={y + 3.5} textAnchor="end" className="fill-[#6B6A63] text-[10px]">
                {tick}%
              </text>
            </g>
          );
        })}

        {97 >= yMin && (
          <>
            <line
              x1={padLeft}
              y1={targetY}
              x2={width - padRight}
              y2={targetY}
              stroke="#CFCCC0"
              strokeWidth="1"
              strokeDasharray="3 3"
            />
            <text x={padLeft + 4} y={targetY - 5} className="fill-[#6B6A63] text-[10px] font-medium">
              Target 97%
            </text>
          </>
        )}

        <path d={areaPath} fill="url(#reconAreaGrad)" />
        <path
          d={linePath}
          fill="none"
          stroke="#0F1419"
          strokeWidth="1.75"
          strokeLinejoin="round"
          strokeLinecap="round"
        />

        {safePoints.map((pt, idx) => (
          <circle
            key={`${pt.label}-${idx}`}
            cx={toX(idx)}
            cy={toY(pt.value)}
            r="8"
            fill="transparent"
            className="cursor-pointer"
            onMouseEnter={() => setHoveredIdx(idx)}
            onMouseLeave={() => setHoveredIdx(null)}
          />
        ))}

        <circle cx={activeX} cy={activeY} r="3.5" fill="#0F1419" stroke="#FFFFFF" strokeWidth="1.5" />
        <g
          transform={`translate(${Math.min(
            width - padRight - 48,
            Math.max(padLeft, activeX - 23)
          )}, ${Math.max(2, activeY - 26)})`}
        >
          <rect width="46" height="20" rx="5" fill="#0F1419" />
          <text x="23" y="13.5" textAnchor="middle" className="fill-white text-[10px] font-semibold">
            {activePt.value.toFixed(1)}%
          </text>
        </g>

        {xLabelIndices.map((idx) => (
          <text
            key={`${safePoints[idx].label}-${idx}`}
            x={toX(idx)}
            y={height - 6}
            textAnchor={idx === 0 ? "start" : idx === safePoints.length - 1 ? "end" : "middle"}
            className="fill-[#6B6A63] text-[10px]"
          >
            {safePoints[idx].label}
          </text>
        ))}
      </svg>
    </div>
  );
}

export default function OverviewPage({ onOpenMenu, onNavigate }) {
  const [searchQuery, setSearchQuery] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [banner, setBanner] = useState(null);
  const [backendData, setBackendData] = useState({
    connected: false,
    overview: null,
    payments: null,
    exceptions: null,
    investigations: null,
    runs: null,
  });

  const searchInputRef = useRef(null);

  const loadDashboard = useCallback(async () => {
    setIsLoading(true);
    try {
      const data = await fetchOverviewDashboardData();
      setBackendData(data);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    const onKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleRunReconciliation = async () => {
    setIsRunning(true);
    setBanner(null);
    try {
      const run = await triggerReconciliationRun();
      setBanner({
        type: "success",
        text: `Reconciliation run ${formatShortId(run.id, "REC")} completed (${run.matched_count}/${run.total_results} matched).`,
      });
      await loadDashboard();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Could not reach backend to run reconciliation.",
      });
    } finally {
      setIsRunning(false);
    }
  };

  const isLive = backendData.connected;

  const kpis = useMemo(() => {
    if (!isLive || !backendData.overview) {
      return {
        totalPayments: 10248,
        matched: 9842,
        matchRate: 96.0,
        unreconciled: 286,
        unreconciledRate: 2.8,
        openExceptions: 120,
        highPriority: 38,
        missingGateway: 121,
        missingSettlement: 285,
        gatewayFound: 10127,
        settlementFound: 9842,
        captured: 9611,
        failed: 301,
        refunded: 214,
        pending: 122,
        paymentTotal: 10248,
      };
    }

    const recon = backendData.overview.reconciliation;
    const exc = backendData.overview.exceptions;
    const payments = Array.isArray(backendData.payments) ? backendData.payments : [];

    const totalProcessed = recon.total_records_processed || payments.length;
    const matched = recon.matched_records || 0;
    const unreconciled = Math.max(0, totalProcessed - matched);
    const matchRate = totalProcessed > 0 ? (matched / totalProcessed) * 100 : 0;
    const unreconciledRate = totalProcessed > 0 ? (unreconciled / totalProcessed) * 100 : 0;

    const openExceptions = (exc.open_exceptions || 0) + (exc.investigating_exceptions || 0);
    const sev = exc.severity_distribution || {};
    const highPriority = (sev.HIGH || 0) + (sev.CRITICAL || 0);

    const statusCounts = payments.reduce(
      (acc, p) => {
        const st = (p.status || "").toUpperCase();
        if (st === "SUCCESS") acc.captured += 1;
        else if (st === "FAILED") acc.failed += 1;
        else if (st === "REFUNDED" || st === "PARTIALLY_REFUNDED") acc.refunded += 1;
        else acc.pending += 1;
        return acc;
      },
      { captured: 0, failed: 0, refunded: 0, pending: 0 }
    );

    const paymentTotal = payments.length || totalProcessed;
    const missingGateway = recon.missing_gateway_records || 0;
    const missingSettlement = recon.missing_settlement_records || 0;

    return {
      totalPayments: paymentTotal,
      matched,
      matchRate,
      unreconciled,
      unreconciledRate,
      openExceptions,
      highPriority,
      missingGateway,
      missingSettlement,
      gatewayFound: Math.max(0, paymentTotal - missingGateway),
      settlementFound: Math.max(0, paymentTotal - missingSettlement),
      ...statusCounts,
      paymentTotal,
    };
  }, [isLive, backendData]);

  const exceptionRows = useMemo(() => {
    if (!isLive || !Array.isArray(backendData.exceptions)) {
      return SAMPLE_EXCEPTIONS;
    }
    return backendData.exceptions.map((ex) => ({
      id: formatShortId(ex.id, "EX"),
      transaction: ex.description ? ex.description.slice(0, 22) : String(ex.id).slice(0, 12),
      amount: "—",
      type: humanizeExceptionType(ex.exception_type),
      priority: mapSeverityToPriority(ex.severity),
      status: mapExceptionStatus(ex.status),
    }));
  }, [isLive, backendData.exceptions]);

  const investigationCards = useMemo(() => {
    if (!isLive || !backendData.investigations?.items) {
      return SAMPLE_INVESTIGATIONS;
    }
    return backendData.investigations.items.map((inv) => ({
      id: formatShortId(inv.exception_id, "EX"),
      status:
        inv.status === "RUNNING"
          ? "Running"
          : inv.review_status === "PENDING"
          ? "Awaiting review"
          : inv.review_status === "ACCEPTED"
          ? "Accepted"
          : "Rejected",
      subtitle:
        inv.root_cause ||
        (inv.status === "RUNNING" ? "Agent gathering evidence..." : "Investigation completed"),
      progress: inv.status === "RUNNING" ? 60 : 100,
    }));
  }, [isLive, backendData.investigations]);

  const runRows = useMemo(() => {
    if (!isLive || !Array.isArray(backendData.runs)) {
      return SAMPLE_RUNS;
    }
    return backendData.runs.slice(0, 5).map((r) => ({
      runId: formatShortId(r.id, "REC"),
      date: formatDateShort(r.started_at),
      processed: r.status === "FAILED" ? "—" : formatNumber(r.total_results),
      matched: r.status === "FAILED" ? "—" : formatNumber(r.matched_count),
      exceptions: r.status === "FAILED" ? "—" : formatNumber(r.exception_count),
      status: mapRunStatus(r.status),
    }));
  }, [isLive, backendData.runs]);

  const chartPoints = useMemo(() => {
    if (!isLive || !Array.isArray(backendData.runs) || backendData.runs.length === 0) {
      return SAMPLE_CHART_POINTS;
    }
    const ordered = [...backendData.runs].filter((r) => r.total_results > 0).reverse();
    if (ordered.length === 0) return SAMPLE_CHART_POINTS;
    return ordered.map((r) => ({
      label: formatDateShort(r.started_at).split(",")[0],
      value: (r.matched_count / r.total_results) * 100,
    }));
  }, [isLive, backendData.runs]);

  const filteredExceptions = exceptionRows.filter((ex) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      ex.id.toLowerCase().includes(q) ||
      ex.transaction.toLowerCase().includes(q) ||
      ex.type.toLowerCase().includes(q)
    );
  });

  const lastSyncText = useMemo(() => {
    if (isLive && Array.isArray(backendData.runs) && backendData.runs[0]?.started_at) {
      return `Last reconciled ${formatDateShort(backendData.runs[0].started_at)} · Live API connected`;
    }
    if (isLive) return "Live API connected · 3 sources ready";
    return "Last reconciled Dec 20, 2026 at 06:00 IST · Preview mode (Backend offline)";
  }, [isLive, backendData.runs]);

  const gatewayWidthPct =
    kpis.paymentTotal > 0 ? Math.min(100, (kpis.gatewayFound / kpis.paymentTotal) * 100) : 0;
  const settlementWidthPct =
    kpis.paymentTotal > 0 ? Math.min(100, (kpis.settlementFound / kpis.paymentTotal) * 100) : 0;

  return (
    <div className="p-5 sm:p-6 lg:p-8 flex flex-col gap-6 max-w-[1440px] w-full mx-auto">
      {/* Header */}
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
              Overview
            </h1>
            <p className="mt-1 flex items-center gap-2 text-[12px] text-ink-muted">
              <span
                className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                  isLive ? "bg-success" : "bg-warning"
                }`}
              />
              <span>{isLoading ? "Syncing with SettleIQ API…" : lastSyncText}</span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex items-center bg-surface border border-border rounded-lg px-3 py-1.5 w-full sm:w-[220px] focus-within:border-ink">
            <span
              className="material-symbols-outlined text-[16px] text-ink-muted mr-2 shrink-0"
              aria-hidden="true"
            >
              search
            </span>
            <input
              ref={searchInputRef}
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search payments, orders"
              className="w-full bg-transparent text-[13px] text-ink placeholder:text-ink-muted focus:outline-none"
            />
            <kbd className="ml-1.5 px-1.5 py-0.5 text-[10px] font-mono text-ink-muted bg-paper rounded border border-border shrink-0">
              ⌘K
            </kbd>
          </div>

          <button
            type="button"
            className="inline-flex items-center gap-2 bg-surface hover:bg-paper border border-border rounded-lg px-3 py-2 text-[13px] font-medium text-ink transition-colors"
          >
            <span className="material-symbols-outlined text-[16px] text-ink-muted" aria-hidden="true">
              calendar_today
            </span>
            <span>Nov 21 – Dec 20</span>
            <span className="material-symbols-outlined text-[16px] text-ink-muted" aria-hidden="true">
              expand_more
            </span>
          </button>

          <button
            type="button"
            disabled={isRunning}
            onClick={handleRunReconciliation}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 disabled:opacity-60 whitespace-nowrap transition-colors cursor-pointer"
          >
            <span
              className={`material-symbols-outlined text-[16px] ${isRunning ? "animate-spin" : ""}`}
              aria-hidden="true"
            >
              refresh
            </span>
            <span>{isRunning ? "Running…" : "Run reconciliation"}</span>
          </button>

          <button
            type="button"
            onClick={loadDashboard}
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

      {banner && (
        <div
          className={`flex items-center justify-between px-4 py-2.5 rounded-card border text-[12.5px] ${
            banner.type === "success"
              ? "bg-success-tint border-success/20 text-success"
              : "bg-danger-tint border-danger/20 text-danger"
          }`}
        >
          <span>{banner.text}</span>
          <button
            type="button"
            onClick={() => setBanner(null)}
            className="p-0.5 opacity-75 hover:opacity-100 cursor-pointer"
          >
            <span className="material-symbols-outlined text-[16px]">close</span>
          </button>
        </div>
      )}

      {/* 4-cell KPI Card */}
      <section className="bg-surface border border-border rounded-card grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-border">
        <div className="p-6 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Total payments</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNumber(kpis.totalPayments)}
            </span>
            <span className="inline-flex items-center px-2 py-0.5 rounded bg-success-tint text-success font-mono text-[11px] font-medium">
              +4.2%
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono">vs prior 30d</span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Successfully reconciled</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNumber(kpis.matched)}
            </span>
            <span className="inline-flex items-center px-2 py-0.5 rounded bg-success-tint text-success font-mono text-[11px] font-medium">
              {kpis.matchRate.toFixed(1)}%
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono">match rate · +0.8 pt</span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2 sm:border-t xl:border-t-0 border-border">
          <span className="text-[12px] font-medium text-ink-muted">Unreconciled</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNumber(kpis.unreconciled)}
            </span>
            <span className="inline-flex items-center px-2 py-0.5 rounded bg-neutral-tint text-neutral-ink font-mono text-[11px] font-medium">
              {kpis.unreconciledRate.toFixed(1)}%
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono">of payments · −0.6 pt</span>
        </div>

        <div className="p-6 flex flex-col justify-between gap-2 sm:border-t xl:border-t-0 border-border">
          <span className="text-[12px] font-medium text-ink-muted">Open exceptions</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {formatNumber(kpis.openExceptions)}
            </span>
            <span className="inline-flex items-center px-2 py-0.5 rounded bg-danger-tint text-danger font-mono text-[11px] font-medium">
              {formatNumber(kpis.highPriority)} high
            </span>
          </div>
          <span className="text-[12px] text-ink-muted font-mono">priority · +14 wk</span>
        </div>
      </section>

      {/* Row 2: Chart + Three-way match coverage */}
      <section className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 bg-surface border border-border rounded-card p-6 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-[14px] font-semibold text-ink">Reconciliation success rate</h2>
            <span className="text-[12px] text-ink-muted font-mono">Daily · target 97%</span>
          </div>
          <ReconciliationRateChart points={chartPoints} />
        </div>

        <div className="xl:col-span-5 bg-surface border border-border rounded-card p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-[14px] font-semibold text-ink">Three-way match coverage</h2>
              <span className="text-[12px] text-ink-muted">Records found per source</span>
            </div>

            <div className="space-y-3.5">
              <div>
                <div className="flex items-center justify-between text-[12px] mb-1.5">
                  <span className="font-medium text-ink">Application</span>
                  <span className="font-mono text-ink">{formatNumber(kpis.paymentTotal)}</span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-neutral-tint overflow-hidden">
                  <div className="h-full bg-ink rounded-full w-full" />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between text-[12px] mb-1.5">
                  <span className="font-medium text-ink">PayU gateway</span>
                  <span className="font-mono text-ink">
                    {formatNumber(kpis.gatewayFound)} ·{" "}
                    <span className="text-danger font-sans font-medium">
                      {formatNumber(kpis.missingGateway)} missing
                    </span>
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-neutral-tint overflow-hidden">
                  <div className="h-full bg-ink rounded-full" style={{ width: `${gatewayWidthPct}%` }} />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between text-[12px] mb-1.5">
                  <span className="font-medium text-ink">Settlement CSV</span>
                  <span className="font-mono text-ink">
                    {formatNumber(kpis.settlementFound)} ·{" "}
                    <span className="text-warning font-sans font-medium">
                      {formatNumber(kpis.missingSettlement)} unsettled
                    </span>
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-neutral-tint overflow-hidden">
                  <div
                    className="h-full bg-ink rounded-full"
                    style={{ width: `${settlementWidthPct}%` }}
                  />
                </div>
              </div>
            </div>
          </div>

          <div className="pt-4 mt-4 border-t border-border">
            <div className="flex items-center justify-between text-[12px] mb-2">
              <span className="font-semibold text-ink">Payment status</span>
              <span className="text-ink-muted font-mono">{formatNumber(kpis.paymentTotal)} total</span>
            </div>
            <div className="h-2 w-full rounded-full overflow-hidden flex gap-0.5 mb-3 bg-neutral-tint">
              {kpis.paymentTotal > 0 && (
                <>
                  <div
                    className="bg-ink h-full"
                    style={{ width: `${(kpis.captured / kpis.paymentTotal) * 100}%` }}
                  />
                  <div
                    className="bg-danger h-full"
                    style={{ width: `${(kpis.failed / kpis.paymentTotal) * 100}%` }}
                  />
                  <div
                    className="bg-warning h-full"
                    style={{ width: `${(kpis.refunded / kpis.paymentTotal) * 100}%` }}
                  />
                  <div
                    className="bg-border-strong h-full"
                    style={{ width: `${(kpis.pending / kpis.paymentTotal) * 100}%` }}
                  />
                </>
              )}
            </div>
            <div className="grid grid-cols-2 gap-x-6 gap-y-1.5 text-[12px]">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-ink-muted">
                  <span className="w-2 h-2 rounded-[2px] bg-ink" />
                  Captured
                </span>
                <span className="font-mono text-ink">{formatNumber(kpis.captured)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-ink-muted">
                  <span className="w-2 h-2 rounded-[2px] bg-warning" />
                  Refunded
                </span>
                <span className="font-mono text-ink">{formatNumber(kpis.refunded)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-ink-muted">
                  <span className="w-2 h-2 rounded-[2px] bg-danger" />
                  Failed
                </span>
                <span className="font-mono text-ink">{formatNumber(kpis.failed)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-ink-muted">
                  <span className="w-2 h-2 rounded-[2px] bg-border-strong" />
                  Pending
                </span>
                <span className="font-mono text-ink">{formatNumber(kpis.pending)}</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Row 3: Recent exceptions + AI investigations */}
      <section className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 bg-surface border border-border rounded-card overflow-hidden flex flex-col">
          <div className="px-5 py-4 border-b border-border flex items-center justify-between">
            <h2 className="text-[14px] font-semibold text-ink">Recent exceptions</h2>
            <button
              type="button"
              onClick={() => onNavigate("payments")}
              className="text-[12px] font-medium text-teal-accent hover:underline cursor-pointer"
            >
              View payments →
            </button>
          </div>
          <div className="w-full overflow-x-auto">
            <table className="w-full min-w-[640px] text-left border-collapse">
              <thead>
                <tr className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                  <th className="px-5 py-3">ID</th>
                  <th className="px-3 py-3">Transaction</th>
                  <th className="px-3 py-3">Amount</th>
                  <th className="px-3 py-3">Type</th>
                  <th className="px-3 py-3">Priority</th>
                  <th className="px-5 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border text-[13px]">
                {filteredExceptions.map((ex) => (
                  <tr key={ex.id} className="h-11 hover:bg-surface-subtle transition-colors">
                    <td className="px-5 font-mono text-[12px] font-medium text-ink whitespace-nowrap">
                      {ex.id}
                    </td>
                    <td className="px-3 font-mono text-[12px] text-ink-muted whitespace-nowrap">
                      {ex.transaction}
                    </td>
                    <td className="px-3 font-mono text-[12px] text-ink whitespace-nowrap">
                      {ex.amount}
                    </td>
                    <td className="px-3 text-ink whitespace-nowrap">{ex.type}</td>
                    <td className="px-3 whitespace-nowrap">
                      <PriorityBars priority={ex.priority} />
                    </td>
                    <td className="px-5 whitespace-nowrap">
                      <StatusPill status={ex.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="xl:col-span-5 bg-surface border border-border rounded-card p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-[14px] font-semibold text-ink">AI investigations</h2>
              <span className="text-[12px] text-teal-accent font-medium">Read-only agent</span>
            </div>
            <div className="space-y-3">
              {investigationCards.map((item, idx) => (
                <div
                  key={`${item.id}-${idx}`}
                  className="border border-border rounded-lg p-3.5 bg-surface-subtle"
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-mono text-[12px] font-semibold text-ink">{item.id}</span>
                    <StatusPill status={item.status} />
                  </div>
                  <p className="text-[12px] text-ink-muted mb-2 truncate">{item.subtitle}</p>
                  <div className="h-1 w-full rounded-full bg-neutral-tint overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        item.status === "Awaiting review" ? "bg-warning" : "bg-ink"
                      }`}
                      style={{ width: `${item.progress}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
          <p className="text-[11px] text-ink-muted mt-4 pt-3 border-t border-border">
            Read-only agent · every finding needs a human decision before any action.
          </p>
        </div>
      </section>

      {/* Row 4: Recent reconciliation runs */}
      <section className="bg-surface border border-border rounded-card overflow-hidden">
        <div className="px-5 py-4 border-b border-border flex items-center justify-between">
          <h2 className="text-[14px] font-semibold text-ink">Recent reconciliation runs</h2>
          <span className="text-[12px] text-ink-muted font-mono">Latest 5 runs</span>
        </div>
        <div className="w-full overflow-x-auto">
          <table className="w-full min-w-[680px] text-left border-collapse">
            <thead>
              <tr className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                <th className="px-5 py-3">Run ID</th>
                <th className="px-3 py-3">Date</th>
                <th className="px-3 py-3">Processed</th>
                <th className="px-3 py-3">Matched</th>
                <th className="px-3 py-3">Exceptions</th>
                <th className="px-5 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border text-[13px]">
              {runRows.map((run) => (
                <tr key={run.runId} className="h-11 hover:bg-surface-subtle transition-colors">
                  <td className="px-5 font-mono text-[12px] font-medium text-ink whitespace-nowrap">
                    {run.runId}
                  </td>
                  <td className="px-3 text-ink-muted whitespace-nowrap">{run.date}</td>
                  <td className="px-3 font-mono text-[12px] text-ink whitespace-nowrap">
                    {run.processed}
                  </td>
                  <td className="px-3 font-mono text-[12px] text-ink whitespace-nowrap">
                    {run.matched}
                  </td>
                  <td className="px-3 font-mono text-[12px] text-ink whitespace-nowrap">
                    {run.exceptions}
                  </td>
                  <td className="px-5 whitespace-nowrap">
                    <StatusPill status={run.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
