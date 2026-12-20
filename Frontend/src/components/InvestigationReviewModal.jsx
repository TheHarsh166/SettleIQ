import { useState } from "react";

export default function InvestigationReviewModal({
  open,
  investigationId,
  decision, // "Accepted" | "Rejected"
  submitting,
  error,
  onClose,
  onSubmit,
}) {
  const [notes, setNotes] = useState("");
  const [reviewerId, setReviewerId] = useState("R. Sharma");

  if (!open || !decision) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    onSubmit({
      decision,
      reviewerId: reviewerId.trim() || "R. Sharma",
      notes: notes.trim(),
    });
  };

  return (
    <>
      <div className="fixed inset-0 bg-ink/40 z-50" onClick={!submitting ? onClose : undefined} />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="review-modal-title"
        className="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none"
      >
        <div className="w-full max-w-[440px] bg-surface border border-border rounded-card pointer-events-auto overflow-hidden">
          <div className="px-5 py-4 border-b border-border flex items-center justify-between">
            <h2 id="review-modal-title" className="text-[15px] font-semibold text-ink">
              {decision} Recommendation
            </h2>
            <button
              type="button"
              disabled={submitting}
              onClick={onClose}
              aria-label="Close review dialog"
              className="w-8 h-8 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink flex items-center justify-center cursor-pointer"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                close
              </span>
            </button>
          </div>
          <form onSubmit={handleSubmit} className="p-5 flex flex-col gap-4">
            {error && (
              <div className="px-3 py-2 rounded-lg bg-danger-tint text-danger text-[12px]">
                {error}
              </div>
            )}
            <p className="text-[13px] text-ink-muted">
              Confirm your immutable human review decision for{" "}
              <span className="font-mono text-ink">{investigationId}</span>. This does not modify
              payments or exceptions.
            </p>
            <div>
              <label
                htmlFor="reviewer-id-input"
                className="block text-[12px] font-medium text-ink mb-1"
              >
                Operator Identifier
              </label>
              <input
                id="reviewer-id-input"
                type="text"
                required
                value={reviewerId}
                onChange={(e) => setReviewerId(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
              />
            </div>
            <div>
              <label
                htmlFor="review-notes-input"
                className="block text-[12px] font-medium text-ink mb-1"
              >
                Reviewer Notes
              </label>
              <textarea
                id="review-notes-input"
                rows={3}
                required
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Document why you accepted or rejected this recommendation…"
                className="w-full px-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink placeholder:text-ink-muted focus:border-ink focus:outline-none"
              />
            </div>
            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                disabled={submitting}
                onClick={onClose}
                className="px-4 py-2 rounded-lg border border-border bg-surface text-[13px] font-medium text-ink hover:border-border-strong cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-2 rounded-lg bg-ink text-white text-[13px] font-medium hover:bg-ink/90 disabled:opacity-60 cursor-pointer"
              >
                {submitting ? "Submitting…" : "Submit Decision"}
              </button>
            </div>
          </form>
        </div>
      </div>
    </>
  );
}
