export default function AiEvaluationSection({ aiMetrics, confidenceBuckets, telemetry }) {
  return (
    <section aria-labelledby="sec-ai-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 id="sec-ai-title" className="text-[16px] font-semibold tracking-tight text-ink">
            3. AI Investigation Evaluation
          </h2>
          <p className="text-[12px] text-ink-muted">
            LangGraph read-only evidence agent execution health, human review decisions, and tool reliability. (Excludes Policy Assistant Q&amp;A.)
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-teal-tint text-teal-accent text-[11px] font-medium">
          Execution status tracked separately from human review
        </span>
      </div>

      {/* 4 KPI Cards */}
      <div className="bg-surface border border-border rounded-card grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-border">
        <div className="p-5 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Total Investigations</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {aiMetrics.total}
            </span>
            <span className="px-2 py-0.5 rounded bg-neutral-tint text-neutral-ink font-mono text-[11px] font-medium tabular-nums">
              Read-Only
            </span>
          </div>
          <span className="text-[11px] text-ink-muted">Agent runs triggered on exceptions</span>
        </div>

        <div className="p-5 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Completed Investigations</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {aiMetrics.completed}
            </span>
            <span className="px-2 py-0.5 rounded bg-success-tint text-success font-mono text-[11px] font-medium tabular-nums">
              {aiMetrics.completedPct}
            </span>
          </div>
          <span className="text-[11px] text-ink-muted">Execution finished with evidence brief</span>
        </div>

        <div className="p-5 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Failed Investigations</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {aiMetrics.failed}
            </span>
            <span className="px-2 py-0.5 rounded bg-danger-tint text-danger font-mono text-[11px] font-medium tabular-nums">
              {aiMetrics.failedPct}
            </span>
          </div>
          <span className="text-[11px] text-ink-muted">Tool timeout or missing source trace</span>
        </div>

        <div className="p-5 flex flex-col justify-between gap-2">
          <span className="text-[12px] font-medium text-ink-muted">Awaiting Human Review</span>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {aiMetrics.pendingReview}
            </span>
            <span className="px-2 py-0.5 rounded bg-warning-tint text-warning font-mono text-[11px] font-medium tabular-nums">
              {aiMetrics.pendingPct}
            </span>
          </div>
          <span className="text-[11px] text-ink-muted">Completed runs pending operator sign-off</span>
        </div>
      </div>

      {/* AI Evaluation Panels */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 flex flex-col gap-4">
          <div className="bg-surface border border-border rounded-card p-5 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-[14px] font-medium text-ink">Human Review Outcomes</h3>
                <p className="text-[12px] text-ink-muted">
                  Operator decisions on {aiMetrics.completed} completed investigations
                </p>
              </div>
              <span className="font-mono text-[12px] font-medium text-success tabular-nums">
                {telemetry.acceptanceRate} accepted
              </span>
            </div>
            <div className="grid grid-cols-3 gap-2.5">
              <div className="p-3 rounded-lg bg-success-tint/50 border border-success/20">
                <span className="text-[11px] font-medium text-success">Accepted</span>
                <span className="block mt-1 font-mono text-[20px] font-semibold text-ink tabular-nums">
                  {aiMetrics.accepted}
                </span>
                <span className="text-[11px] font-mono text-ink-muted">Operator approved</span>
              </div>
              <div className="p-3 rounded-lg bg-danger-tint/50 border border-danger/20">
                <span className="text-[11px] font-medium text-danger">Rejected</span>
                <span className="block mt-1 font-mono text-[20px] font-semibold text-ink tabular-nums">
                  {aiMetrics.rejected}
                </span>
                <span className="text-[11px] font-mono text-ink-muted">Operator rejected</span>
              </div>
              <div className="p-3 rounded-lg bg-warning-tint/50 border border-warning/20">
                <span className="text-[11px] font-medium text-warning">Pending Review</span>
                <span className="block mt-1 font-mono text-[20px] font-semibold text-ink tabular-nums">
                  {aiMetrics.pendingReview}
                </span>
                <span className="text-[11px] font-mono text-ink-muted">Awaiting sign-off</span>
              </div>
            </div>
          </div>

          <div className="bg-surface border border-border rounded-card p-5 flex flex-col gap-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-[14px] font-medium text-ink">Confidence Score Distribution</h3>
                <p className="text-[12px] text-ink-muted">
                  Evidence alignment score (not ground-truth accuracy)
                </p>
              </div>
              <span className="font-mono text-[12px] text-ink tabular-nums">
                Avg {telemetry.avgConfidence}
              </span>
            </div>
            <div className="flex flex-col gap-2 text-[12px]">
              {confidenceBuckets.map((b) => (
                <div key={b.label} className="flex items-center gap-3">
                  <span className="w-20 font-mono text-[11px] text-ink-muted">{b.label}</span>
                  <div className="flex-1 h-2 rounded-full bg-neutral-tint overflow-hidden">
                    <div
                      className={`h-full ${b.color} rounded-full`}
                      style={{ width: `${b.widthPct}%` }}
                    />
                  </div>
                  <span className="w-10 text-right font-mono text-[11px] text-ink tabular-nums">
                    {b.count}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Execution Time Trend & Tool Reliability */}
        <div className="lg:col-span-4 bg-surface border border-border rounded-card p-5 flex flex-col justify-between gap-4">
          <div>
            <h3 className="text-[14px] font-medium text-ink">Execution Time &amp; Tool Reliability</h3>
            <p className="text-[12px] text-ink-muted">
              Average agent latency &amp; read-only tool success
            </p>
          </div>

          <svg viewBox="0 0 340 115" className="w-full h-[115px]" role="img" aria-label="Agent latency trend">
            <line x1="30" y1="15" x2="328" y2="15" stroke="#E1DFD6" strokeWidth="1" />
            <line x1="30" y1="50" x2="328" y2="50" stroke="#E1DFD6" strokeWidth="1" />
            <line x1="30" y1="85" x2="328" y2="85" stroke="#E1DFD6" strokeWidth="1" />
            <text x="24" y="19" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="9">20s</text>
            <text x="24" y="54" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="9">15s</text>
            <text x="24" y="89" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="9">10s</text>
            <polyline fill="none" stroke="#0F1419" strokeWidth="2" points="48,38 134,46 220,54 306,60" />
            <circle cx="48" cy="38" r="2.5" fill="#0F1419" />
            <circle cx="134" cy="46" r="2.5" fill="#0F1419" />
            <circle cx="220" cy="54" r="2.5" fill="#0F1419" />
            <circle cx="306" cy="60" r="3" fill="#0B5F57" />
            <g fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="9" textAnchor="middle">
              <text x="48" y="104">Wk 1</text>
              <text x="134" y="104">Wk 2</text>
              <text x="220" y="104">Wk 3</text>
              <text x="306" y="104">Wk 4</text>
            </g>
          </svg>

          <div className="border-t border-border pt-3 flex flex-col gap-2 text-[12px]">
            <span className="font-medium text-ink">Tool Execution Success Rate</span>
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] text-ink-muted">get_payment_details</span>
              <span className="font-mono text-[11px] text-success tabular-nums">99.1%</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] text-ink-muted">get_gateway_transactions</span>
              <span className="font-mono text-[11px] text-success tabular-nums">96.4%</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] text-ink-muted">get_settlement_records</span>
              <span className="font-mono text-[11px] text-success tabular-nums">97.8%</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] text-ink-muted">search_payment_policies</span>
              <span className="font-mono text-[11px] text-warning tabular-nums">92.5%</span>
            </div>
          </div>
        </div>

        {/* Agent Telemetry */}
        <div className="lg:col-span-3 bg-surface border border-border rounded-card p-5 flex flex-col justify-between gap-4">
          <div>
            <h3 className="text-[14px] font-medium text-ink">Agent Telemetry</h3>
            <p className="text-[12px] text-ink-muted">Per-investigation averages</p>
          </div>

          <div className="flex flex-col divide-y divide-border">
            <div className="py-3 first:pt-0">
              <span className="block text-[11px] text-ink-muted">Average Investigation Duration</span>
              <span className="block mt-0.5 font-mono text-[20px] font-semibold text-ink tabular-nums">
                {telemetry.avgDuration}
              </span>
            </div>
            <div className="py-3">
              <span className="block text-[11px] text-ink-muted">Average Confidence Score</span>
              <span className="block mt-0.5 font-mono text-[20px] font-semibold text-ink tabular-nums">
                {telemetry.avgConfidence}
              </span>
            </div>
            <div className="py-3">
              <span className="block text-[11px] text-ink-muted">Average Token Usage</span>
              <span className="block mt-0.5 font-mono text-[20px] font-semibold text-ink tabular-nums">
                {telemetry.avgTokens}{" "}
                <span className="text-[12px] font-normal text-ink-muted">tokens</span>
              </span>
            </div>
            <div className="py-3 last:pb-0">
              <span className="block text-[11px] text-ink-muted">Human Acceptance Rate</span>
              <span className="block mt-0.5 font-mono text-[20px] font-semibold text-success tabular-nums">
                {telemetry.acceptanceRate}
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
