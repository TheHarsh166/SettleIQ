export default function ReconPerformanceSection({ periodLabel, metrics, sourceCoverage }) {
  return (
    <section aria-labelledby="sec-recon-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 id="sec-recon-title" className="text-[16px] font-semibold tracking-tight text-ink">
            1. Reconciliation Performance
          </h2>
          <p className="text-[12px] text-ink-muted">
            Cross-source matching throughput across internal ledger, PayU gateway, and settlement files.
          </p>
        </div>
        <span className="text-[12px] font-mono text-ink-muted">{periodLabel}</span>
      </div>

      {/* 4 KPI Cards */}
      <div className="bg-surface border border-border rounded-card grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-border">
        <div className="p-5 flex flex-col justify-between gap-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[12px] font-medium text-ink-muted">Reconciliation Match Rate</span>
            <span
              title="Percentage of total processed records matched across all required sources"
              className="material-symbols-outlined text-[15px] text-ink-muted cursor-help"
            >
              info
            </span>
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {metrics.matchRate}
            </span>
            <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded bg-success-tint text-success font-mono text-[11px] font-medium tabular-nums">
              <span className="material-symbols-outlined text-[13px]" aria-hidden="true">
                trending_up
              </span>
              {metrics.matchDelta}
            </span>
          </div>
          <span className="text-[11px] text-ink-muted">Matched / total processed vs prior period</span>
        </div>

        <div className="p-5 flex flex-col justify-between gap-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[12px] font-medium text-ink-muted">Total Records Processed</span>
            <span
              title="Sum of internal payments, PayU gateway events, and settlement rows ingested"
              className="material-symbols-outlined text-[15px] text-ink-muted cursor-help"
            >
              info
            </span>
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {metrics.records}
            </span>
            <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded bg-neutral-tint text-neutral-ink font-mono text-[11px] font-medium tabular-nums">
              <span className="material-symbols-outlined text-[13px]" aria-hidden="true">
                trending_up
              </span>
              {metrics.recordsDelta}
            </span>
          </div>
          <span className="text-[11px] text-ink-muted">3-way ingestion volume vs prior period</span>
        </div>

        <div className="p-5 flex flex-col justify-between gap-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[12px] font-medium text-ink-muted">Unmatched Records</span>
            <span
              title="Records missing a corresponding entry in one or more reconciliation sources"
              className="material-symbols-outlined text-[15px] text-ink-muted cursor-help"
            >
              info
            </span>
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {metrics.unmatched}
            </span>
            <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded bg-success-tint text-success font-mono text-[11px] font-medium tabular-nums">
              <span className="material-symbols-outlined text-[13px]" aria-hidden="true">
                trending_down
              </span>
              {metrics.unmatchedDelta}
            </span>
          </div>
          <span className="text-[11px] text-ink-muted">Unmatched volume · lower is better</span>
        </div>

        <div className="p-5 flex flex-col justify-between gap-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[12px] font-medium text-ink-muted">Exceptions Detected</span>
            <span
              title="Actionable discrepancies flagged for operations or AI investigation"
              className="material-symbols-outlined text-[15px] text-ink-muted cursor-help"
            >
              info
            </span>
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <span className="font-serif text-[38px] leading-none text-ink tabular-nums">
              {metrics.exceptions}
            </span>
            <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded bg-warning-tint text-warning font-mono text-[11px] font-medium tabular-nums">
              <span className="material-symbols-outlined text-[13px]" aria-hidden="true">
                trending_down
              </span>
              {metrics.exceptionsDelta}
            </span>
          </div>
          <span className="text-[11px] text-ink-muted">Grouped discrepancies vs prior period</span>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Line Chart */}
        <div className="lg:col-span-5 bg-surface border border-border rounded-card p-5 flex flex-col justify-between gap-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h3 className="text-[14px] font-medium text-ink">Match Rate Over Time</h3>
              <p className="text-[12px] text-ink-muted">Daily 3-way reconciliation match percentage</p>
            </div>
            <span className="px-2 py-0.5 rounded bg-teal-tint text-teal-accent font-mono text-[11px] font-medium tabular-nums">
              Target 97.0%
            </span>
          </div>
          <div className="w-full overflow-hidden">
            <svg viewBox="0 0 420 170" className="w-full h-[170px]" role="img" aria-label="Match rate over time">
              <line x1="36" y1="20" x2="408" y2="20" stroke="#E1DFD6" strokeWidth="1" />
              <line x1="36" y1="55" x2="408" y2="55" stroke="#E1DFD6" strokeWidth="1" />
              <line x1="36" y1="90" x2="408" y2="90" stroke="#E1DFD6" strokeWidth="1" />
              <line x1="36" y1="125" x2="408" y2="125" stroke="#E1DFD6" strokeWidth="1" />
              <line x1="36" y1="55" x2="408" y2="55" stroke="#0B5F57" strokeWidth="1" strokeDasharray="4 3" opacity="0.5" />
              <text x="30" y="24" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">98%</text>
              <text x="30" y="59" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">97%</text>
              <text x="30" y="94" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">96%</text>
              <text x="30" y="129" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">95%</text>
              <polyline
                fill="none"
                stroke="#0B5F57"
                strokeWidth="2"
                strokeLinejoin="round"
                strokeLinecap="round"
                points="46,88 98,79 150,82 202,66 254,58 306,52 358,44 402,39"
              />
              <g fill="#FFFFFF" stroke="#0B5F57" strokeWidth="2">
                <circle cx="46" cy="88" r="3" />
                <circle cx="98" cy="79" r="3" />
                <circle cx="150" cy="82" r="3" />
                <circle cx="202" cy="66" r="3" />
                <circle cx="254" cy="58" r="3" />
                <circle cx="306" cy="52" r="3" />
                <circle cx="358" cy="44" r="3" />
                <circle cx="402" cy="39" r="3.5" fill="#0B5F57" />
              </g>
              <g fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10" textAnchor="middle">
                <text x="46" y="148">Nov 21</text>
                <text x="150" y="148">Nov 30</text>
                <text x="254" y="148">Dec 09</text>
                <text x="358" y="148">Dec 18</text>
              </g>
            </svg>
          </div>
          <div className="flex items-center justify-between text-[11px] text-ink-muted border-t border-border pt-3">
            <span>
              Peak: <strong className="font-mono text-ink">97.6%</strong>
            </span>
            <span>
              Current: <strong className="font-mono text-ink">{metrics.matchRate}</strong>
            </span>
          </div>
        </div>

        {/* Grouped Bar Chart */}
        <div className="lg:col-span-4 bg-surface border border-border rounded-card p-5 flex flex-col justify-between gap-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h3 className="text-[14px] font-medium text-ink">Matched vs Unmatched</h3>
              <p className="text-[12px] text-ink-muted">Weekly record volume comparison</p>
            </div>
            <div className="flex items-center gap-3 text-[11px] text-ink-muted">
              <span className="inline-flex items-center gap-1">
                <span className="w-2 h-2 rounded-sm bg-ink" />
                Matched
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2 h-2 rounded-sm bg-warning" />
                Unmatched
              </span>
            </div>
          </div>
          <div className="w-full overflow-hidden">
            <svg viewBox="0 0 340 170" className="w-full h-[170px]" role="img" aria-label="Matched vs unmatched records">
              <line x1="34" y1="20" x2="330" y2="20" stroke="#E1DFD6" strokeWidth="1" />
              <line x1="34" y1="55" x2="330" y2="55" stroke="#E1DFD6" strokeWidth="1" />
              <line x1="34" y1="90" x2="330" y2="90" stroke="#E1DFD6" strokeWidth="1" />
              <line x1="34" y1="125" x2="330" y2="125" stroke="#E1DFD6" strokeWidth="1" />
              <text x="28" y="24" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">50k</text>
              <text x="28" y="59" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">35k</text>
              <text x="28" y="94" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">20k</text>
              <text x="28" y="129" textAnchor="end" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">0</text>
              <rect x="52" y="38" width="18" height="87" rx="2" fill="#0F1419" />
              <rect x="73" y="114" width="18" height="11" rx="2" fill="#A15C07" />
              <text x="71" y="146" textAnchor="middle" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">Wk 1</text>
              <rect x="122" y="32" width="18" height="93" rx="2" fill="#0F1419" />
              <rect x="143" y="116" width="18" height="9" rx="2" fill="#A15C07" />
              <text x="141" y="146" textAnchor="middle" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">Wk 2</text>
              <rect x="192" y="28" width="18" height="97" rx="2" fill="#0F1419" />
              <rect x="213" y="117" width="18" height="8" rx="2" fill="#A15C07" />
              <text x="211" y="146" textAnchor="middle" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">Wk 3</text>
              <rect x="262" y="24" width="18" height="101" rx="2" fill="#0F1419" />
              <rect x="283" y="119" width="18" height="6" rx="2" fill="#A15C07" />
              <text x="281" y="146" textAnchor="middle" fill="#6B6A63" fontFamily="Geist Mono, monospace" fontSize="10">Wk 4</text>
            </svg>
          </div>
          <div className="flex items-center justify-between text-[11px] text-ink-muted border-t border-border pt-3">
            <span>
              Matched: <strong className="font-mono text-ink">{metrics.matchedCount}</strong>
            </span>
            <span>
              Unmatched: <strong className="font-mono text-warning">{metrics.unmatched}</strong>
            </span>
          </div>
        </div>

        {/* Source Coverage */}
        <div className="lg:col-span-3 bg-surface border border-border rounded-card p-5 flex flex-col justify-between gap-4">
          <div>
            <h3 className="text-[14px] font-medium text-ink">Source Coverage</h3>
            <p className="text-[12px] text-ink-muted">Ingestion &amp; linkage by data source</p>
          </div>

          <div className="flex flex-col gap-4">
            {sourceCoverage.map((src) => (
              <div key={src.label}>
                <div className="flex items-center justify-between text-[12px] mb-1.5">
                  <span className="font-medium text-ink">{src.label}</span>
                  <span className="font-mono text-ink tabular-nums">{src.pct}%</span>
                </div>
                <div className="w-full h-2 rounded-full bg-neutral-tint overflow-hidden">
                  <div className={`h-full ${src.barColor} rounded-full`} style={{ width: `${src.pct}%` }} />
                </div>
                <span className="block mt-1 text-[11px] font-mono text-ink-muted tabular-nums">
                  {src.count} records linked
                </span>
              </div>
            ))}
          </div>

          <div className="text-[11px] text-ink-muted border-t border-border pt-3">
            Settlement lag accounts for <strong className="font-mono text-ink">68%</strong> of unmatched rows.
          </div>
        </div>
      </div>
    </section>
  );
}
