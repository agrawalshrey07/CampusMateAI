import {
  AlertCircle,
  CalendarRange,
  ChevronLeft,
  ChevronRight,
  FileSearch,
  Filter,
  RefreshCw,
  RotateCcw,
  Search,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { fetchNotices, getDateRangeFromDays } from "../../services/api";
import { NoticeCard } from "./NoticeCard";

const PAGE_SIZE = 10;
const SEARCH_DEBOUNCE_MS = 350;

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

const DATE_FILTERS = [
  { id: "7", label: "Last 7 days", days: 7 },
  { id: "10", label: "Last 10 days", days: 10 },
  { id: "30", label: "Last 30 days", days: 30 },
  { id: "all", label: "All Notices", days: null },
];

function NoticeExplorerSkeletonCard() {
  return (
    <div
      aria-hidden="true"
      className="animate-pulse rounded-2xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/40 dark:border-white/[0.07] dark:bg-slate-900/55 dark:shadow-none"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="h-5 w-24 rounded-full bg-slate-200 dark:bg-slate-800" />
          <div className="h-5 w-12 rounded-full bg-slate-200/80 dark:bg-slate-800/80" />
        </div>
        <div className="h-3.5 w-20 rounded bg-slate-200 dark:bg-slate-800" />
      </div>
      <div className="mt-3 h-4 w-5/6 rounded bg-slate-200 dark:bg-slate-800" />
      <div className="mt-2 h-3 w-full rounded bg-slate-200/75 dark:bg-slate-800/70" />
      <div className="mt-1.5 h-3 w-2/3 rounded bg-slate-200/75 dark:bg-slate-800/70" />
      <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 dark:border-white/[0.06]">
        <div className="h-3.5 w-24 rounded bg-slate-200 dark:bg-slate-800" />
        <div className="flex gap-2">
          <div className="h-6 w-16 rounded-lg bg-slate-200 dark:bg-slate-800" />
          <div className="h-6 w-20 rounded-lg bg-slate-200 dark:bg-slate-800" />
        </div>
      </div>
    </div>
  );
}

export function NoticeExplorerView({ onPreviewNotice, onAskAI }) {
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("All");
  const [selectedDateFilter, setSelectedDateFilter] = useState("all");
  const [offset, setOffset] = useState(0);

  const [notices, setNotices] = useState([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadTick, setReloadTick] = useState(0);

  const activeDateOption =
    DATE_FILTERS.find((item) => item.id === selectedDateFilter) ??
    DATE_FILTERS[3];

  // Debounce search input to avoid querying backend on every keystroke
  useEffect(() => {
    const trimmed = searchInput.trim();
    if (trimmed === debouncedSearch) return undefined;

    const delay = trimmed === "" ? 0 : SEARCH_DEBOUNCE_MS;
    const timer = setTimeout(() => {
      setDebouncedSearch(trimmed);
      setOffset(0);
    }, delay);

    return () => clearTimeout(timer);
  }, [searchInput, debouncedSearch]);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function loadNotices() {
      setIsLoading(true);
      setError(null);

      try {
        const dateRange = activeDateOption.days
          ? getDateRangeFromDays(activeDateOption.days)
          : { startDate: null, endDate: null };

        const result = await fetchNotices(
          {
            search: debouncedSearch || undefined,
            category: selectedCategory,
            startDate: dateRange.startDate,
            endDate: dateRange.endDate,
            limit: PAGE_SIZE,
            offset,
          },
          { signal: controller.signal }
        );

        if (!active) return;

        setNotices(result.items);
        setTotal(result.total);
      } catch (err) {
        if (!active || err?.code === "ABORTED") return;
        setNotices([]);
        setTotal(0);
        setError(
          err?.message || "Unable to fetch notices from the FastAPI backend."
        );
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    }

    loadNotices();

    return () => {
      active = false;
      controller.abort();
    };
  }, [debouncedSearch, selectedCategory, activeDateOption, offset, reloadTick]);

  const handleCategoryChange = (category) => {
    setSelectedCategory(category);
    setOffset(0);
  };

  const handleDateFilterChange = (filterId) => {
    setSelectedDateFilter(filterId);
    setOffset(0);
  };

  const handleClearSearch = () => {
    setSearchInput("");
    setDebouncedSearch("");
    setOffset(0);
  };

  const resetFilters = () => {
    setSearchInput("");
    setDebouncedSearch("");
    setSelectedCategory("All");
    setSelectedDateFilter("all");
    setOffset(0);
  };

  const handleRetry = useCallback(() => {
    setReloadTick((prev) => prev + 1);
  }, []);

  const hasActiveFilters =
    Boolean(searchInput.trim()) ||
    selectedCategory !== "All" ||
    selectedDateFilter !== "all";

  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const rangeStart = total === 0 ? 0 : offset + 1;
  const rangeEnd = Math.min(offset + notices.length, total);

  return (
    <div className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
      {/* Header & Search */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50 dark:border-white/[0.07] dark:bg-[#0B1120]/85 dark:shadow-none">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-3.5">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-600 dark:border-indigo-500/30 dark:bg-indigo-500/15 dark:text-indigo-300">
              <FileSearch className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="font-display text-xl font-bold tracking-tight text-slate-900 dark:text-white">
                  Notice Explorer
                </h1>
                <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700 tabular-nums dark:border-white/[0.08] dark:bg-slate-800 dark:text-slate-300">
                  {isLoading
                    ? "Loading..."
                    : `${total} notice${total === 1 ? "" : "s"}`}
                </span>
              </div>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Search and filter official MITS Gwalior notices by category,
                date window, or keywords.
              </p>
            </div>
          </div>

          <div className="relative w-full md:w-80">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 dark:text-slate-500" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by title or PDF keywords..."
              aria-label="Search notices"
              className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-2.5 pl-10 pr-9 text-xs text-slate-900 placeholder-slate-400 outline-none transition focus:border-indigo-400 focus:bg-white dark:border-white/[0.08] dark:bg-slate-900/80 dark:text-slate-100 dark:placeholder-slate-500 dark:focus:border-indigo-500/50 dark:focus:bg-slate-900"
            />
            {searchInput && (
              <button
                type="button"
                onClick={handleClearSearch}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-400 transition hover:bg-slate-200/70 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                aria-label="Clear search"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>

        {/* Category & Date Filter Bar */}
        <div className="mt-5 flex flex-col gap-4 border-t border-slate-100 pt-4 dark:border-white/[0.06]">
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
                      ? "border-indigo-300 bg-indigo-50 text-indigo-700 shadow-sm shadow-indigo-500/10 dark:border-indigo-500/40 dark:bg-indigo-500/20 dark:text-indigo-200 dark:shadow-none"
                      : "border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:text-slate-900 dark:border-white/[0.08] dark:bg-slate-900/60 dark:text-slate-400 dark:hover:border-white/20 dark:hover:text-white"
                  }`}
                >
                  {category}
                </button>
              );
            })}
          </div>

          {/* Date Range Pills + Reset */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="mr-1 inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                <CalendarRange className="h-3.5 w-3.5" />
                Date
              </span>

              <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-slate-200/90 bg-slate-50/80 p-1 dark:border-white/[0.07] dark:bg-slate-900/70">
                {DATE_FILTERS.map((item) => {
                  const active = selectedDateFilter === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleDateFilterChange(item.id)}
                      className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                        active
                          ? "bg-white text-indigo-700 shadow-sm dark:bg-indigo-500/25 dark:text-indigo-200 dark:shadow-none"
                          : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                      }`}
                    >
                      {item.label}
                    </button>
                  );
                })}
              </div>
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

      {/* Loading, Error, Empty, or Notices Grid */}
      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <NoticeExplorerSkeletonCard />
          <NoticeExplorerSkeletonCard />
          <NoticeExplorerSkeletonCard />
          <NoticeExplorerSkeletonCard />
          <NoticeExplorerSkeletonCard />
          <NoticeExplorerSkeletonCard />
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
            Unable to load notices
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
      ) : notices.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white/80 px-6 py-14 text-center dark:border-slate-800 dark:bg-slate-900/40">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border border-slate-200 bg-slate-50 text-slate-400 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-500">
            <FileSearch className="h-6 w-6" />
          </div>
          <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
            No matching notices found
          </h2>
          <p className="mt-1.5 max-w-md text-xs leading-relaxed text-slate-500 dark:text-slate-400">
            No MITS Gwalior notices match{" "}
            {debouncedSearch ? `"${debouncedSearch}"` : "your selected filters"}{" "}
            in{" "}
            <span className="font-medium text-slate-700 dark:text-slate-300">
              {selectedCategory}
            </span>{" "}
            ({activeDateOption.label}).
          </p>
          {hasActiveFilters ? (
            <button
              type="button"
              onClick={resetFilters}
              className="mt-5 inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-indigo-500/20 transition hover:brightness-110"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Reset all filters</span>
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
            {notices.map((notice) => (
              <NoticeCard
                key={notice.id}
                notice={notice}
                onPreview={onPreviewNotice}
                onAskAI={onAskAI}
              />
            ))}
          </div>

          {/* Pagination Controls */}
          {total > PAGE_SIZE && (
            <nav
              aria-label="Notices pagination"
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
                notices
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
