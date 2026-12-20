export default function ExceptionAnalyticsSection({
  totalExceptions,
  typeBreakdown,
  severityCounts,
  statusCounts,
}) {
  return (
    <section aria-labelledby="sec-exc-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 id="sec-exc-title" className="text-[16px] font-semibold tracking-tight text-ink">
            2. Exception Analytics
          </h2>
          <p className="text-[12px] text-ink-muted">
            Breakdown of flagged discrepancies by category, severity, workflow status, and resolution speed.
          </p>
        </div>
        <span className="text-[12px] font-mono text-ink-muted">
          Total active + closed in window: <strong className="text-ink">{totalExceptions}</strong>
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Distribution by Type */}
        <div className="lg:col-span-5 bg-surface border border-border rounded-card p-5 flex flex-col gap-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h3 className="text-[14px] font-medium text-ink">Distribution by Exception Type</h3>
              <p className="text-[12px] text-ink-muted">
                Share of {totalExceptions} flagged discrepancies
              </p>
            </div>
            <span className="text-[11px] font-mono text-ink-muted">
              {typeBreakdown.length} categories
            </span>
          </div>

          <div className="flex flex-col gap-3">
            {typeBreakdown.map((item) => (
              <div key={item.label}>
                <div className="flex items-center justify-between text-[12px] mb-1">
                  <span className="text-ink font-medium">{item.label}</span>
                  <span className="font-mono text-ink tabular-nums">
                    {item.count} <span className="text-ink-muted">({item.pct}%)</span>
                  </span>
                </div>
                <div className="w-full h-2 rounded-full bg-neutral-tint overflow-hidden">
                  <div
                    className={`h-full ${item.color} rounded-full`}
                    style={{ width: `${Math.min(100, Number(item.pct))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Severity & Status */}
        <div className="lg:col-span-3 flex flex-col gap-4">
          <div className="bg-surface border border-border rounded-card p-5 flex-1 flex flex-col justify-between gap-3">
            <h3 className="text-[14px] font-medium text-ink">By Severity</h3>
            <div className="grid grid-cols-2 gap-2.5">
              <div className="p-2.5 rounded-lg bg-surface-subtle border border-border">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-danger">
                  <span className="w-1.5 h-1.5 rounded-full bg-danger" />
                  Critical
                </span>
                <span className="block mt-1 font-mono text-[18px] font-medium text-ink tabular-nums">
                  {severityCounts.critical}
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-surface-subtle border border-border">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-warning">
                  <span className="w-1.5 h-1.5 rounded-full bg-warning" />
                  High
                </span>
                <span className="block mt-1 font-mono text-[18px] font-medium text-ink tabular-nums">
                  {severityCounts.high}
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-surface-subtle border border-border">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-teal-accent">
                  <span className="w-1.5 h-1.5 rounded-full bg-teal-accent" />
                  Medium
                </span>
                <span className="block mt-1 font-mono text-[18px] font-medium text-ink tabular-nums">
                  {severityCounts.medium}
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-surface-subtle border border-border">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-neutral-ink">
                  <span className="w-1.5 h-1.5 rounded-full bg-neutral-ink" />
                  Low
                </span>
                <span className="block mt-1 font-mono text-[18px] font-medium text-ink tabular-nums">
                  {severityCounts.low}
                </span>
              </div>
            </div>
          </div>

          <div className="bg-surface border border-border rounded-card p-5 flex-1 flex flex-col justify-between gap-3">
            <h3 className="text-[14px] font-medium text-ink">By Status</h3>
            <div className="flex flex-col gap-2 text-[12px]">
              {statusCounts.map((st) => (
                <div key={st.label} className="flex items-center justify-between">
                  <span
                    className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded font-medium text-[11px] ${st.badgeClass}`}
                  >
                    <span className={`w-1.5 h-1.5 rounded-full ${st.dotClass}`} />
                    {st.label}
                  </span>
                  <span className="font-mono text-ink tabular-nums">
                    {st.count} <span className="text-ink-muted">({st.pct}%)</span>
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Resolution Trend & Aging */}
        <div className="lg:col-span-4 bg-surface border border-border rounded-card p-5 flex flex-col justify-between gap-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 className="text-[14px] font-medium text-ink">Resolution Trend &amp; Aging</h3>
              <p className="text-[12px] text-ink-muted">Opened vs resolved exceptions</p>
            </div>
            <div className="text-right">
              <span className="block text-[11px] text-ink-muted">Avg. Time to Resolution</span>
              <span className="font-mono text-[16px] font-semibold text-ink tabular-nums">4h 18m</span>
              <span className="block font-mono text-[10px] text-success">-22m vs prior</span>
            </div>
          </div>

          <svg viewBox="0 0 340 120" className="w-full h-[120px]" role="img" aria-label="Resolution trend">
            <line x1="28" y1="16" x2="328" y2="16" stroke="#E1DFD6" strokeWidth="1" />
            <line x1="28" y1="52" x2="328" y2="52" stroke="#E1DFD6" strokeWidth="1" />
            <line x1="28" y1="88" x2="328" y2="88" stroke="#E1DFD6" strokeWidth="1" />
            <text x="22" y="20" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="9">40</text>
            <text x="22" y="56" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="9">20</text>
            <text x="22" y="92" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="9">0</text>
            <polyline fill="none" stroke="#137A3F" strokeWidth="2" points="48,68 134,54 220,42 306,28" />
            <polyline fill="none" stroke="#A15C07" strokeWidth="2" strokeDasharray="3 3" points="48,46 134,50 220,58 306,62" />
            <g fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="9" textAnchor="middle">
              <text x="48" y="108">Wk 1</text>
              <text x="134" y="108">Wk 2</text>
              <text x="220" y="108">Wk 3</text>
              <text x="306" y="108">Wk 4</text>
            </g>
          </svg>

          <div className="border-t border-border pt-3">
            <div className="flex items-center justify-between text-[12px] mb-2">
              <span className="font-medium text-ink">Open Queue Aging</span>
              <span className="font-mono text-[11px] text-ink-muted">Active breakdown</span>
            </div>
            <div className="grid grid-cols-4 gap-2 text-center">
              <div className="p-2 rounded-lg bg-surface-subtle border border-border">
                <span className="block text-[10px] font-mono text-ink-muted">&lt; 24h</span>
                <span className="block mt-0.5 font-mono text-[14px] font-semibold text-ink tabular-nums">19</span>
              </div>
              <div className="p-2 rounded-lg bg-surface-subtle border border-border">
                <span className="block text-[10px] font-mono text-ink-muted">1–3d</span>
                <span className="block mt-0.5 font-mono text-[14px] font-semibold text-ink tabular-nums">15</span>
              </div>
              <div className="p-2 rounded-lg bg-surface-subtle border border-border">
                <span className="block text-[10px] font-mono text-ink-muted">3–7d</span>
                <span className="block mt-0.5 font-mono text-[14px] font-semibold text-warning tabular-nums">9</span>
              </div>
              <div className="p-2 rounded-lg bg-surface-subtle border border-border">
                <span className="block text-[10px] font-mono text-ink-muted">&gt; 7d</span>
                <span className="block mt-0.5 font-mono text-[14px] font-semibold text-danger tabular-nums">4</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
