import { useEffect, useState } from "react";

export function ExecBadge({ status }) {
  const styles = {
    Running: { bg: "bg-teal-tint text-teal-accent", dot: "bg-teal-accent" },
    Completed: { bg: "bg-success-tint text-success", dot: "bg-success" },
    Failed: { bg: "bg-danger-tint text-danger", dot: "bg-danger" },
  };
  const s = styles[status] || styles.Running;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-mono text-[11px] font-medium whitespace-nowrap ${s.bg}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${s.dot}`} />
      {status}
    </span>
  );
}

export function ReviewBadge({ status }) {
  const styles = {
    "Pending Review": "bg-warning-tint text-warning",
    Accepted: "bg-success-tint text-success",
    Rejected: "bg-danger-tint text-danger",
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full font-mono text-[11px] font-medium whitespace-nowrap ${styles[status] || styles["Pending Review"]}`}>
      {status}
    </span>
  );
}

export default function InvestigationDetailDrawer({
  investigation,
  onClose,
  onRequestReview,
}) {
  const [activeTab, setActiveTab] = useState("report");

  useEffect(() => {
    if (investigation) {
      setActiveTab(investigation.execStatus === "Running" ? "overview" : "report");
    }
  }, [investigation?.id]);

  if (!investigation) return null;

  const canReview =
    investigation.execStatus === "Completed" &&
    investigation.reviewStatus === "Pending Review";

  return (
    <>
      <div className="fixed inset-0 bg-ink/35 z-40" onClick={onClose} />
      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="drawer-inv-id"
        className="fixed inset-y-0 right-0 z-50 w-full max-w-[640px] bg-surface border-l border-border flex flex-col overflow-y-auto"
      >
        {/* Sticky Header */}
        <div className="px-6 py-4 border-b border-border flex items-start justify-between gap-4 sticky top-0 bg-surface z-10">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span id="drawer-inv-id" className="font-mono text-[16px] font-medium text-ink">
                {investigation.id}
              </span>
              <ExecBadge status={investigation.execStatus} />
              <ReviewBadge status={investigation.reviewStatus} />
            </div>
            <p className="text-[12px] text-ink-muted mt-1">
              {investigation.excId} · {investigation.excType} · {investigation.txRef}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close investigation details"
            className="w-8 h-8 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink flex items-center justify-center shrink-0 cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              close
            </span>
          </button>
        </div>

        {/* Drawer Tabs */}
        <div className="px-6 py-3 bg-surface-subtle border-b border-border flex flex-wrap items-center gap-1.5 sticky top-[72px] z-10">
          {[
            { key: "report", label: "Report & Review" },
            { key: "evidence", label: "Evidence Collected" },
            { key: "overview", label: "Overview & Progress" },
          ].map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`px-3 py-1.5 rounded-lg text-[12px] font-medium cursor-pointer ${
                activeTab === tab.key
                  ? "bg-ink text-white"
                  : "border border-border bg-surface text-ink-muted hover:text-ink"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="p-6 flex flex-col gap-6">
          {/* TAB 1: Report & Review */}
          {activeTab === "report" && (
            <div className="flex flex-col gap-6">
              <section
                aria-label="Human review"
                className="border border-border rounded-lg bg-surface-subtle p-4 flex flex-col gap-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-[12px] font-semibold uppercase tracking-wider text-ink">
                    Human Review &amp; Oversight
                  </h3>
                  <ReviewBadge status={investigation.reviewStatus} />
                </div>

                <div className="grid grid-cols-2 gap-3 text-[12px]">
                  <div>
                    <span className="block text-ink-muted">Reviewer</span>
                    <span className="font-medium text-ink mt-0.5 block">
                      {investigation.reviewer}
                    </span>
                  </div>
                  <div>
                    <span className="block text-ink-muted">Review Timestamp</span>
                    <span className="font-mono text-ink tabular-nums mt-0.5 block">
                      {investigation.reviewTime}
                    </span>
                  </div>
                </div>

                {investigation.reviewNotes && (
                  <div className="text-[12px] text-ink bg-surface border border-border rounded-lg p-3">
                    <span className="block text-[11px] font-medium text-ink-muted mb-0.5">
                      Reviewer Notes
                    </span>
                    <p>{investigation.reviewNotes}</p>
                  </div>
                )}

                {canReview && (
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <button
                      type="button"
                      onClick={() => onRequestReview("Accepted")}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-success text-white text-[12px] font-medium hover:bg-success/90 transition-colors cursor-pointer"
                    >
                      <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                        check
                      </span>
                      <span>Accept Recommendation</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => onRequestReview("Rejected")}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-border bg-surface text-danger text-[12px] font-medium hover:border-danger/40 transition-colors cursor-pointer"
                    >
                      <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                        close
                      </span>
                      <span>Reject Recommendation</span>
                    </button>
                  </div>
                )}

                <p className="text-[11px] text-ink-muted leading-relaxed">
                  Read-only agent: Accepting a recommendation records your review decision only. It
                  does not execute refunds, modify payments, or close exceptions automatically.
                </p>
              </section>

              <section className="flex flex-col gap-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                    E. Investigation Report
                  </h3>
                  {investigation.confidence !== "—" && (
                    <span className="font-mono text-[12px] font-medium text-teal-accent">
                      Confidence: {investigation.confidence}
                    </span>
                  )}
                </div>

                <div className="border border-border rounded-lg p-4 bg-surface flex flex-col gap-4 text-[13px]">
                  <div>
                    <span className="block text-[11px] font-semibold uppercase tracking-wider text-ink-muted mb-1">
                      Investigation Summary
                    </span>
                    <p className="text-ink leading-relaxed">{investigation.summary}</p>
                  </div>

                  <div className="p-3.5 rounded-lg border border-warning/30 bg-warning-tint/40">
                    <span className="block text-[11px] font-semibold uppercase tracking-wider text-warning mb-1">
                      Possible Root Cause (AI Hypothesis — Verify Against Evidence)
                    </span>
                    <p className="text-ink leading-relaxed">{investigation.hypothesis}</p>
                  </div>

                  <div>
                    <span className="block text-[11px] font-semibold uppercase tracking-wider text-ink-muted mb-1.5">
                      Supporting Evidence (Confirmed Facts)
                    </span>
                    <ul className="flex flex-col gap-1.5 text-[12px] text-ink">
                      {investigation.supporting.map((s, idx) => (
                        <li key={idx} className="flex items-start gap-2">
                          <span
                            className="material-symbols-outlined text-[15px] text-success mt-0.5 shrink-0"
                            aria-hidden="true"
                          >
                            check_circle
                          </span>
                          <span>{s}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div>
                    <span className="block text-[11px] font-semibold uppercase tracking-wider text-ink-muted mb-1.5">
                      Missing or Conflicting Evidence
                    </span>
                    <p className="text-[12px] text-ink-muted leading-relaxed">
                      {investigation.missing}
                    </p>
                  </div>

                  <div>
                    <span className="block text-[11px] font-semibold uppercase tracking-wider text-ink-muted mb-1.5">
                      Recommended Next Actions (Advisory)
                    </span>
                    <ul className="flex flex-col gap-1.5 text-[12px] text-ink">
                      {investigation.nextActions.map((a, idx) => (
                        <li key={idx} className="flex items-start gap-2">
                          <span
                            className="material-symbols-outlined text-[15px] text-teal-accent mt-0.5 shrink-0"
                            aria-hidden="true"
                          >
                            arrow_forward
                          </span>
                          <span>{a}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="pt-3 border-t border-border grid grid-cols-1 sm:grid-cols-2 gap-3 text-[12px]">
                    <div>
                      <span className="block text-[11px] font-semibold uppercase tracking-wider text-ink-muted mb-1">
                        Source References
                      </span>
                      <p className="font-mono text-ink">{investigation.sources}</p>
                    </div>
                    <div>
                      <span className="block text-[11px] font-semibold uppercase tracking-wider text-ink-muted mb-1">
                        Investigation Limitations
                      </span>
                      <p className="text-ink-muted">{investigation.limitations}</p>
                    </div>
                  </div>
                </div>
              </section>
            </div>
          )}

          {/* TAB 2: Evidence Collected */}
          {activeTab === "evidence" && (
            <div className="flex flex-col gap-5">
              <section>
                <div className="flex items-center justify-between mb-2.5">
                  <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted">
                    C. Evidence Collected (Read-Only Facts)
                  </h3>
                  <span className="text-[11px] font-mono text-ink-muted">
                    {investigation.evidence.length} sources checked
                  </span>
                </div>
                <div className="flex flex-col gap-2.5">
                  {investigation.evidence.map((ev, idx) => (
                    <div
                      key={idx}
                      className="border border-border rounded-lg p-3.5 bg-surface flex flex-col gap-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[12px] font-semibold text-ink">{ev.type}</span>
                        <span className="font-mono text-[11px] text-ink-muted">{ev.source}</span>
                      </div>
                      <span className="font-mono text-[11px] text-teal-accent">{ev.ref}</span>
                      <p className="text-[12px] text-ink mt-0.5">{ev.finding}</p>
                    </div>
                  ))}
                </div>
              </section>

              {investigation.tools?.length > 0 && (
                <section>
                  <details className="border border-border rounded-lg bg-surface-subtle">
                    <summary className="px-4 py-3 cursor-pointer flex items-center justify-between text-[12px] font-semibold text-ink list-none">
                      <span>D. Tool Execution Details (Technical Trace)</span>
                      <span className="text-[11px] font-mono text-teal-accent">Expand</span>
                    </summary>
                    <div className="border-t border-border divide-y divide-border text-[12px]">
                      {investigation.tools.map((t, idx) => (
                        <div key={idx} className="px-4 py-2.5 flex items-center justify-between gap-3">
                          <div>
                            <span className="font-mono text-ink font-medium">{t.name}</span>
                            <span className="block text-[11px] text-ink-muted">{t.purpose}</span>
                          </div>
                          <div className="text-right">
                            <span
                              className={`font-mono text-[11px] ${
                                t.status === "Success"
                                  ? "text-success"
                                  : t.status === "Running"
                                  ? "text-teal-accent"
                                  : "text-danger"
                              }`}
                            >
                              {t.status}
                            </span>
                            <span className="block font-mono text-[11px] text-ink-muted">
                              {t.result}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </details>
                </section>
              )}
            </div>
          )}

          {/* TAB 3: Overview & Progress */}
          {activeTab === "overview" && (
            <div className="flex flex-col gap-5">
              <section>
                <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-2.5">
                  A. Investigation Overview
                </h3>
                <div className="border border-border rounded-lg p-4 bg-surface grid grid-cols-2 gap-3 text-[12px]">
                  <div>
                    <span className="block text-ink-muted">Associated Exception</span>
                    <span className="font-mono font-medium text-ink mt-0.5 block">
                      {investigation.excId}
                    </span>
                  </div>
                  <div>
                    <span className="block text-ink-muted">Exception Type</span>
                    <span className="font-medium text-ink mt-0.5 block">
                      {investigation.excType}
                    </span>
                  </div>
                  <div>
                    <span className="block text-ink-muted">Started At</span>
                    <span className="font-mono text-ink tabular-nums mt-0.5 block">
                      {investigation.startedAt}
                    </span>
                  </div>
                  <div>
                    <span className="block text-ink-muted">Completed At</span>
                    <span className="font-mono text-ink tabular-nums mt-0.5 block">
                      {investigation.completedAt}
                    </span>
                  </div>
                  <div>
                    <span className="block text-ink-muted">Duration</span>
                    <span className="font-mono text-ink tabular-nums mt-0.5 block">
                      {investigation.duration}
                    </span>
                  </div>
                  <div>
                    <span className="block text-ink-muted">Model Used</span>
                    <span className="font-mono text-ink mt-0.5 block">{investigation.model}</span>
                  </div>
                </div>
              </section>

              <section>
                <h3 className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mb-2.5">
                  B. Investigation Progress
                </h3>
                <ol className="border border-border rounded-lg divide-y divide-border bg-surface">
                  {investigation.progress.map((st, idx) => (
                    <li
                      key={idx}
                      className="px-4 py-3 flex items-center justify-between text-[12px]"
                    >
                      <span className="text-ink">
                        {idx + 1}. {st.label}
                      </span>
                      <span
                        className={`font-mono text-[11px] ${
                          st.state === "Completed"
                            ? "text-success"
                            : st.state === "Active"
                            ? "text-teal-accent"
                            : st.state === "Failed"
                            ? "text-danger"
                            : "text-ink-muted"
                        }`}
                      >
                        {st.state}
                      </span>
                    </li>
                  ))}
                </ol>
              </section>
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
