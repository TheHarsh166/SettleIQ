import { useCallback, useEffect, useMemo, useState } from "react";
import { fetchAnalyticsPageData } from "../api/client.js";
import AiEvaluationSection from "../components/analytics/AiEvaluationSection.jsx";
import ExceptionAnalyticsSection from "../components/analytics/ExceptionAnalyticsSection.jsx";
import ReconPerformanceSection from "../components/analytics/ReconPerformanceSection.jsx";

const DEMO_RANGE_DATA = {
  "7d": {
    label: "Window: Dec 14 – Dec 20, 2026",
    matchRate: "97.8%",
    matchDelta: "+0.4%",
    records: "46,820",
    recordsDelta: "+5.1%",
    matchedCount: "45,790",
    unmatched: "1,030",
    unmatchedDelta: "-8.4%",
    exceptions: "29",
    exceptionsDelta: "-12.1%",
    aiTotal: 14,
    aiCompleted: 12,
    aiFailed: 1,
    aiReview: 1,
  },
  "30d": {
    label: "Window: Nov 21 – Dec 20, 2026",
    matchRate: "97.4%",
    matchDelta: "+0.8%",
    records: "184,290",
    recordsDelta: "+12.4%",
    matchedCount: "179,498",
    unmatched: "4,792",
    unmatchedDelta: "-14.2%",
    exceptions: "120",
    exceptionsDelta: "-9.1%",
    aiTotal: 42,
    aiCompleted: 35,
    aiFailed: 3,
    aiReview: 4,
  },
  "90d": {
    label: "Window: Sep 22 – Dec 20, 2026",
    matchRate: "96.9%",
    matchDelta: "+1.6%",
    records: "542,610",
    recordsDelta: "+18.7%",
    matchedCount: "525,789",
    unmatched: "16,821",
    unmatchedDelta: "-19.5%",
    exceptions: "384",
    exceptionsDelta: "-14.0%",
    aiTotal: 118,
    aiCompleted: 98,
    aiFailed: 8,
    aiReview: 12,
  },
  custom: {
    label: "Window: Custom selection",
    matchRate: "97.2%",
    matchDelta: "+0.6%",
    records: "211,450",
    recordsDelta: "+9.8%",
    matchedCount: "205,530",
    unmatched: "5,920",
    unmatchedDelta: "-11.0%",
    exceptions: "142",
    exceptionsDelta: "-7.3%",
    aiTotal: 51,
    aiCompleted: 43,
    aiFailed: 3,
    aiReview: 5,
  },
};

function fmtNum(n) {
  return Number(n || 0).toLocaleString("en-IN");
}

function humanizeType(t) {
  return (t || "UNKNOWN")
    .toLowerCase()
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

export default function AnalyticsPage({ onOpenMenu }) {
  const [connected, setConnected] = useState(false);
  const [apiData, setApiData] = useState({
    overview: null,
    runs: [],
    investigations: [],
    payments: [],
    gatewayTransactions: [],
  });

  const [rangeKey, setRangeKey] = useState("30d");
  const [customFrom, setCustomFrom] = useState("2026-11-01");
  const [customTo, setCustomTo] = useState("2026-12-20");
  const [customLabel, setCustomLabel] = useState("");
  const [exportBanner, setExportBanner] = useState(false);

  const loadAnalytics = useCallback(async () => {
    const res = await fetchAnalyticsPageData();
    setConnected(res.connected);
    if (res.connected) {
      setApiData({
        overview: res.overview,
        runs: res.runs,
        investigations: res.investigations,
        payments: res.payments,
        gatewayTransactions: res.gatewayTransactions,
      });
    }
  }, []);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const demo = DEMO_RANGE_DATA[rangeKey] || DEMO_RANGE_DATA["30d"];
  const periodLabel =
    rangeKey === "custom" && customLabel ? customLabel : demo.label;

  const reconMetrics = useMemo(() => {
    if (!connected || !apiData.overview?.reconciliation) {
      return demo;
    }
    const r = apiData.overview.reconciliation;
    const e = apiData.overview.exceptions || {};
    const total = r.total_records_processed || 0;
    const matched = r.matched_records || 0;
    const unmatched = Math.max(0, total - matched);
    const rate = total > 0 ? ((matched / total) * 100).toFixed(1) + "%" : "0.0%";

    return {
      matchRate: rate,
      matchDelta: "Live",
      records: fmtNum(total),
      recordsDelta: `${r.total_runs || 0} runs`,
      matchedCount: fmtNum(matched),
      unmatched: fmtNum(unmatched),
      unmatchedDelta: total > 0 ? `${((unmatched / total) * 100).toFixed(1)}%` : "0.0%",
      exceptions: fmtNum(e.total_exceptions || 0),
      exceptionsDelta: `${e.open_exceptions || 0} open`,
    };
  }, [connected, apiData, demo]);

  const sourceCoverage = useMemo(() => {
    if (!connected || !apiData.overview?.reconciliation) {
      return [
        { label: "Internal Payments", pct: 99.2, count: "61,840", barColor: "bg-success" },
        { label: "PayU Gateway Txns", pct: 97.8, count: "61,510", barColor: "bg-teal-accent" },
        { label: "Settlement Records", pct: 95.1, count: "60,940", barColor: "bg-warning" },
      ];
    }
    const r = apiData.overview.reconciliation;
    const total = Math.max(1, apiData.payments.length || r.total_records_processed || 1);
    const gwCount = apiData.gatewayTransactions.length || Math.max(0, total - (r.missing_gateway_records || 0));
    const stlCount = Math.max(0, total - (r.missing_settlement_records || 0));
    const pct = (n) => Math.min(100, Number(((n / total) * 100).toFixed(1)));

    return [
      { label: "Internal Payments", pct: 100, count: fmtNum(total), barColor: "bg-success" },
      { label: "PayU Gateway Txns", pct: pct(gwCount), count: fmtNum(gwCount), barColor: "bg-teal-accent" },
      { label: "Settlement Records", pct: pct(stlCount), count: fmtNum(stlCount), barColor: "bg-warning" },
    ];
  }, [connected, apiData]);

  const exceptionAnalytics = useMemo(() => {
    if (!connected || !apiData.overview?.exceptions) {
      return {
        totalExceptions: 120,
        typeBreakdown: [
          { label: "Amount Mismatch", count: 38, pct: "31.7", color: "bg-ink" },
          { label: "Missing Settlement", count: 29, pct: "24.2", color: "bg-teal-accent" },
          { label: "Fee Discrepancy", count: 21, pct: "17.5", color: "bg-warning" },
          { label: "Duplicate Charge", count: 14, pct: "11.7", color: "bg-danger" },
          { label: "Currency / FX Drift", count: 10, pct: "8.3", color: "bg-neutral-ink" },
          { label: "Timestamp / Cutoff Lag", count: 8, pct: "6.7", color: "bg-border-strong" },
        ],
        severityCounts: { critical: 14, high: 31, medium: 48, low: 27 },
        statusCounts: [
          { label: "Open", count: 28, pct: "23.3", badgeClass: "bg-warning-tint text-warning", dotClass: "bg-warning" },
          { label: "Investigating", count: 19, pct: "15.8", badgeClass: "bg-teal-tint text-teal-accent", dotClass: "bg-teal-accent" },
          { label: "Resolved", count: 64, pct: "53.3", badgeClass: "bg-success-tint text-success", dotClass: "bg-success" },
          { label: "Dismissed", count: 9, pct: "7.5", badgeClass: "bg-neutral-tint text-neutral-ink", dotClass: "bg-neutral-ink" },
        ],
      };
    }

    const e = apiData.overview.exceptions;
    const total = e.total_exceptions || 0;
    const pct = (n) => (total > 0 ? ((n / total) * 100).toFixed(1) : "0.0");
    const colors = ["bg-ink", "bg-teal-accent", "bg-warning", "bg-danger", "bg-neutral-ink", "bg-border-strong"];

    const typeEntries = Object.entries(e.exception_type_distribution || {});
    const typeBreakdown = typeEntries.map(([k, v], i) => ({
      label: humanizeType(k),
      count: v,
      pct: pct(v),
      color: colors[i % colors.length],
    }));

    const sev = e.severity_distribution || {};
    return {
      totalExceptions: total,
      typeBreakdown:
        typeBreakdown.length > 0
          ? typeBreakdown
          : [{ label: "No exceptions yet", count: 0, pct: "0.0", color: "bg-border-strong" }],
      severityCounts: {
        critical: sev.CRITICAL || 0,
        high: sev.HIGH || 0,
        medium: sev.MEDIUM || 0,
        low: sev.LOW || 0,
      },
      statusCounts: [
        { label: "Open", count: e.open_exceptions || 0, pct: pct(e.open_exceptions || 0), badgeClass: "bg-warning-tint text-warning", dotClass: "bg-warning" },
        { label: "Investigating", count: e.investigating_exceptions || 0, pct: pct(e.investigating_exceptions || 0), badgeClass: "bg-teal-tint text-teal-accent", dotClass: "bg-teal-accent" },
        { label: "Resolved", count: e.resolved_exceptions || 0, pct: pct(e.resolved_exceptions || 0), badgeClass: "bg-success-tint text-success", dotClass: "bg-success" },
        { label: "Dismissed", count: e.dismissed_exceptions || 0, pct: pct(e.dismissed_exceptions || 0), badgeClass: "bg-neutral-tint text-neutral-ink", dotClass: "bg-neutral-ink" },
      ],
    };
  }, [connected, apiData]);

  const aiEvaluation = useMemo(() => {
    if (!connected || !apiData.investigations) {
      return {
        aiMetrics: {
          total: demo.aiTotal,
          completed: demo.aiCompleted,
          completedPct: `${((demo.aiCompleted / demo.aiTotal) * 100).toFixed(1)}%`,
          failed: demo.aiFailed,
          failedPct: `${((demo.aiFailed / demo.aiTotal) * 100).toFixed(1)}%`,
          pendingReview: demo.aiReview,
          pendingPct: `${((demo.aiReview / demo.aiTotal) * 100).toFixed(1)}%`,
          accepted: 27,
          rejected: 4,
        },
        confidenceBuckets: [
          { label: "0.90 – 1.00", count: 17, widthPct: 48, color: "bg-teal-accent" },
          { label: "0.75 – 0.89", count: 11, widthPct: 31, color: "bg-teal-accent/75" },
          { label: "0.50 – 0.74", count: 5, widthPct: 14, color: "bg-warning" },
          { label: "< 0.50", count: 2, widthPct: 6, color: "bg-danger" },
        ],
        telemetry: {
          avgDuration: "14.2s",
          avgConfidence: "0.84",
          avgTokens: "3,840",
          acceptanceRate: "88.6%",
        },
      };
    }

    const invs = apiData.investigations;
    const total = invs.length;
    const completed = invs.filter((i) => i.status === "COMPLETED").length;
    const failed = invs.filter((i) => i.status === "FAILED").length;
    const pendingReview = invs.filter(
      (i) => i.status === "COMPLETED" && i.review_status === "PENDING"
    ).length;
    const accepted = invs.filter((i) => i.review_status === "ACCEPTED").length;
    const rejected = invs.filter((i) => i.review_status === "REJECTED").length;
    const reviewed = accepted + rejected;
    const pct = (n) => (total > 0 ? ((n / total) * 100).toFixed(1) + "%" : "0.0%");

    const durations = invs.map((i) => i.duration_ms).filter((d) => typeof d === "number");
    const avgDuration =
      durations.length > 0
        ? `${(durations.reduce((a, b) => a + b, 0) / durations.length / 1000).toFixed(1)}s`
        : "—";

    const confs = invs.map((i) => Number(i.confidence)).filter((c) => !Number.isNaN(c) && c > 0);
    const avgConfidence =
      confs.length > 0 ? (confs.reduce((a, b) => a + b, 0) / confs.length).toFixed(2) : "—";

    const tokens = invs.map((i) => (i.input_tokens || 0) + (i.output_tokens || 0)).filter((t) => t > 0);
    const avgTokens =
      tokens.length > 0
        ? fmtNum(Math.round(tokens.reduce((a, b) => a + b, 0) / tokens.length))
        : "0";

    const acceptanceRate =
      reviewed > 0 ? `${((accepted / reviewed) * 100).toFixed(1)}%` : "0.0%";

    const b1 = confs.filter((c) => c >= 0.9).length;
    const b2 = confs.filter((c) => c >= 0.75 && c < 0.9).length;
    const b3 = confs.filter((c) => c >= 0.5 && c < 0.75).length;
    const b4 = confs.filter((c) => c < 0.5).length;
    const cTotal = Math.max(1, confs.length);

    return {
      aiMetrics: {
        total,
        completed,
        completedPct: pct(completed),
        failed,
        failedPct: pct(failed),
        pendingReview,
        pendingPct: pct(pendingReview),
        accepted,
        rejected,
      },
      confidenceBuckets: [
        { label: "0.90 – 1.00", count: b1, widthPct: (b1 / cTotal) * 100, color: "bg-teal-accent" },
        { label: "0.75 – 0.89", count: b2, widthPct: (b2 / cTotal) * 100, color: "bg-teal-accent/75" },
        { label: "0.50 – 0.74", count: b3, widthPct: (b3 / cTotal) * 100, color: "bg-warning" },
        { label: "< 0.50", count: b4, widthPct: (b4 / cTotal) * 100, color: "bg-danger" },
      ],
      telemetry: { avgDuration, avgConfidence, avgTokens, acceptanceRate },
    };
  }, [connected, apiData, demo]);

  const handleExportReport = () => {
    const snapshot = {
      generatedAt: new Date().toISOString(),
      mode: connected ? "live" : "demo",
      period: periodLabel,
      reconciliation: reconMetrics,
      exceptions: exceptionAnalytics,
      aiEvaluation,
    };
    const blob = new Blob([JSON.stringify(snapshot, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `settleiq-analytics-${rangeKey}.json`;
    a.click();
    URL.revokeObjectURL(url);
    setExportBanner(true);
  };

  return (
    <div className="p-5 sm:p-6 lg:p-8 flex flex-col gap-7 max-w-[1440px] w-full mx-auto">
      {/* Page Header */}
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-3 min-w-0">
          <button
            type="button"
            onClick={onOpenMenu}
            aria-label="Open navigation"
            className="lg:hidden mt-1 inline-flex items-center justify-center w-9 h-9 rounded-lg border border-border bg-surface text-ink shrink-0"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              menu
            </span>
          </button>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="font-serif text-[30px] leading-tight tracking-tight text-ink font-normal">
                Analytics &amp; Evaluation
              </h1>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-neutral-tint border border-border text-neutral-ink text-[11px] font-medium">
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    connected ? "bg-success" : "bg-warning"
                  }`}
                  aria-hidden="true"
                />
                {connected ? "Live SettleIQ Metrics" : "Illustrative Demo Data"}
              </span>
            </div>
            <p className="mt-1 text-[13px] text-ink-muted">
              Monitor reconciliation performance, exception trends, and AI investigation quality.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            className="inline-flex items-center rounded-lg border border-border bg-surface p-0.5"
            role="group"
            aria-label="Date range"
          >
            {[
              { key: "7d", label: "Last 7 days" },
              { key: "30d", label: "Last 30 days" },
              { key: "90d", label: "Last 90 days" },
              { key: "custom", label: "Custom" },
            ].map((item) => {
              const active = rangeKey === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setRangeKey(item.key)}
                  className={`px-2.5 py-1.5 rounded-md text-[12px] font-medium transition-colors cursor-pointer ${
                    active ? "bg-ink text-white" : "text-ink-muted hover:text-ink"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </div>

          <button
            type="button"
            onClick={handleExportReport}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 whitespace-nowrap transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              ios_share
            </span>
            <span>Export Report</span>
          </button>

          <button
            type="button"
            onClick={loadAnalytics}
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

      {/* Custom Date Range Bar */}
      {rangeKey === "custom" && (
        <div className="bg-surface border border-border rounded-card px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3 text-[12px]">
            <span className="font-medium text-ink">Custom reporting window:</span>
            <label className="flex items-center gap-1.5 text-ink-muted">
              <span>From</span>
              <input
                type="date"
                value={customFrom}
                onChange={(e) => setCustomFrom(e.target.value)}
                className="rounded-lg border border-border text-[12px] font-mono py-1 px-2 text-ink focus:border-teal-accent focus:outline-none"
              />
            </label>
            <label className="flex items-center gap-1.5 text-ink-muted">
              <span>To</span>
              <input
                type="date"
                value={customTo}
                onChange={(e) => setCustomTo(e.target.value)}
                className="rounded-lg border border-border text-[12px] font-mono py-1 px-2 text-ink focus:border-teal-accent focus:outline-none"
              />
            </label>
          </div>
          <button
            type="button"
            onClick={() => setCustomLabel(`Window: ${customFrom} – ${customTo}`)}
            className="px-3 py-1.5 rounded-lg border border-border bg-surface-subtle hover:bg-neutral-tint text-[12px] font-medium text-ink transition-colors cursor-pointer"
          >
            Apply Window
          </button>
        </div>
      )}

      {/* Export Confirmation Banner */}
      {exportBanner && (
        <div className="bg-teal-tint border border-teal-accent/25 rounded-card px-4 py-3 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 text-[13px] text-teal-accent">
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              check_circle
            </span>
            <span>
              <strong className="font-medium">Analytics snapshot exported.</strong> Downloaded JSON
              report for {periodLabel}.
            </span>
          </div>
          <button
            type="button"
            onClick={() => setExportBanner(false)}
            aria-label="Dismiss notice"
            className="text-teal-accent hover:text-ink p-1 cursor-pointer"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              close
            </span>
          </button>
        </div>
      )}

      {/* Section 1 */}
      <ReconPerformanceSection
        periodLabel={periodLabel}
        metrics={reconMetrics}
        sourceCoverage={sourceCoverage}
      />

      {/* Section 2 */}
      <ExceptionAnalyticsSection
        totalExceptions={exceptionAnalytics.totalExceptions}
        typeBreakdown={exceptionAnalytics.typeBreakdown}
        severityCounts={exceptionAnalytics.severityCounts}
        statusCounts={exceptionAnalytics.statusCounts}
      />

      {/* Section 3 */}
      <AiEvaluationSection
        aiMetrics={aiEvaluation.aiMetrics}
        confidenceBuckets={aiEvaluation.confidenceBuckets}
        telemetry={aiEvaluation.telemetry}
      />

      {/* Section 4: Evaluation Summary (Synthetic Dataset) */}
      <section aria-labelledby="sec-eval-title" className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 id="sec-eval-title" className="text-[16px] font-semibold tracking-tight text-ink">
              4. Evaluation Summary
            </h2>
            <p className="text-[12px] text-ink-muted">
              Offline regression benchmark run against labeled payment exception scenarios.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-surface border border-border text-ink font-mono text-[11px] font-medium">
            <span className="w-1.5 h-1.5 rounded-full bg-teal-accent" aria-hidden="true" />
            Synthetic Evaluation Dataset · v2.4
          </span>
        </div>

        <div className="bg-surface border border-border rounded-card grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-border">
          <div className="p-5 flex flex-col gap-1.5">
            <span className="text-[12px] font-medium text-ink-muted">Total Test Cases Evaluated</span>
            <span className="font-serif text-[34px] leading-none text-ink tabular-nums">150</span>
            <span className="text-[11px] text-ink-muted">Synthetic Evaluation Dataset</span>
          </div>
          <div className="p-5 flex flex-col gap-1.5">
            <span className="text-[12px] font-medium text-ink-muted">Correctly Identified Cases</span>
            <div className="flex items-baseline gap-2">
              <span className="font-serif text-[34px] leading-none text-success tabular-nums">134</span>
              <span className="font-mono text-[12px] font-medium text-success tabular-nums">89.3%</span>
            </div>
            <span className="text-[11px] text-ink-muted">Matched expected root cause</span>
          </div>
          <div className="p-5 flex flex-col gap-1.5">
            <span className="text-[12px] font-medium text-ink-muted">Incorrect or Incomplete</span>
            <div className="flex items-baseline gap-2">
              <span className="font-serif text-[34px] leading-none text-danger tabular-nums">7</span>
              <span className="font-mono text-[12px] font-medium text-danger tabular-nums">4.7%</span>
            </div>
            <span className="text-[11px] text-ink-muted">Missed evidence or wrong category</span>
          </div>
          <div className="p-5 flex flex-col gap-1.5">
            <span className="text-[12px] font-medium text-ink-muted">Requiring Human Review</span>
            <div className="flex items-baseline gap-2">
              <span className="font-serif text-[34px] leading-none text-warning tabular-nums">9</span>
              <span className="font-mono text-[12px] font-medium text-warning tabular-nums">6.0%</span>
            </div>
            <span className="text-[11px] text-ink-muted">Escalated due to low confidence</span>
          </div>
        </div>
      </section>
    </div>
  );
}
