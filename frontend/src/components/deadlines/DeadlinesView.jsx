import {
  AlertCircle,
  AlertTriangle,
  ArrowUpDown,
  CalendarCheck2,
  CalendarClock,
  ChevronLeft,
  ChevronRight,
  Clock4,
  Filter,
  RefreshCw,
  RotateCcw,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { fetchDeadlines } from "../../services/api";
import { DeadlineCard } from "./DeadlineCard";

const PAGE_SIZE = 10;

const CATEGORIES = [
  "All",
  "Academic",
  "Examination",
  "Events",
  "Scholarship",
  "Tenders",
  "Recruitment",
  "Admission Notification",
  "Notifications",
];

const STATUS_FILTERS = ["All", "Due Soon", "Upcoming", "Expired"];

const SORT_OPTIONS = [
  { id: "nearest", label: "Nearest deadline first" },
  { id: "farthest", label: "Farthest deadline first" },
];

function DeadlineSkeletonCard() {
  return (
    <div
      aria-hidden="true"
      className="animate-pulse rounded-2xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/40 dark:border-white/[0.07] dark:bg-slate-900/55 dark:shadow-none"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="h-5 w-20 rounded-full bg-slate-200 dark:bg-slate-800" />
          <div className="h-5 w-16 rounded-full bg-slate-200/80 dark:bg-slate-800/80" />
        </div>
        <div className="h-3.5 w-20 rounded bg-slate-200 dark:bg-slate-800" />
      </div>
      <div className="mt-3 h-4 w-4/5 rounded bg-slate-200 dark:bg-slate-800" />
      <div className="mt-2 h-3 w-1/3 rounded bg-slate-200/75 dark:bg-slate-800/70" />
      <div className="mt-3 h-3 w-full rounded bg-slate-200/75 dark:bg-slate-800/70" />
      <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 dark:border-white/[0.06]">
        <div className="h-5 w-24 rounded-md bg-slate-200 dark:bg-slate-800" />
        <div className="h-3.5 w-20 rounded bg-slate-200 dark:bg-slate-800" />
      </div>
    </div>
  );
}

export function DeadlinesView({ onAskAI, onPreviewNotice }) {
  const [selectedCategory, setSelectedCategory] = useState("All");
  const [selectedStatus, setSelectedStatus] = useState("All");
  const [sortBy, setSortBy] = useState("nearest");
  const [offset, setOffset] = useState(0);

  const [deadlines, setDeadlines] = useState([]);
  const [total, setTotal] = useState(0);
  const [stats, setStats] = useState({ upcoming: 0, dueSoon: 0, expired: 0 });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function loadDeadlinesAndStats() {
      setIsLoading(true);
      setError(null);

      try {
        const [listRes, upcomingCountRes, dueSoonCountRes, expiredCountRes] =
          await Promise.all([
            fetchDeadlines(
              {
                category: selectedCategory,
                status: selectedStatus,
                limit: PAGE_SIZE,
                offset,
              },
              { signal: controller.signal }
            ),
            fetchDeadlines(
              { category: selectedCategory, status: "Upcoming", limit: 1 },
              { signal: controller.signal }
            ),
            fetchDeadlines(
              { category: selectedCategory, status: "Due Soon", limit: 1 },
              { signal: controller.signal }
            ),
            fetchDeadlines(
              { category: selectedCategory, status: "Expired", limit: 1 },
              { signal: controller.signal }
            ),
          ]);

        if (!active) return;

        setDeadlines(listRes.items);
        setTotal(listRes.total);
        setStats({
          upcoming: upcomingCountRes.total + dueSoonCountRes.total,
          dueSoon: dueSoonCountRes.total,
          expired: expiredCountRes.total,
        });
      } catch (err) {
        if (!active || err?.code === "ABORTED") return;
        setDeadlines([]);
        setTotal(0);
        setError(
          err?.message || "Unable to fetch deadlines from the FastAPI backend."
        );
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    }

    loadDeadlinesAndStats();

    return () => {
      active = false;
      controller.abort();
    };
  }, [selectedCategory, selectedStatus, offset, reloadTick]);

  const sortedDeadlines = useMemo(() => {
    if (sortBy === "nearest") return deadlines;
    return [...deadlines].sort(
      (a, b) => (b.daysRemaining ?? -Infinity) - (a.daysRemaining ?? -Infinity)
    );
  }, [deadlines, sortBy]);

  const handleCategoryChange = (category) => {
    setSelectedCategory(category);
    setOffset(0);
  };

  const handleStatusChange = (status) => {
    setSelectedStatus(status);
    setOffset(0);
  };

  const handleRetry = useCallback(() => {
    setReloadTick((prev) => prev + 1);
  }, []);

  const hasActiveFilters =
    selectedCategory !== "All" ||
    selectedStatus !== "All" ||
    sortBy !== "nearest";

  const resetFilters = () => {
    setSelectedCategory("All");
    setSelectedStatus("All");
    setSortBy("nearest");
    setOffset(0);
  };

  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const rangeStart = total === 0 ? 0 : offset + 1;
  const rangeEnd = Math.min(offset + deadlines.length, total);

  return (
    <div className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
      {/* Header + Summary Counters */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50 dark:border-white/[0.07] dark:bg-[#0B1120]/85 dark:shadow-none">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-center gap-3.5">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-amber-200 bg-amber-50 text-amber-600 dark:border-amber-500/30 dark:bg-amber-500/15 dark:text-amber-300">
              <CalendarClock className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="font-display text-xl font-bold tracking-tight text-slate-900 dark:text-white">
                  Upcoming Deadlines
                </h1>
                <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700 tabular-nums dark:border-white/[0.08] dark:bg-slate-800 dark:text-slate-300">
                  {isLoading
                    ? "Loading..."
                    : `${total} matching`}
                </span>
              </div>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Deadlines extracted from official MITS Gwalior notices and
                circular PDFs.
              </p>
            </div>
          </div>

          {/* Count Summary Cards */}
          <div className="grid grid-cols-3 gap-2.5 sm:gap-3">
            <div className="rounded-xl border border-indigo-200/80 bg-indigo-50/70 px-3 py-2 text-center dark:border-indigo-500/25 dark:bg-indigo-500/10">
              <div className="flex items-center justify-center gap-1 text-[11px] font-medium text-indigo-700 dark:text-indigo-300">
                <CalendarCheck2 className="h-3.5 w-3.5" />
                <span>Active</span>
              </div>
              <p className="mt-0.5 font-display text-lg font-bold tabular-nums text-slate-900 dark:text-white">
                {isLoading ? "–" : stats.upcoming}
              </p>
            </div>

            <div className="rounded-xl border border-rose-200/90 bg-rose-50/80 px-3 py-2 text-center dark:border-rose-500/30 dark:bg-rose-500/15">
              <div className="flex items-center justify-center gap-1 text-[11px] font-medium text-rose-700 dark:text-rose-300">
                <AlertTriangle className="h-3.5 w-3.5" />
                <span>Due Soon</span>
              </div>
              <p className="mt-0.5 font-display text-lg font-bold tabular-nums text-rose-700 dark:text-rose-200">
                {isLoading ? "–" : stats.dueSoon}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-100/80 px-3 py-2 text-center dark:border-white/[0.08] dark:bg-slate-800/70">
              <div className="flex items-center justify-center gap-1 text-[11px] font-medium text-slate-600 dark:text-slate-400">
                <Clock4 className="h-3.5 w-3.5" />
                <span>Expired</span>
              </div>
              <p className="mt-0.5 font-display text-lg font-bold tabular-nums text-slate-700 dark:text-slate-300">
                {isLoading ? "–" : stats.expired}
              </p>
            </div>
          </div>
        </div>

        {/* Category Filters, Status Tabs & Sort Control */}
        <div className="mt-5 space-y-3 border-t border-slate-100 pt-4 dark:border-white/[0.06]">
          <div className="flex flex-wrap items-center justify-between gap-3">
            {/* Category Pills */}
            <div className="flex flex-wrap items-center gap-2">
              <span className="mr-1 inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                <Filter className="h-3.5 w-3.5" />
                Category
              </span>
              {CATEGORIES.map((category) => {
                const active = selectedCategory === category;
                return (
                  <button
                    key={category}
                    type="button"
                    onClick={() => handleCategoryChange(category)}
                    className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
                      active
                        ? "border-indigo-300 bg-indigo-50 text-indigo-700 dark:border-indigo-500/40 dark:bg-indigo-500/20 dark:text-indigo-200"
                        : "border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:text-slate-900 dark:border-white/[0.08] dark:bg-slate-900/60 dark:text-slate-400 dark:hover:text-white"
                    }`}
                  >
                    {category}
                  </button>
                );
              })}
            </div>

            {/* Sort Dropdown */}
            <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-400">
              <ArrowUpDown className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400" />
              <span className="font-medium">Sort:</span>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                aria-label="Sort deadlines"
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-800 outline-none transition focus:border-indigo-400 dark:border-white/[0.08] dark:bg-slate-900 dark:text-slate-200 dark:focus:border-indigo-500/50"
              >
                {SORT_OPTIONS.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            {/* Status Filter Pills */}
            <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-slate-200/90 bg-slate-50/80 p-1 dark:border-white/[0.07] dark:bg-slate-900/70">
              {STATUS_FILTERS.map((status) => {
                const active = selectedStatus === status;
                return (
                  <button
                    key={status}
                    type="button"
                    onClick={() => handleStatusChange(status)}
                    className={`rounded-lg px-3 py-1 text-xs font-medium transition ${
                      active
                        ? "bg-white text-indigo-700 shadow-sm dark:bg-indigo-500/25 dark:text-indigo-200 dark:shadow-none"
                        : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                    }`}
                  >
                    {status}
                  </button>
                );
              })}
            </div>

            {hasActiveFilters && (
              <button
                type="button"
                onClick={resetFilters}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:border-indigo-300 hover:text-indigo-700 dark:border-white/[0.08] dark:bg-slate-900 dark:text-slate-300 dark:hover:border-indigo-500/40 dark:hover:text-white"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Reset filters</span>
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Loading, Error, Empty, or Deadlines Grid */}
      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <DeadlineSkeletonCard />
          <DeadlineSkeletonCard />
          <DeadlineSkeletonCard />
          <DeadlineSkeletonCard />
          <DeadlineSkeletonCard />
          <DeadlineSkeletonCard />
        </div>
      ) : error ? (
        <div
          role="alert"
          className="flex flex-col items-center justify-center rounded-2xl border border-rose-200/80 bg-rose-50/50 px-6 py-14 text-center dark:border-rose-500/25 dark:bg-rose-950/15"
        >
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border border-rose-200 bg-white text-rose-600 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-400">
            <AlertCircle className="h-6 w-6" />
          </div>
          <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
            Unable to load deadlines
          </h2>
          <p className="mt-1.5 max-w-md text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            {error}
          </p>
          <button
            type="button"
            onClick={handleRetry}
            className="mt-5 inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-white px-4 py-2 text-xs font-semibold text-rose-700 shadow-sm transition hover:bg-rose-50 dark:border-rose-500/30 dark:bg-slate-900 dark:text-rose-300 dark:shadow-none dark:hover:bg-rose-500/15"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            <span>Retry</span>
          </button>
        </div>
      ) : sortedDeadlines.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white/80 px-6 py-14 text-center dark:border-slate-800 dark:bg-slate-900/40">
          <CalendarClock className="mb-3 h-10 w-10 text-slate-400 dark:text-slate-500" />
          <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
            No deadlines found
          </h2>
          <p className="mt-1.5 max-w-md text-xs leading-relaxed text-slate-500 dark:text-slate-400">
            No extracted MITS Gwalior deadlines match{" "}
            <span className="font-medium text-slate-700 dark:text-slate-300">
              {selectedCategory}
            </span>{" "}
            ({selectedStatus}).
          </p>
          {hasActiveFilters ? (
            <button
              type="button"
              onClick={resetFilters}
              className="mt-5 inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-indigo-500/20 transition hover:brightness-110"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Reset filters</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={handleRetry}
              className="mt-5 inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-medium text-slate-700 transition hover:border-indigo-300 hover:text-indigo-700 dark:border-white/[0.08] dark:bg-slate-900 dark:text-slate-300"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Refresh</span>
            </button>
          )}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {sortedDeadlines.map((deadline) => (
              <DeadlineCard
                key={deadline.id}
                deadline={deadline}
                onOpenNotice={onPreviewNotice}
                onAskAI={onAskAI}
              />
            ))}
          </div>

          {total > PAGE_SIZE && (
            <nav
              aria-label="Deadlines pagination"
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/90 bg-white px-4 py-3 shadow-sm shadow-slate-200/40 dark:border-white/[0.07] dark:bg-[#0B1120]/85 dark:shadow-none"
            >
              <p className="text-xs text-slate-600 tabular-nums dark:text-slate-400">
                Showing{" "}
                <span className="font-semibold text-slate-900 dark:text-white">
                  {rangeStart}–{rangeEnd}
                </span>{" "}
                of{" "}
                <span className="font-semibold text-slate-900 dark:text-white">
                  {total}
                </span>{" "}
                deadlines
              </p>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={offset === 0 || isLoading}
                  onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 disabled:cursor-not-allowed disabled:opacity-45 dark:border-white/[0.08] dark:bg-slate-900 dark:text-slate-300 dark:hover:border-indigo-500/40 dark:hover:bg-slate-800 dark:hover:text-white"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                  <span>Previous</span>
                </button>

                <span className="px-2 text-xs font-medium text-slate-600 tabular-nums dark:text-slate-300">
                  Page {currentPage} of {totalPages}
                </span>

                <button
                  type="button"
                  disabled={offset + PAGE_SIZE >= total || isLoading}
                  onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 disabled:cursor-not-allowed disabled:opacity-45 dark:border-white/[0.08] dark:bg-slate-900 dark:text-slate-300 dark:hover:border-indigo-500/40 dark:hover:bg-slate-800 dark:hover:text-white"
                >
                  <span>Next</span>
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </nav>
          )}
        </>
      )}
    </div>
  );
}
