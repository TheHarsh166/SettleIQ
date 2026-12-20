import { useEffect, useRef, useState } from "react";

export default function TopBarActions({
  shellData,
  operatorName,
  onNavigate,
  onRefresh,
}) {
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const containerRef = useRef(null);

  useEffect(() => {
    const onDocClick = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setNotifOpen(false);
        setProfileOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const initials = (operatorName || "RS")
    .split(/\s+/)
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const alertCount =
    (shellData?.recentExceptions?.length || 0) + (shellData?.pendingReviews?.length || 0);

  return (
    <div ref={containerRef} className="relative flex items-center gap-2">
      {/* Notifications Bell */}
      <div className="relative">
        <button
          type="button"
          onClick={() => {
            setNotifOpen((v) => !v);
            setProfileOpen(false);
          }}
          aria-label="Notifications"
          className="relative inline-flex items-center justify-center w-9 h-9 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink hover:border-border-strong transition-colors cursor-pointer"
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            notifications
          </span>
          {(alertCount > 0 || !shellData?.connected) && (
            <span className="absolute top-2 right-2 w-1.5 h-1.5 rounded-full bg-danger" />
          )}
        </button>

        {notifOpen && (
          <div className="absolute right-0 mt-2 w-80 bg-surface border border-border rounded-card shadow-lg z-50 overflow-hidden">
            <div className="px-4 py-3 border-b border-border flex items-center justify-between">
              <span className="text-[12px] font-semibold text-ink">Operational Alerts</span>
              {onRefresh && (
                <button
                  type="button"
                  onClick={onRefresh}
                  className="text-[11px] text-teal-accent hover:underline cursor-pointer"
                >
                  Refresh
                </button>
              )}
            </div>
            <div className="max-h-64 overflow-y-auto divide-y divide-border text-[12px]">
              {!shellData?.connected ? (
                <div className="p-4 text-ink-muted">
                  Backend offline. Start FastAPI on <span className="font-mono">:8000</span> for live alerts.
                </div>
              ) : alertCount === 0 ? (
                <div className="p-4 text-ink-muted">All clear — no pending alerts.</div>
              ) : (
                <>
                  {(shellData.pendingReviews || []).map((inv) => (
                    <button
                      key={inv.id}
                      type="button"
                      onClick={() => {
                        setNotifOpen(false);
                        onNavigate?.("investigations");
                      }}
                      className="w-full text-left px-4 py-2.5 hover:bg-surface-subtle transition-colors cursor-pointer"
                    >
                      <span className="block font-medium text-ink">
                        AI Report Awaiting Review
                      </span>
                      <span className="block text-[11px] font-mono text-ink-muted">
                        INV-{String(inv.id).slice(0, 8).toUpperCase()}
                      </span>
                    </button>
                  ))}
                  {(shellData.recentExceptions || []).slice(0, 3).map((ex) => (
                    <button
                      key={ex.id}
                      type="button"
                      onClick={() => {
                        setNotifOpen(false);
                        onNavigate?.("exceptions");
                      }}
                      className="w-full text-left px-4 py-2.5 hover:bg-surface-subtle transition-colors cursor-pointer"
                    >
                      <span className="block font-medium text-ink">
                        {ex.exception_type} ({ex.severity})
                      </span>
                      <span className="block text-[11px] text-ink-muted truncate">
                        {ex.description}
                      </span>
                    </button>
                  ))}
                </>
              )}
            </div>
          </div>
        )}
      </div>

      {/* User Profile */}
      <div className="relative">
        <button
          type="button"
          onClick={() => {
            setProfileOpen((v) => !v);
            setNotifOpen(false);
          }}
          aria-label="Account profile"
          className="w-9 h-9 rounded-lg border border-border bg-ink text-[12px] font-semibold text-white flex items-center justify-center hover:bg-ink/90 transition-colors cursor-pointer"
        >
          {initials}
        </button>

        {profileOpen && (
          <div className="absolute right-0 mt-2 w-60 bg-surface border border-border rounded-card shadow-lg z-50 overflow-hidden">
            <div className="px-4 py-3 border-b border-border">
              <div className="text-[13px] font-semibold text-ink">{operatorName || "R. Sharma"}</div>
              <div className="text-[11px] text-ink-muted">Payment Operations · Acme Retail</div>
            </div>
            <div className="p-1.5">
              <button
                type="button"
                onClick={() => {
                  setProfileOpen(false);
                  onNavigate?.("settings");
                }}
                className="w-full text-left px-3 py-2 rounded-lg text-[12px] text-ink hover:bg-surface-subtle flex items-center gap-2 cursor-pointer"
              >
                <span className="material-symbols-outlined text-[16px] text-ink-muted" aria-hidden="true">
                  settings
                </span>
                <span>Workspace Settings</span>
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
