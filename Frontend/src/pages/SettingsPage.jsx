import { useCallback, useEffect, useState } from "react";
import { fetchSystemHealth } from "../api/client.js";
import TopBarActions from "../components/TopBarActions.jsx";

export default function SettingsPage({
  onOpenMenu,
  onNavigate,
  shellData,
  operatorName,
  onUpdateOperatorName,
}) {
  const [health, setHealth] = useState({
    apiHealthy: false,
    dbHealthy: false,
    apiStatus: "checking",
    dbStatus: "checking",
  });
  const [checking, setChecking] = useState(false);
  const [draftName, setDraftName] = useState(operatorName || "R. Sharma");
  const [savedNotice, setSavedNotice] = useState(false);

  const checkHealth = useCallback(async () => {
    setChecking(true);
    try {
      const res = await fetchSystemHealth();
      setHealth(res);
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  const handleSaveProfile = (e) => {
    e.preventDefault();
    onUpdateOperatorName(draftName.trim() || "R. Sharma");
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 2000);
  };

  return (
    <div className="p-5 sm:p-6 lg:p-8 flex flex-col gap-6 max-w-[1160px] w-full mx-auto">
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
          <div>
            <h1 className="font-serif text-[30px] leading-tight tracking-tight text-ink font-normal">
              Settings
            </h1>
            <p className="mt-1 text-[12px] text-ink-muted">
              Environment diagnostics, backend connectivity, and operator identity.
            </p>
          </div>
        </div>

        <TopBarActions
          shellData={shellData}
          operatorName={operatorName}
          onNavigate={onNavigate}
          onRefresh={checkHealth}
        />
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Live System Health */}
        <section className="bg-surface border border-border rounded-card p-6 flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-[14px] font-semibold text-ink">System Connectivity</h2>
              <p className="text-[12px] text-ink-muted mt-0.5">
                Live health probes against FastAPI and PostgreSQL (Neon + pgvector).
              </p>
            </div>
            <button
              type="button"
              disabled={checking}
              onClick={checkHealth}
              className="px-3 py-1.5 rounded-lg border border-border bg-surface text-[12px] font-medium text-ink hover:border-border-strong cursor-pointer"
            >
              {checking ? "Checking…" : "Re-check"}
            </button>
          </div>

          <dl className="divide-y divide-border border border-border rounded-lg text-[13px]">
            <div className="px-4 py-3 flex items-center justify-between">
              <dt className="text-ink-muted">FastAPI Backend (`/health`)</dt>
              <dd>
                <span
                  className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-mono text-[11px] font-medium ${
                    health.apiHealthy
                      ? "bg-success-tint text-success"
                      : "bg-danger-tint text-danger"
                  }`}
                >
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${
                      health.apiHealthy ? "bg-success" : "bg-danger"
                    }`}
                  />
                  {health.apiStatus}
                </span>
              </dd>
            </div>
            <div className="px-4 py-3 flex items-center justify-between">
              <dt className="text-ink-muted">Neon PostgreSQL (`/health/db`)</dt>
              <dd>
                <span
                  className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-mono text-[11px] font-medium ${
                    health.dbHealthy
                      ? "bg-success-tint text-success"
                      : "bg-danger-tint text-danger"
                  }`}
                >
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${
                      health.dbHealthy ? "bg-success" : "bg-danger"
                    }`}
                  />
                  {health.dbStatus}
                </span>
              </dd>
            </div>
            <div className="px-4 py-3 flex items-center justify-between">
              <dt className="text-ink-muted">API Base URL</dt>
              <dd className="font-mono text-[12px] text-ink">
                {import.meta.env.VITE_API_BASE_URL || "/api/v1 (Vite Proxy)"}
              </dd>
            </div>
            <div className="px-4 py-3 flex items-center justify-between">
              <dt className="text-ink-muted">Gateway Mode</dt>
              <dd className="font-mono text-[12px] text-warning">PayU · Test Mode</dd>
            </div>
          </dl>
        </section>

        {/* Operator Identity */}
        <section className="bg-surface border border-border rounded-card p-6 flex flex-col gap-4">
          <div>
            <h2 className="text-[14px] font-semibold text-ink">Operator Profile</h2>
            <p className="text-[12px] text-ink-muted mt-0.5">
              Used for audit logs and human review sign-off headers (`X-Operator-Id`).
            </p>
          </div>

          <form onSubmit={handleSaveProfile} className="flex flex-col gap-4">
            <div>
              <label
                htmlFor="operator-name-input"
                className="block text-[12px] font-medium text-ink mb-1"
              >
                Operator Display Name
              </label>
              <input
                id="operator-name-input"
                type="text"
                value={draftName}
                onChange={(e) => setDraftName(e.target.value)}
                required
                className="w-full px-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
              />
            </div>

            <div className="flex items-center justify-between pt-2">
              {savedNotice ? (
                <span className="text-[12px] text-success font-medium">
                  Saved to local preferences.
                </span>
              ) : (
                <span className="text-[11px] text-ink-muted">
                  Stored locally in browser storage.
                </span>
              )}
              <button
                type="submit"
                className="px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 cursor-pointer"
              >
                Save Profile
              </button>
            </div>
          </form>
        </section>
      </div>
    </div>
  );
}
