import { useCallback, useEffect, useRef, useState } from "react";
import {
  askPolicyQuestion,
  deletePolicy,
  fetchPolicies,
} from "../api/client.js";
import PolicyUploadModal from "../components/PolicyUploadModal.jsx";

const DEMO_DOCS = [
  {
    id: "doc-1",
    name: "Payment Settlement Policy",
    file: "Payment_Settlement_Policy_v3.pdf",
    uploadedAt: "Dec 18, 2026",
    pages: 24,
    status: "Completed",
    note: "Defines T+1 settlement windows, cut-off times, and bank holiday clearing rules.",
  },
  {
    id: "doc-2",
    name: "Refund and Cancellation Policy",
    file: "Refund_Cancellation_Policy.pdf",
    uploadedAt: "Dec 16, 2026",
    pages: 18,
    status: "Completed",
    note: "Covers full/partial refund eligibility and duplicate capture reversals.",
  },
  {
    id: "doc-3",
    name: "Gateway Transaction Guidelines",
    file: "Gateway_Transaction_Guidelines.pdf",
    uploadedAt: "Dec 15, 2026",
    pages: 31,
    status: "Completed",
    note: "Specifies PayU webhook handling and MDR/GST fee variance tolerances.",
  },
];

const DEMO_QA = {
  "What is the expected settlement timeline?": {
    answer:
      "According to the uploaded settlement policy, standard domestic captures settle on a T+1 business day window following gateway capture, provided the transaction clears before the 21:00 IST cut-off.",
    grounded: true,
    sources: [
      {
        document_name: "Payment Settlement Policy",
        page_number: 4,
        similarity_score: 0.91,
        passage:
          "Section 2.1 — Standard Settlement Window: Captured domestic UPI, card, and netbanking transactions are queued for T+1 bank settlement when captured prior to 21:00 IST.",
      },
    ],
  },
  "Under what conditions can a payment be refunded?": {
    answer:
      "Payments are eligible for full or partial refund when a duplicate gateway capture is confirmed, an order is cancelled prior to fulfillment, or a reconciliation exception verifies an unfulfilled capture.",
    grounded: true,
    sources: [
      {
        document_name: "Refund and Cancellation Policy",
        page_number: 3,
        similarity_score: 0.89,
        passage:
          "Section 1.4 — Eligible Refund Triggers: Duplicate captures confirmed in reconciliation, pre-dispatch cancellations, and verified customer overcharges must be refunded within 48 hours.",
      },
    ],
  },
  "What is the procedure for handling delayed settlements?": {
    answer:
      "Delayed settlements exceeding T+1 are flagged as Delayed Settlement exceptions. Operators verify bank clearing holidays first; if no holiday applies by T+3, escalate to the gateway settlement desk with the PayU mihpayid.",
    grounded: true,
    sources: [
      {
        document_name: "Payment Settlement Policy",
        page_number: 11,
        similarity_score: 0.87,
        passage:
          "Section 5.1 — Delayed Payout Escalation: Transactions unsettled past T+1 due to clearing holidays may be dismissed once verified; unexplained delays past T+3 require gateway escalation.",
      },
    ],
  },
};

const SUGGESTED_QUESTIONS = [
  "What is the expected settlement timeline?",
  "Under what conditions can a payment be refunded?",
  "What is the procedure for handling delayed settlements?",
];

function formatDateShort(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function capitalizeStatus(s) {
  if (!s) return "Pending";
  return s.charAt(0).toUpperCase() + s.slice(1).toLowerCase();
}

function DocStatusBadge({ status }) {
  const styles = {
    Completed: { bg: "bg-success-tint text-success", dot: "bg-success" },
    Processing: { bg: "bg-teal-tint text-teal-accent", dot: "bg-teal-accent" },
    Pending: { bg: "bg-warning-tint text-warning", dot: "bg-warning" },
    Failed: { bg: "bg-danger-tint text-danger", dot: "bg-danger" },
  };
  const s = styles[status] || styles.Pending;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-mono text-[11px] font-medium whitespace-nowrap ${s.bg}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${s.dot}`} />
      {status}
    </span>
  );
}

export default function PolicyAssistantPage({ onOpenMenu }) {
  const [activeTab, setActiveTab] = useState("ask"); // "ask" | "docs"
  const [connected, setConnected] = useState(false);
  const [documents, setDocuments] = useState([]);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [detailDoc, setDetailDoc] = useState(null);

  const [conversation, setConversation] = useState([
    { role: "user", text: "What is the expected settlement timeline?" },
    { role: "assistant", ...DEMO_QA["What is the expected settlement timeline?"] },
  ]);
  const [questionInput, setQuestionInput] = useState("");
  const [asking, setAsking] = useState(false);
  const chatEndRef = useRef(null);

  const loadPolicies = useCallback(async () => {
    try {
      const data = await fetchPolicies();
      setConnected(true);
      const mapped = (data.items || []).map((p) => ({
        id: p.id,
        name: p.document_name,
        file: `${p.document_type} · ${(p.file_size_bytes / 1024).toFixed(1)} KB`,
        uploadedAt: formatDateShort(p.created_at),
        pages: p.page_count || 0,
        status: capitalizeStatus(p.processing_status),
        note: p.error_message || `Category: ${p.document_type} · Indexed in pgvector.`,
      }));
      setDocuments(mapped);
    } catch {
      setConnected(false);
    }
  }, []);

  useEffect(() => {
    loadPolicies();
  }, [loadPolicies]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [conversation, asking]);

  const docsList = connected ? documents : DEMO_DOCS;
  const completedCount = docsList.filter((d) => d.status === "Completed").length;

  const handleAsk = async (rawQuestion) => {
    const q = (rawQuestion || "").trim();
    if (!q || asking) return;

    setConversation((prev) => [...prev, { role: "user", text: q }]);
    setAsking(true);

    try {
      if (connected) {
        const res = await askPolicyQuestion(q, 5);
        setConversation((prev) => [
          ...prev,
          {
            role: "assistant",
            answer: res.answer,
            grounded: res.grounded,
            sources: res.sources || [],
          },
        ]);
      } else {
        await new Promise((r) => setTimeout(r, 350));
        const match = DEMO_QA[q];
        if (match) {
          setConversation((prev) => [...prev, { role: "assistant", ...match }]);
        } else {
          setConversation((prev) => [
            ...prev,
            {
              role: "assistant",
              grounded: false,
              answer:
                "Backend is offline. Start FastAPI on :8000 to run live Gemini + pgvector RAG Q&A.",
              sources: [],
            },
          ]);
        }
      }
    } catch (err) {
      setConversation((prev) => [
        ...prev,
        {
          role: "assistant",
          grounded: false,
          answer: err instanceof Error ? err.message : "Failed to query policy assistant.",
          sources: [],
        },
      ]);
    } finally {
      setAsking(false);
    }
  };

  const handleDeleteDoc = async (docId) => {
    if (connected) {
      try {
        await deletePolicy(docId);
        await loadPolicies();
      } catch {
        // ignore
      }
    } else {
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
    }
  };

  return (
    <div className="p-5 sm:p-6 lg:p-8 flex flex-col gap-6 max-w-[1160px] w-full mx-auto">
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
              Policy Assistant
            </h1>
            <p className="mt-1 text-[12px] text-ink-muted">
              Ask questions about payment policies and get answers grounded in your uploaded documents.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setUploadOpen(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 whitespace-nowrap transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              upload_file
            </span>
            <span>Upload Policy</span>
          </button>
          <button
            type="button"
            onClick={loadPolicies}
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

      {/* 2-Mode Switcher Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
        <div
          role="tablist"
          aria-label="Policy Assistant views"
          className="inline-flex p-1 rounded-lg bg-neutral-tint border border-border"
        >
          <button
            role="tab"
            aria-selected={activeTab === "ask"}
            type="button"
            onClick={() => setActiveTab("ask")}
            className={`px-4 py-1.5 rounded-md text-[13px] font-medium transition-colors cursor-pointer ${
              activeTab === "ask"
                ? "bg-surface text-ink"
                : "text-ink-muted hover:text-ink"
            }`}
          >
            Ask Assistant
          </button>
          <button
            role="tab"
            aria-selected={activeTab === "docs"}
            type="button"
            onClick={() => setActiveTab("docs")}
            className={`px-4 py-1.5 rounded-md text-[13px] font-medium transition-colors cursor-pointer ${
              activeTab === "docs"
                ? "bg-surface text-ink"
                : "text-ink-muted hover:text-ink"
            }`}
          >
            Policy Documents ({docsList.length})
          </button>
        </div>

        <div className="flex items-center gap-3 text-[12px] text-ink-muted">
          <span className="inline-flex items-center gap-1.5">
            <span
              className={`w-2 h-2 rounded-full ${
                connected ? "bg-teal-accent" : "bg-warning"
              }`}
            />
            <span>
              {completedCount} policy PDFs ready for Q&amp;A
              {!connected ? " (Demo)" : ""}
            </span>
          </span>
        </div>
      </div>

      {/* VIEW 1: Ask Assistant */}
      {activeTab === "ask" && (
        <section
          aria-label="Ask Policy Assistant"
          className="bg-surface border border-border rounded-card overflow-hidden flex flex-col"
        >
          <div className="px-6 py-4 border-b border-border flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <span className="w-7 h-7 rounded-lg bg-teal-tint text-teal-accent flex items-center justify-center shrink-0">
                <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                  menu_book
                </span>
              </span>
              <div>
                <h2 className="text-[14px] font-semibold text-ink">Document-Grounded Q&amp;A</h2>
                <p className="text-[12px] text-ink-muted">
                  Every answer cites the exact policy document and page number.
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setConversation([])}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-border bg-surface text-[12px] font-medium text-ink hover:border-border-strong transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                refresh
              </span>
              <span>New chat</span>
            </button>
          </div>

          <div className="p-6 flex flex-col gap-5 bg-surface-subtle/40 min-h-[360px] max-h-[520px] overflow-y-auto">
            {conversation.length === 0 ? (
              <div className="my-auto text-center py-10 flex flex-col items-center gap-2">
                <span className="w-9 h-9 rounded-lg border border-border bg-surface flex items-center justify-center text-teal-accent">
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    menu_book
                  </span>
                </span>
                <p className="text-[13px] font-medium text-ink">Ask a policy question</p>
                <p className="text-[12px] text-ink-muted max-w-sm">
                  Pick a suggested question below or type your own to search your uploaded PDFs.
                </p>
              </div>
            ) : (
              conversation.map((msg, idx) =>
                msg.role === "user" ? (
                  <div key={idx} className="flex justify-end">
                    <div className="max-w-[78%] px-4 py-2.5 rounded-xl bg-ink text-white text-[13px] leading-relaxed">
                      {msg.text}
                    </div>
                  </div>
                ) : (
                  <div key={idx} className="flex justify-start">
                    <div className="max-w-[88%] w-full bg-surface border border-border rounded-xl p-4">
                      <p className="text-[13px] text-ink leading-relaxed whitespace-pre-line">
                        {msg.answer}
                      </p>
                      {msg.grounded && msg.sources?.length > 0 && (
                        <div className="mt-3 pt-3 border-t border-border flex flex-col gap-2">
                          <span className="text-[11px] font-medium text-ink-muted">
                            Sources ({msg.sources.length} cited):
                          </span>
                          <div className="flex flex-col gap-1.5">
                            {msg.sources.map((src, sIdx) => (
                              <details
                                key={sIdx}
                                className="border border-border rounded-lg bg-surface-subtle"
                              >
                                <summary className="px-3 py-2 cursor-pointer flex items-center justify-between gap-2 text-[12px] font-medium text-ink list-none">
                                  <span className="flex items-center gap-2">
                                    <span
                                      className="material-symbols-outlined text-[15px] text-teal-accent"
                                      aria-hidden="true"
                                    >
                                      description
                                    </span>
                                    <span>
                                      {src.document_name} — Page {src.page_number}
                                    </span>
                                  </span>
                                  <span className="text-[11px] font-mono text-teal-accent">
                                    {src.similarity_score
                                      ? `${(src.similarity_score * 100).toFixed(0)}% match`
                                      : "Expand"}
                                  </span>
                                </summary>
                                <div className="px-3 pb-3 pt-1 text-[12px] text-ink-muted border-t border-border/60 leading-relaxed">
                                  {src.passage ||
                                    `Cited from ${src.document_name}, page ${src.page_number} (chunk #${src.chunk_index ?? 0}).`}
                                </div>
                              </details>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                )
              )
            )}
            <div ref={chatEndRef} />
          </div>

          {asking && (
            <div className="px-6 py-3 border-t border-border bg-surface-subtle flex items-center gap-2.5 text-[12px] text-ink-muted">
              <span
                className="material-symbols-outlined text-[16px] text-teal-accent animate-spin"
                aria-hidden="true"
              >
                sync
              </span>
              <span>Searching your uploaded policy PDFs…</span>
            </div>
          )}

          <div className="px-6 py-3.5 border-t border-border bg-surface flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mr-1">
              Try asking:
            </span>
            {SUGGESTED_QUESTIONS.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => handleAsk(q)}
                className="px-3 py-1.5 rounded-full border border-border bg-surface-subtle text-[12px] text-ink hover:border-border-strong transition-colors cursor-pointer"
              >
                {q}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              const val = questionInput;
              setQuestionInput("");
              handleAsk(val);
            }}
            className="p-4 border-t border-border bg-surface flex items-center gap-3"
          >
            <input
              type="text"
              value={questionInput}
              onChange={(e) => setQuestionInput(e.target.value)}
              placeholder="Ask a question about settlements, refunds, or fee discrepancies…"
              aria-label="Ask a policy question"
              className="flex-1 px-4 py-2.5 rounded-lg border border-border bg-surface text-[13px] text-ink placeholder:text-ink-muted focus:border-ink focus:outline-none"
            />
            <button
              type="submit"
              disabled={asking || !questionInput.trim()}
              className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 disabled:opacity-50 whitespace-nowrap transition-colors cursor-pointer"
            >
              <span>Ask</span>
              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                arrow_upward
              </span>
            </button>
          </form>
        </section>
      )}

      {/* VIEW 2: Policy Documents Library */}
      {activeTab === "docs" && (
        <section
          aria-label="Policy Documents Library"
          className="bg-surface border border-border rounded-card overflow-hidden flex flex-col"
        >
          <div className="px-6 py-4 border-b border-border flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-[14px] font-semibold text-ink">Policy Documents Library</h2>
              <p className="text-[12px] text-ink-muted mt-0.5">
                Upload PDF policies here. Completed documents are automatically searched by the assistant.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setUploadOpen(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-ink text-white text-[12px] font-medium hover:bg-ink/90 transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                add
              </span>
              <span>Upload PDF</span>
            </button>
          </div>

          {docsList.length === 0 ? (
            <div className="p-10 text-center flex flex-col items-center gap-3">
              <span className="w-10 h-10 rounded-lg border border-border bg-surface-subtle flex items-center justify-center text-ink-muted">
                <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                  description
                </span>
              </span>
              <div>
                <p className="text-[13px] font-medium text-ink">No policy documents uploaded</p>
                <p className="text-[12px] text-ink-muted mt-0.5">
                  Upload PDF policy files to start asking grounded questions.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setUploadOpen(true)}
                className="mt-1 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-ink text-white text-[12px] font-medium hover:bg-ink/90 cursor-pointer"
              >
                <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                  upload_file
                </span>
                <span>Upload Policy PDF</span>
              </button>
            </div>
          ) : (
            <div className="w-full overflow-x-auto">
              <table className="w-full min-w-[720px] text-left border-collapse">
                <thead>
                  <tr className="border-b border-border text-[11px] font-medium uppercase tracking-wider text-ink-muted bg-surface-subtle">
                    <th className="px-6 py-3">Document Name</th>
                    <th className="px-3 py-3">Upload Date</th>
                    <th className="px-3 py-3 text-right">Pages</th>
                    <th className="px-3 py-3">Status</th>
                    <th className="px-6 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border text-[13px]">
                  {docsList.map((doc) => (
                    <tr key={doc.id} className="h-12 hover:bg-surface-subtle transition-colors">
                      <td className="px-6 py-3">
                        <span className="block font-medium text-ink">{doc.name}</span>
                        <span className="block font-mono text-[11px] text-ink-muted">
                          {doc.file}
                        </span>
                      </td>
                      <td className="px-3 py-3 font-mono text-[12px] text-ink-muted tabular-nums whitespace-nowrap">
                        {doc.uploadedAt}
                      </td>
                      <td className="px-3 py-3 text-right font-mono text-[12px] text-ink tabular-nums whitespace-nowrap">
                        {doc.pages}p
                      </td>
                      <td className="px-3 py-3 whitespace-nowrap">
                        <DocStatusBadge status={doc.status} />
                      </td>
                      <td className="px-6 py-3 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => setDetailDoc(doc)}
                          className="text-[12px] font-medium text-teal-accent hover:underline mr-3 cursor-pointer"
                        >
                          View Details
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteDoc(doc.id)}
                          className="text-[12px] font-medium text-ink-muted hover:text-danger cursor-pointer"
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* Upload Modal */}
      <PolicyUploadModal
        open={uploadOpen}
        connected={connected}
        onClose={() => setUploadOpen(false)}
        onUploaded={async () => {
          if (connected) await loadPolicies();
          setActiveTab("docs");
        }}
      />

      {/* Document Details Modal */}
      {detailDoc && (
        <>
          <div className="fixed inset-0 bg-ink/40 z-40" onClick={() => setDetailDoc(null)} />
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="doc-detail-title"
            className="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none"
          >
            <div className="w-full max-w-[420px] bg-surface border border-border rounded-card pointer-events-auto overflow-hidden">
              <div className="px-5 py-4 border-b border-border flex items-center justify-between">
                <h2 id="doc-detail-title" className="text-[14px] font-semibold text-ink truncate">
                  {detailDoc.name}
                </h2>
                <button
                  type="button"
                  onClick={() => setDetailDoc(null)}
                  aria-label="Close document details"
                  className="w-8 h-8 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink flex items-center justify-center cursor-pointer"
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    close
                  </span>
                </button>
              </div>
              <div className="p-5 flex flex-col gap-3 text-[13px]">
                <div className="flex items-center justify-between">
                  <span className="text-ink-muted">Status</span>
                  <DocStatusBadge status={detailDoc.status} />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-ink-muted">Uploaded</span>
                  <span className="font-mono text-ink tabular-nums">{detailDoc.uploadedAt}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-ink-muted">Pages</span>
                  <span className="font-mono text-ink tabular-nums">{detailDoc.pages} pages</span>
                </div>
                <p className="pt-3 border-t border-border text-[12px] text-ink-muted leading-relaxed">
                  {detailDoc.note}
                </p>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
