import { AlertCircle, CalendarClock, RefreshCw } from "lucide-react";
import { SectionHeader } from "../common/SectionHeader";
import { DeadlineCard } from "../deadlines/DeadlineCard";

function DeadlineSkeletonItem() {
  return (
    <div
      aria-hidden="true"
      className="animate-pulse rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-white/[0.06] dark:bg-slate-900/45"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <div className="h-5 w-20 rounded-full bg-slate-200 dark:bg-slate-800" />
          <div className="h-5 w-16 rounded-full bg-slate-200/80 dark:bg-slate-800/80" />
        </div>
        <div className="h-3.5 w-20 rounded bg-slate-200 dark:bg-slate-800" />
      </div>
      <div className="mt-3 h-4 w-4/5 rounded bg-slate-200 dark:bg-slate-800" />
      <div className="mt-2 h-3 w-2/3 rounded bg-slate-200/75 dark:bg-slate-800/70" />
      <div className="mt-3.5 flex items-center justify-between border-t border-slate-200/70 pt-3 dark:border-white/[0.05]">
        <div className="h-5 w-20 rounded-md bg-slate-200 dark:bg-slate-800" />
        <div className="h-3.5 w-20 rounded bg-slate-200 dark:bg-slate-800" />
      </div>
    </div>
  );
}

export function UpcomingDeadlinesSection({
  deadlines,
  isLoading = false,
  error = null,
  onRetry,
  onViewAll,
  onPreviewNotice,
  onAskAI,
}) {
  return (
    <section
      aria-label="Upcoming deadlines"
      className="flex h-full flex-col rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/60 backdrop-blur-md dark:border-white/[0.07] dark:bg-[#0B1120]/80 dark:shadow-none"
    >
      <SectionHeader
        icon={CalendarClock}
        title="Upcoming Deadlines"
        subtitle="Key dates extracted from MITS circulars"
        actionLabel="All deadlines"
        onAction={onViewAll}
        iconTone="border-amber-200 bg-amber-50 text-amber-600 dark:border-amber-500/25 dark:bg-amber-500/10 dark:text-amber-400"
      />

      <div className="flex-1 space-y-3">
        {isLoading ? (
          <>
            <DeadlineSkeletonItem />
            <DeadlineSkeletonItem />
            <DeadlineSkeletonItem />
            <DeadlineSkeletonItem />
          </>
        ) : error ? (
          <div
            role="alert"
            className="flex h-full min-h-[240px] flex-col items-center justify-center rounded-2xl border border-rose-200/80 bg-rose-50/50 p-6 text-center dark:border-rose-500/25 dark:bg-rose-950/15"
          >
            <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl border border-rose-200 bg-white text-rose-600 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-400">
              <AlertCircle className="h-5 w-5" />
            </div>
            <h3 className="font-display text-sm font-semibold text-slate-900 dark:text-white">
              Unable to load deadlines
            </h3>
            <p className="mt-1 max-w-xs text-xs leading-relaxed text-slate-600 dark:text-slate-400">
              {error}
            </p>
            {onRetry && (
              <button
                type="button"
                onClick={onRetry}
                className="mt-4 inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-white px-3.5 py-2 text-xs font-semibold text-rose-700 shadow-sm transition hover:bg-rose-50 dark:border-rose-500/30 dark:bg-slate-900 dark:text-rose-300 dark:shadow-none dark:hover:bg-rose-500/15"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                <span>Retry</span>
              </button>
            )}
          </div>
        ) : deadlines.length === 0 ? (
          <div className="flex h-full min-h-[240px] flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-slate-50/70 p-6 text-center dark:border-slate-800 dark:bg-slate-900/40">
            <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-400 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-500">
              <CalendarClock className="h-5 w-5" />
            </div>
            <h3 className="font-display text-sm font-semibold text-slate-900 dark:text-white">
              No active deadlines found
            </h3>
            <p className="mt-1 max-w-xs text-xs text-slate-500 dark:text-slate-400">
              No upcoming or due-soon deadlines are currently recorded.
            </p>
          </div>
        ) : (
          deadlines.map((deadline) => (
            <DeadlineCard
              key={deadline.id}
              deadline={deadline}
              onOpenNotice={onPreviewNotice}
              onAskAI={onAskAI}
            />
          ))
        )}
      </div>
    </section>
  );
}
