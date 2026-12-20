import { useRef, useState } from "react";
import { uploadPolicyPdf } from "../api/client.js";

export default function PolicyUploadModal({
  open,
  connected,
  onClose,
  onUploaded,
}) {
  const [documentType, setDocumentType] = useState("GENERAL");
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [fileName, setFileName] = useState("");
  const [error, setError] = useState("");
  const fileInputRef = useRef(null);

  if (!open) return null;

  const handleFileSelected = async (file) => {
    if (!file) return;
    setError("");
    setFileName(file.name);
    setUploading(true);
    setProgress(40);

    try {
      if (connected) {
        setProgress(75);
        const created = await uploadPolicyPdf(file, documentType);
        setProgress(100);
        await onUploaded(created);
        setUploading(false);
        onClose();
      } else {
        setTimeout(() => setProgress(90), 300);
        setTimeout(async () => {
          await onUploaded({
            id: `doc-${Date.now()}`,
            document_name: file.name,
            document_type: documentType,
            page_count: 12,
            processing_status: "COMPLETED",
            created_at: new Date().toISOString(),
            chunks_created: 68,
          });
          setUploading(false);
          onClose();
        }, 700);
      }
    } catch (err) {
      setUploading(false);
      setProgress(0);
      setError(err instanceof Error ? err.message : "Failed to upload policy PDF.");
    }
  };

  return (
    <>
      <div className="fixed inset-0 bg-ink/40 z-40" onClick={!uploading ? onClose : undefined} />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="upload-modal-title"
        className="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none"
      >
        <div className="w-full max-w-[460px] bg-surface border border-border rounded-card pointer-events-auto overflow-hidden">
          <div className="px-6 py-4 border-b border-border flex items-center justify-between">
            <div>
              <h2 id="upload-modal-title" className="text-[15px] font-semibold text-ink">
                Upload Policy Document
              </h2>
              <p className="text-[12px] text-ink-muted mt-0.5">
                PDFs are indexed into pgvector before answering questions.
              </p>
            </div>
            <button
              type="button"
              disabled={uploading}
              onClick={onClose}
              aria-label="Close upload modal"
              className="w-8 h-8 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink flex items-center justify-center cursor-pointer"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                close
              </span>
            </button>
          </div>

          {!uploading ? (
            <div className="p-6 flex flex-col gap-4">
              {error && (
                <div className="px-3 py-2 rounded-lg bg-danger-tint text-danger text-[12px]">
                  {error}
                </div>
              )}

              <div>
                <label
                  htmlFor="policy-doc-type"
                  className="block text-[12px] font-medium text-ink mb-1"
                >
                  Policy Category
                </label>
                <select
                  id="policy-doc-type"
                  value={documentType}
                  onChange={(e) => setDocumentType(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-border bg-surface text-[13px] text-ink focus:border-ink focus:outline-none"
                >
                  <option value="GENERAL">General</option>
                  <option value="SETTLEMENT">Settlement</option>
                  <option value="REFUND">Refund &amp; Cancellation</option>
                  <option value="DISPUTE">Dispute &amp; Chargeback</option>
                </select>
              </div>

              <div
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const dropped = e.dataTransfer.files?.[0];
                  if (dropped) handleFileSelected(dropped);
                }}
                className="border border-dashed border-border-strong rounded-lg bg-surface-subtle p-6 text-center flex flex-col items-center gap-2.5"
              >
                <span className="w-10 h-10 rounded-lg border border-border bg-surface flex items-center justify-center text-ink">
                  <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                    upload_file
                  </span>
                </span>
                <div>
                  <p className="text-[13px] font-medium text-ink">Drop a policy PDF here</p>
                  <p className="text-[12px] text-ink-muted mt-0.5">PDF only · Up to 10 MB</p>
                </div>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,application/pdf"
                  className="hidden"
                  onChange={(e) => {
                    const chosen = e.target.files?.[0];
                    if (chosen) handleFileSelected(chosen);
                  }}
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="mt-1 px-4 py-2 rounded-lg bg-ink text-white text-[12px] font-medium hover:bg-ink/90 cursor-pointer"
                >
                  Browse Files
                </button>
              </div>
            </div>
          ) : (
            <div className="p-6 flex flex-col gap-4">
              <div className="flex items-center justify-between text-[13px]">
                <span className="font-medium text-ink font-mono truncate max-w-[320px]">
                  {fileName}
                </span>
                <span className="font-mono text-ink-muted tabular-nums">{progress}%</span>
              </div>
              <div className="w-full h-2 rounded-full bg-neutral-tint overflow-hidden">
                <div
                  className="h-full bg-teal-accent transition-all duration-300"
                  style={{ width: `${progress}%` }}
                />
              </div>
              <p className="text-[12px] text-ink-muted">
                Uploading PDF, extracting pages, and indexing chunks…
              </p>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
