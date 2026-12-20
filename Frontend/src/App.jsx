import { useState } from "react";
import AnalyticsPage from "./pages/AnalyticsPage.jsx";
import ExceptionsPage from "./pages/ExceptionsPage.jsx";
import InvestigationsPage from "./pages/InvestigationsPage.jsx";
import OverviewPage from "./pages/OverviewPage.jsx";
import PaymentsPage from "./pages/PaymentsPage.jsx";
import PolicyAssistantPage from "./pages/PolicyAssistantPage.jsx";
import ReconciliationPage from "./pages/ReconciliationPage.jsx";

export default function App() {
  const [activePage, setActivePage] = useState("overview");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const navigateTo = (page) => {
    setActivePage(page);
    setSidebarOpen(false);
  };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-paper text-ink">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-ink/40 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Fixed 240px Ink Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[240px] min-h-screen bg-sidebar-bg text-sidebar-text border-r border-sidebar-border flex flex-col justify-between transition-transform duration-150 shrink-0 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${sidebarOpen ? "translate-x-0" : "-translate-x-full"
          }`}
      >
        <div className="overflow-y-auto">
          {/* Brand Logo */}
          <div className="px-5 pt-5 pb-4 flex items-center gap-2.5">
            <span
              className="w-7 h-7 rounded-lg bg-mint flex items-center justify-center shrink-0"
              aria-hidden="true"
            >
              <svg width="15" height="15" viewBox="0 0 16 16" fill="none">
                <path
                  d="M3.5 8.2L6.5 11.2L12.5 4.8"
                  stroke="#0F1419"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </span>
            <span className="text-[15px] font-semibold tracking-tight text-white">SettleIQ</span>
          </div>

          {/* Workspace Switcher */}
          <div className="px-4 pb-4">
            <button
              type="button"
              className="w-full px-3 py-2 rounded-lg bg-sidebar-hover border border-sidebar-border flex items-center justify-between gap-2 text-left hover:border-sidebar-text/30 transition-colors"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="w-6 h-6 rounded bg-sidebar-active text-white text-[11px] font-semibold flex items-center justify-center shrink-0">
                  AR
                </span>
                <div className="min-w-0">
                  <span className="block text-[12px] font-medium text-white truncate">
                    Acme Retail
                  </span>
                  <span className="block text-[11px] text-sidebar-text truncate">
                    PayU · Test mode
                  </span>
                </div>
              </div>
              <span
                className="material-symbols-outlined text-[16px] text-sidebar-text shrink-0"
                aria-hidden="true"
              >
                unfold_more
              </span>
            </button>
          </div>

          {/* Primary Nav */}
          <nav aria-label="Primary" className="px-3 flex flex-col gap-1">
            <button
              type="button"
              onClick={() => navigateTo("overview")}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] transition-colors cursor-pointer ${activePage === "overview"
                ? "bg-sidebar-active text-white font-medium"
                : "text-sidebar-text hover:text-white hover:bg-sidebar-hover"
                }`}
            >
              <span
                className={`material-symbols-outlined text-[18px] ${activePage === "overview" ? "text-mint" : ""
                  }`}
                aria-hidden="true"
              >
                grid_view
              </span>
              <span>Overview</span>
            </button>

            <div className="pt-4 pb-1 px-3">
              <span className="text-[11px] font-medium uppercase tracking-wider text-sidebar-text">
                Operations
              </span>
            </div>
            <button
              type="button"
              onClick={() => navigateTo("payments")}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] transition-colors cursor-pointer ${activePage === "payments"
                ? "bg-sidebar-active text-white font-medium"
                : "text-sidebar-text hover:text-white hover:bg-sidebar-hover"
                }`}
            >
              <span
                className={`material-symbols-outlined text-[18px] ${activePage === "payments" ? "text-mint" : ""
                  }`}
                aria-hidden="true"
              >
                payments
              </span>
              <span>Payments</span>
            </button>
            <button
              type="button"
              onClick={() => navigateTo("reconciliation")}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] transition-colors cursor-pointer ${activePage === "reconciliation"
                ? "bg-sidebar-active text-white font-medium"
                : "text-sidebar-text hover:text-white hover:bg-sidebar-hover"
                }`}
            >
              <span
                className={`material-symbols-outlined text-[18px] ${activePage === "reconciliation" ? "text-mint" : ""
                  }`}
                aria-hidden="true"
              >
                compare_arrows
              </span>
              <span>Reconciliation</span>
            </button>
            <button
              type="button"
              onClick={() => navigateTo("exceptions")}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-[13px] transition-colors cursor-pointer ${activePage === "exceptions"
                ? "bg-sidebar-active text-white font-medium"
                : "text-sidebar-text hover:text-white hover:bg-sidebar-hover"
                }`}
            >
              <span className="flex items-center gap-2.5">
                <span
                  className={`material-symbols-outlined text-[18px] ${activePage === "exceptions" ? "text-mint" : ""
                    }`}
                  aria-hidden="true"
                >
                  error_outline
                </span>
                <span>Exceptions</span>
              </span>
              <span className="px-1.5 py-0.5 rounded bg-sidebar-bg text-white font-mono text-[11px] tabular-nums">
                120
              </span>
            </button>

            <div className="pt-4 pb-1 px-3">
              <span className="text-[11px] font-medium uppercase tracking-wider text-sidebar-text">
                Intelligence
              </span>
            </div>
            <button
              type="button"
              onClick={() => navigateTo("investigations")}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-[13px] transition-colors cursor-pointer ${activePage === "investigations"
                  ? "bg-sidebar-active text-white font-medium"
                  : "text-sidebar-text hover:text-white hover:bg-sidebar-hover"
                }`}
            >
              <span className="flex items-center gap-2.5">
                <span
                  className={`material-symbols-outlined text-[18px] ${activePage === "investigations" ? "text-mint" : ""
                    }`}
                  aria-hidden="true"
                >
                  troubleshoot
                </span>
                <span>AI Investigation</span>
              </span>
              <span className="px-1.5 py-0.5 rounded bg-teal-accent text-mint font-mono text-[11px] tabular-nums">
                3
              </span>
            </button>
            <button
              type="button"
              onClick={() => navigateTo("policy-assistant")}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] transition-colors cursor-pointer ${activePage === "policy-assistant"
                ? "bg-sidebar-active text-white font-medium"
                : "text-sidebar-text hover:text-white hover:bg-sidebar-hover"
                }`}
            >
              <span
                className={`material-symbols-outlined text-[18px] ${activePage === "policy-assistant" ? "text-mint" : ""
                  }`}
                aria-hidden="true"
              >
                menu_book
              </span>
              <span>Policy Assistant</span>
            </button>
            <button
              type="button"
              onClick={() => navigateTo("analytics")}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] transition-colors cursor-pointer ${
                activePage === "analytics"
                  ? "bg-sidebar-active text-white font-medium"
                  : "text-sidebar-text hover:text-white hover:bg-sidebar-hover"
              }`}
            >
              <span
                className={`material-symbols-outlined text-[18px] ${
                  activePage === "analytics" ? "text-mint" : ""
                }`}
                aria-hidden="true"
              >
                bar_chart
              </span>
              <span>Analytics</span>
            </button>
          </nav>
        </div>

        {/* Bottom Pinned Settings */}
        <div className="p-3 border-t border-sidebar-border">
          <a
            href="#settings"
            className="flex items-center gap-2.5 px-3 py-2 rounded-lg text-sidebar-text hover:text-white hover:bg-sidebar-hover text-[13px] transition-colors"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              settings
            </span>
            <span>Settings</span>
          </a>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col">
        {activePage === "payments" ? (
          <PaymentsPage onOpenMenu={() => setSidebarOpen(true)} />
        ) : activePage === "reconciliation" ? (
          <ReconciliationPage onOpenMenu={() => setSidebarOpen(true)} />
        ) : activePage === "exceptions" ? (
          <ExceptionsPage onOpenMenu={() => setSidebarOpen(true)} />
        ) : activePage === "policy-assistant" ? (
          <PolicyAssistantPage onOpenMenu={() => setSidebarOpen(true)} />
        ) : activePage === "investigations" ? (
          <InvestigationsPage onOpenMenu={() => setSidebarOpen(true)} />
        ) : activePage === "analytics" ? (
          <AnalyticsPage onOpenMenu={() => setSidebarOpen(true)} />
        ) : (
          <OverviewPage
            onOpenMenu={() => setSidebarOpen(true)}
            onNavigate={navigateTo}
          />
        )}
      </div>
    </div>
  );
}
