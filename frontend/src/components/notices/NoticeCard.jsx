import {
  Building2,
  Calendar,
  ExternalLink,
  Eye,
  FileText,
  Sparkles,
} from "lucide-react";
import { Badge } from "../common/Badge";

export function NoticeCard({ notice, onPreview, onAskAI }) {
  const pdfCount = notice.pdfUrls?.length ?? (notice.hasPdf ? 1 : 0);

  return (
    <article className="group flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/40 transition-all duration-200 hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-md hover:shadow-slate-200/60 dark:border-white/[0.07] dark:bg-slate-900/55 dark:shadow-none dark:hover:border-indigo-500/35 dark:hover:bg-slate-900/90">
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge>{notice.category}</Badge>
            {notice.isNew && <Badge variant="emerald">New</Badge>}
            {notice.hasPdf && (
              <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-medium text-slate-600 dark:border-slate-700/80 dark:bg-slate-800/70 dark:text-slate-300">
                <FileText className="h-3 w-3 text-indigo-600 dark:text-indigo-400" />
                {pdfCount > 1 ? `${pdfCount} PDFs` : "PDF"}
              </span>
            )}
          </div>

          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 dark:text-slate-400">
            <Calendar className="h-3 w-3 text-slate-400 dark:text-slate-500" />
            {notice.publishedDate}
          </span>
        </div>

        <button
          type="button"
          onClick={() => onPreview(notice)}
          className="mt-2.5 block text-left font-display text-sm font-semibold leading-snug text-slate-900 transition-colors hover:text-indigo-600 group-hover:text-indigo-700 dark:text-slate-100 dark:hover:text-indigo-300 dark:group-hover:text-white"
        >
          {notice.title}
        </button>

        <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
          {notice.summary}
        </p>
      </div>

      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-white/[0.06]">
        <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-500 dark:text-slate-400">
          <Building2 className="h-3.5 w-3.5 shrink-0 text-slate-400 dark:text-slate-500" />
          <span>{notice.department}</span>
        </span>

        <div className="flex flex-wrap items-center gap-1.5">
          {notice.hasPdf ? (
            <a
              href={notice.pdfUrls?.[0] || notice.sourceUrl || `#${notice.id}`}
              onClick={(e) => {
                e.preventDefault();
                onPreview({ ...notice, openPdf: true });
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 dark:border-white/[0.08] dark:bg-white/[0.03] dark:text-slate-300 dark:hover:border-indigo-500/40 dark:hover:bg-indigo-500/15 dark:hover:text-indigo-200"
            >
              <ExternalLink className="h-3 w-3" />
              <span>Open PDF</span>
            </a>
          ) : (
            <button
              type="button"
              onClick={() => onPreview(notice)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-100 dark:border-white/[0.08] dark:bg-white/[0.03] dark:text-slate-300 dark:hover:border-slate-600 dark:hover:bg-slate-800 dark:hover:text-white"
            >
              <Eye className="h-3 w-3" />
              <span>Preview</span>
            </button>
          )}

          <button
            type="button"
            onClick={() => onAskAI(`Explain key points of notice: "${notice.title}"`)}
            className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-medium text-indigo-700 transition hover:bg-indigo-100 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-300 dark:hover:bg-indigo-500/20 dark:hover:text-indigo-200"
          >
            <Sparkles className="h-3 w-3" />
            <span>Summarize</span>
          </button>
        </div>
      </div>
    </article>
  );
}
