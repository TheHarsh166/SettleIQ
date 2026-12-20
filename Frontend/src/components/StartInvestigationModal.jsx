import { useEffect, useState } from "react";

export default function StartInvestigationModal({
  open,
  exceptions,
  starting,
  error,
  onClose,
  onStart,
}) {
  const [selectedExcId, setSelectedExcId] = useState("");
  const [question, setQuestion] = useState("");

  useEffect(() => {
    if (open && exceptions.length > 0 && !selectedExcId) {
      setSelectedExcId(exceptions[0].rawId || exceptions[0].id);
    }
  }, [open, exceptions, selectedExcId]);

  if (!open) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!selectedExcId) return;
    onStart({ exceptionId: selectedExcId, question });
  };

  return (
    <>
      <div className="fixed inset-0 bg-ink/40 z-40" onClick={!starting ? onClose : undefined} />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="start-modal-title"
        className="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none"
      >
        <div className="w-full max-w-[460px] bg-surface border border-border rounded-card pointer-events-auto overflow-hidden">
          <div className="px-6 py-4 border-b border-border flex items-center justify-between">
            <div>
              <h2 id="start-modal-title" className="text-[15px] font-semibold text-ink">
                Start AI Investigation
              </h2>
              <p className="text-[12px] text-ink-muted mt-0.5">
                Select an exception for read-only evidence analysis.
              </p>
            </div>
            <button
              type="button"
              disabled={starting}
              onClick={onClose}
              aria-label="Close modal"
              className="w-8 h-8 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink flex items-center justify-center cursor-pointer"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                close
              </span>
            </button>
          </div>
          <form onSubmit={handleSubmit} className="p-6 flex flex-col gap-4">
            {error && (
              <div className="px-3 py-2 rounded-lg bg-danger-tint text-danger text-[12px]">
                {error}
              </div>
            )}

            <div>
              <label
                htmlFor="select-exception-input"
                className="block text-[12px] font-medium text-ink mb-1"
              >
                Select Exception
              </label>
              <select
                id="select-exception-input"
                value={selectedExcId}
                onChange={(e) => setSelectedExcId(e.target.value)}
                required
                className="w-full px-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
              >
                {exceptions.map((ex) => (
                  <option key={ex.rawId || ex.id} value={ex.rawId || ex.id}>
                    {ex.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="investigation-question-input"
                className="block text-[12px] font-medium text-ink mb-1"
              >
                Investigation Focus (Optional)
              </label>
              <input
                id="investigation-question-input"
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="e.g. Check if settlement missed T+1 cut-off…"
                className="w-full px-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink placeholder:text-ink-muted focus:border-ink focus:outline-none"
              />
            </div>

            <div className="p-3.5 rounded-lg border border-border bg-surface-subtle text-[12px] text-ink-muted">
              The LangGraph agent will inspect payment records, PayU gateway logs, Settlement CSV
              batches, and uploaded policy PDFs in read-only mode.
            </div>

            <div className="flex items-center justify-end gap-2 pt-1">
              <button
                type="button"
                disabled={starting}
                onClick={onClose}
                className="px-4 py-2 rounded-lg border border-border bg-surface text-[13px] font-medium text-ink hover:border-border-strong cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={starting || !selectedExcId}
                className="px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 disabled:opacity-60 cursor-pointer"
              >
                {starting ? "Investigating…" : "Confirm & Start"}
              </button>
            </div>
          </form>
        </div>
      </div>
    </>
  );
}
