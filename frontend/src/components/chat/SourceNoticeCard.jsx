import {
  Building2,
  Calendar,
  ExternalLink,
  Eye,
  FileText,
} from "lucide-react";
import { Badge } from "../common/Badge";

export function SourceNoticeCard({ source, onOpenNotice }) {
  const primaryPdfUrl = source.pdfUrls?.[0] ?? null;
  const pdfCount = source.pdfUrls?.length ?? (source.hasPdf ? 1 : 0);

  return (
    <article className="group flex flex-col justify-between rounded-xl border border-slate-200/90 bg-white p-3 text-left shadow-sm shadow-slate-200/40 transition-all duration-200 hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-md dark:border-white/[0.08] dark:bg-slate-900/75 dark:shadow-none dark:hover:border-indigo-500/45 dark:hover:bg-slate-900">
      <div>
        <div className="mb-2 flex items-center justify-between gap-2">
          <Badge>{source.category}</Badge>
          {source.hasPdf && (
            <span className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[10px] font-medium text-slate-600 dark:border-slate-700/80 dark:bg-slate-800 dark:text-slate-300">
              <FileText className="h-2.5 w-2.5 text-indigo-600 dark:text-indigo-400" />
              {pdfCount > 1 ? `${pdfCount} PDFs` : "PDF"}
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={() => onOpenNotice?.(source)}
          className="line-clamp-2 block text-left font-display text-xs font-semibold leading-snug text-slate-900 transition-colors hover:text-indigo-600 dark:text-slate-100 dark:hover:text-indigo-300"
        >
          {source.title}
        </button>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2 text-[11px] dark:border-white/[0.06]">
        <div className="flex min-w-0 items-center gap-2 text-slate-500 dark:text-slate-400">
          <span className="inline-flex items-center gap-1 truncate">
            <Building2 className="h-3 w-3 shrink-0" />
            <span className="truncate">{source.department}</span>
          </span>
          <span className="hidden items-center gap-1 sm:inline-flex">
            <Calendar className="h-3 w-3 shrink-0" />
            <span>{source.publishedDate}</span>
          </span>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {primaryPdfUrl && (
            <a
              href={primaryPdfUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-medium text-cyan-700 hover:underline dark:text-cyan-400"
            >
              <span>PDF</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          )}

          {source.sourceUrl && !primaryPdfUrl && (
            <a
              href={source.sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-medium text-cyan-700 hover:underline dark:text-cyan-400"
            >
              <span>Link</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          )}

          <button
            type="button"
            onClick={() => onOpenNotice?.(source)}
            className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:underline dark:text-indigo-400"
          >
            <Eye className="h-3 w-3" />
            <span>Open</span>
          </button>
        </div>
      </div>
    </article>
  );
}
