import {
  AlertTriangle,
  Calendar,
  Clock,
  ExternalLink,
  Eye,
  FileText,
} from "lucide-react";
import { Badge } from "../common/Badge";

function formatDaysLabel(daysRemaining) {
  if (typeof daysRemaining !== "number") return "Schedule pending";
  if (daysRemaining < 0) {
    const ago = Math.abs(daysRemaining);
    return `Expired ${ago} ${ago === 1 ? "day" : "days"} ago`;
  }
  if (daysRemaining === 0) return "Due today";
  if (daysRemaining === 1) return "1 day left";
  return `${daysRemaining} days left`;
}

export function DeadlineCard({ deadline, onOpenNotice, onAskAI }) {
  const daysRemaining =
    typeof deadline.daysRemaining === "number"
      ? deadline.daysRemaining
      : deadline.daysLeft;
  const status = deadline.status ?? "Upcoming";
  const isDueSoon = status === "Due Soon";
  const isExpired = status === "Expired";
  const isUrgent = isDueSoon || Boolean(deadline.isUrgent);

  const primaryPdfUrl = deadline.pdfUrls?.[0] ?? null;
  const pdfCount = deadline.pdfUrls?.length ?? (deadline.hasPdf ? 1 : 0);

  const handleOpenSourceNotice = () => {
    if (!onOpenNotice) return;
    onOpenNotice({
      id: deadline.noticeId || "",
      title: deadline.sourceNoticeTitle || deadline.title,
      category: deadline.category || "Notifications",
      department: deadline.department || deadline.category || "MITS Gwalior",
      publishedDate: deadline.dueDate,
      relativeTime: status,
      sourceUrl: deadline.sourceUrl,
      pdfUrls: deadline.pdfUrls ?? [],
      pdfFiles: deadline.pdfFiles ?? [],
      pdfName: deadline.pdfName ?? null,
      hasPdf: Boolean(deadline.hasPdf || deadline.pdfUrls?.length),
      summary:
        deadline.description ||
        `Deadline extracted from "${deadline.sourceNoticeTitle || deadline.title}".`,
    });
  };

  const cardSurface = isExpired
    ? "border-slate-200/80 bg-slate-100/70 opacity-80 dark:border-white/[0.05] dark:bg-slate-900/35"
    : isUrgent
    ? "border-rose-300/90 bg-rose-50/40 shadow-sm shadow-rose-200/40 hover:border-rose-400 hover:bg-white dark:border-rose-500/35 dark:bg-rose-950/15 dark:shadow-none dark:hover:border-rose-400/60 dark:hover:bg-slate-900/85"
    : "border-slate-200/90 bg-white shadow-sm shadow-slate-200/40 hover:border-indigo-300 hover:shadow-md dark:border-white/[0.07] dark:bg-slate-900/55 dark:shadow-none dark:hover:border-indigo-500/35 dark:hover:bg-slate-900/85";

  const dotClass = isExpired
    ? "bg-slate-400 dark:bg-slate-600"
    : isUrgent
    ? "bg-rose-500 animate-pulse shadow-[0_0_8px_rgba(244,63,94,0.6)] dark:bg-rose-400"
    : "bg-cyan-500 dark:bg-cyan-400";

  return (
    <article
      className={`group flex flex-col justify-between rounded-2xl border p-4 transition-all duration-200 ${cardSurface}`}
    >
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge>{deadline.category}</Badge>
            <Badge>{status}</Badge>
            {isUrgent && !isExpired && (
              <span className="inline-flex items-center gap-1 rounded-full border border-rose-200 bg-rose-100/80 px-2 py-0.5 text-[10px] font-semibold text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/20 dark:text-rose-200">
                <AlertTriangle className="h-2.5 w-2.5" />
                Urgent
              </span>
            )}
          </div>

          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 dark:text-slate-400">
            <Calendar className="h-3 w-3 text-indigo-600 dark:text-indigo-400" />
            {deadline.dueDate}
          </span>
        </div>

        <div className="mt-2.5 flex items-start gap-2.5">
          <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${dotClass}`} />
          <div>
            <h3
              className={`font-display text-sm font-semibold leading-snug ${
                isExpired
                  ? "text-slate-600 line-through decoration-slate-400/70 dark:text-slate-400"
                  : "text-slate-900 dark:text-slate-100"
              }`}
            >
              {deadline.title}
            </h3>
            <p className="mt-0.5 text-[11px] font-medium text-slate-500 dark:text-slate-400">
              {deadline.department}
            </p>
          </div>
        </div>

        {deadline.description && (
          <p className="mt-2 pl-[18px] text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            {deadline.description}
          </p>
        )}
      </div>

      <div className="mt-3.5 space-y-2.5 border-t border-slate-200/70 pt-3 dark:border-white/[0.06]">
        {/* Source Notice & PDF Links */}
        {deadline.sourceNoticeTitle && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/80 px-2.5 py-1.5 text-[11px] dark:border-white/[0.06] dark:bg-slate-950/40">
            <button
              type="button"
              onClick={handleOpenSourceNotice}
              className="inline-flex min-w-0 flex-1 items-center gap-1.5 text-left text-slate-600 transition hover:text-indigo-600 dark:text-slate-300 dark:hover:text-indigo-300"
              title={deadline.sourceNoticeTitle}
            >
              <FileText className="h-3 w-3 shrink-0 text-indigo-500 dark:text-indigo-400" />
              <span className="truncate font-medium">
                {deadline.sourceNoticeTitle}
              </span>
            </button>

            <div className="flex shrink-0 items-center gap-2">
              {primaryPdfUrl && (
                <a
                  href={primaryPdfUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-cyan-700 hover:underline dark:text-cyan-400"
                >
                  <span>{pdfCount > 1 ? `${pdfCount} PDFs` : "PDF"}</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
              )}

              {!primaryPdfUrl && deadline.sourceUrl && (
                <a
                  href={deadline.sourceUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-cyan-700 hover:underline dark:text-cyan-400"
                >
                  <span>Portal</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
              )}

              {onOpenNotice && deadline.noticeId && (
                <button
                  type="button"
                  onClick={handleOpenSourceNotice}
                  className="inline-flex items-center gap-1 font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                >
                  <Eye className="h-3 w-3" />
                  <span>Notice</span>
                </button>
              )}
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2">
          <span
            className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium tabular-nums ${
              isExpired
                ? "bg-slate-200/80 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                : isUrgent
                ? "bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-200"
                : "border border-slate-200 bg-white text-slate-700 dark:border-transparent dark:bg-slate-800/80 dark:text-slate-300"
            }`}
          >
            <Clock className="h-3 w-3" />
            {formatDaysLabel(daysRemaining)}
          </span>

          {onAskAI && (
            <button
              type="button"
              onClick={() =>
                onAskAI(
                  `What are the full details and requirements for "${deadline.title}" from "${deadline.sourceNoticeTitle}"?`
                )
              }
              className="text-[11px] font-semibold text-indigo-600 transition hover:text-indigo-700 dark:font-medium dark:text-indigo-300 dark:hover:text-indigo-200"
            >
              Ask AI details →
            </button>
          )}
        </div>
      </div>
    </article>
  );
}
