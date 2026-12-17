import {
  Building2,
  Calendar,
  ExternalLink,
  FileText,
  Loader2,
  Sparkles,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { fetchNoticeById } from "../../services/api";
import { Badge } from "./Badge";

export function NoticePreviewModal({ notice, onClose, onAskAI }) {
  const [pdfViewerOpen, setPdfViewerOpen] = useState(false);
  const [detailNotice, setDetailNotice] = useState(null);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);

  useEffect(() => {
    setPdfViewerOpen(Boolean(notice?.openPdf));
    setDetailNotice(null);
  }, [notice]);

  useEffect(() => {
    if (!notice?.id || notice.id.startsWith("notice-") || notice.extractedPdfText) {
      setIsLoadingDetail(false);
      return undefined;
    }

    const controller = new AbortController();
    let active = true;

    async function loadDetail() {
      setIsLoadingDetail(true);
      try {
        const res = await fetchNoticeById(notice.id, {
          signal: controller.signal,
        });
        if (active && res.notice) {
          setDetailNotice(res.notice);
        }
      } catch {
        // Fallback silently to the summary notice payload already loaded
      } finally {
        if (active) {
          setIsLoadingDetail(false);
        }
      }
    }

    loadDetail();

    return () => {
      active = false;
      controller.abort();
    };
  }, [notice]);

  useEffect(() => {
    if (!notice) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [notice, onClose]);

  if (!notice) return null;

  const activeNotice = detailNotice ?? notice;
  const isMockNotice = Boolean(activeNotice.id?.startsWith("notice-"));
  const realPdfFiles =
    !isMockNotice && Array.isArray(activeNotice.pdfFiles) && activeNotice.pdfFiles.length > 0
      ? activeNotice.pdfFiles
      : !isMockNotice && Array.isArray(activeNotice.pdfUrls) && activeNotice.pdfUrls.length > 0
      ? activeNotice.pdfUrls.map((url) => ({
          url,
          name: url.split("/").filter(Boolean).pop() || "Notice.pdf",
        }))
      : [];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm animate-fade-up dark:bg-slate-950/80"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="notice-modal-title"
    >
      <div
        className="relative max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl shadow-slate-900/20 dark:border-slate-800 dark:bg-[#0D1322] dark:shadow-black/60"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-start justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge>{activeNotice.category}</Badge>
            {activeNotice.isNew && <Badge variant="emerald">New</Badge>}
            <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600 dark:border-slate-700/70 dark:bg-slate-800/60 dark:text-slate-400">
              {isMockNotice ? "Placeholder Preview" : "Official MITS Notice"}
            </span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-white"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <h3
          id="notice-modal-title"
          className="font-display text-lg font-semibold leading-snug text-slate-900 dark:text-white"
        >
          {activeNotice.title}
        </h3>

        <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-slate-500 dark:text-slate-400">
          <span className="inline-flex items-center gap-1.5">
            <Building2 className="h-3.5 w-3.5 text-indigo-500 dark:text-indigo-400" />
            {activeNotice.department}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Calendar className="h-3.5 w-3.5 text-cyan-600 dark:text-cyan-400" />
            {activeNotice.publishedDate} ({activeNotice.relativeTime})
          </span>
        </div>

        <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-700 dark:border-slate-800/90 dark:bg-slate-900/60 dark:text-slate-300">
          {activeNotice.summary}

          {isLoadingDetail && (
            <div className="mt-3 flex items-center gap-2 border-t border-slate-200 pt-2.5 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-500" />
              <span>Loading extracted PDF text...</span>
            </div>
          )}

          {!isLoadingDetail && activeNotice.extractedPdfText && (
            <div className="mt-3 border-t border-slate-200 pt-3 dark:border-slate-800">
              <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Extracted PDF Content
              </p>
              <p className="max-h-44 overflow-y-auto whitespace-pre-wrap text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                {activeNotice.extractedPdfText}
              </p>
            </div>
          )}
        </div>

        {/* Real backend PDF links (supports multiple PDFs) */}
        {realPdfFiles.length > 0 && (
          <div className="mt-4 space-y-2">
            {realPdfFiles.map((pdf) => (
              <div
                key={pdf.url}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 px-3.5 py-2.5 dark:border-indigo-500/20 dark:bg-indigo-500/5"
              >
                <div className="flex min-w-0 flex-1 items-center gap-2.5 text-xs text-slate-800 dark:text-slate-200">
                  <FileText className="h-4 w-4 shrink-0 text-indigo-600 dark:text-indigo-400" />
                  <span className="truncate font-medium">{pdf.name}</span>
                </div>

                <a
                  href={pdf.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-semibold text-white transition hover:bg-indigo-500"
                >
                  <span>Open Original PDF</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            ))}
          </div>
        )}

        {/* Mock PDF inline preview preserved for placeholder notices */}
        {isMockNotice && activeNotice.hasPdf && (
          <div className="mt-4 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 px-3.5 py-2.5 dark:border-indigo-500/20 dark:bg-indigo-500/5">
              <div className="flex min-w-0 items-center gap-2.5 text-xs text-slate-800 dark:text-slate-200">
                <FileText className="h-4 w-4 shrink-0 text-indigo-600 dark:text-indigo-400" />
                <span className="truncate font-medium">{activeNotice.pdfName}</span>
              </div>

              <button
                type="button"
                onClick={() => setPdfViewerOpen((prev) => !prev)}
                className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-semibold text-white transition hover:bg-indigo-500"
              >
                <span>{pdfViewerOpen ? "Hide PDF" : "Open Original PDF"}</span>
                <ExternalLink className="h-3 w-3" />
              </button>
            </div>

            {pdfViewerOpen && (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4 text-xs dark:border-slate-700 dark:bg-slate-900/70">
                <div className="mb-2 flex items-center justify-between gap-2 border-b border-slate-200 pb-2 dark:border-slate-800">
                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                    Mock PDF Document Preview
                  </span>
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    MITS Gwalior Circular
                  </span>
                </div>
                <p className="leading-relaxed text-slate-600 dark:text-slate-300">
                  <strong>Document:</strong> {activeNotice.pdfName}
                  <br />
                  <strong>Issued by:</strong> {activeNotice.department} (
                  {activeNotice.publishedDate})
                </p>
                <p className="mt-2 leading-relaxed text-slate-500 dark:text-slate-400">
                  This is a placeholder PDF preview for demo notices.
                </p>
              </div>
            )}
          </div>
        )}

        <div className="mt-6 flex flex-wrap items-center justify-between gap-2.5">
          {!isMockNotice && activeNotice.sourceUrl ? (
            <a
              href={activeNotice.sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              <span>View on MITS portal</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          ) : (
            <span />
          )}

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-medium text-slate-700 transition hover:bg-slate-100 dark:border-slate-700/80 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
            >
              Close
            </button>
            <button
              type="button"
              onClick={() => {
                onAskAI(`Summarize key action points from: "${activeNotice.title}"`);
                onClose();
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-indigo-500/20 transition hover:brightness-110"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>Ask AI about this notice</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
