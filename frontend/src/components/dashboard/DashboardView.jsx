import { Info, Sparkles } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { INSTITUTION_INFO } from "../../data/mockData";
import { fetchDeadlines, fetchNotices } from "../../services/api";
import { ChatPromptBox } from "./ChatPromptBox";
import { QuickActionCards } from "./QuickActionCards";
import { RecentNoticesSection } from "./RecentNoticesSection";
import { UpcomingDeadlinesSection } from "./UpcomingDeadlinesSection";

export function DashboardView({
  promptInput,
  isResponding = false,
  onPromptInputChange,
  onAskAI,
  onQuickAction,
  onNavigate,
  onPreviewNotice,
  prioritizeExams = true,
}) {
  const [notices, setNotices] = useState([]);
  const [isLoadingNotices, setIsLoadingNotices] = useState(true);
  const [noticesError, setNoticesError] = useState(null);
  const [noticesReloadTick, setNoticesReloadTick] = useState(0);

  const [deadlines, setDeadlines] = useState([]);
  const [isLoadingDeadlines, setIsLoadingDeadlines] = useState(true);
  const [deadlinesError, setDeadlinesError] = useState(null);
  const [deadlinesReloadTick, setDeadlinesReloadTick] = useState(0);

  const handleRetryNotices = useCallback(() => {
    setNoticesReloadTick((prev) => prev + 1);
  }, []);

  const handleRetryDeadlines = useCallback(() => {
    setDeadlinesReloadTick((prev) => prev + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function loadRecentNotices() {
      setIsLoadingNotices(true);
      setNoticesError(null);

      try {
        const result = await fetchNotices(
          {
            limit: prioritizeExams ? 12 : 4,
            offset: 0,
          },
          { signal: controller.signal }
        );

        if (!active) return;

        const items = prioritizeExams
          ? [...result.items].sort((a, b) => {
              const aExam = a.category === "Examination" ? 0 : 1;
              const bExam = b.category === "Examination" ? 0 : 1;
              if (aExam !== bExam) return aExam - bExam;
              return (
                (a.daysAgo ?? Number.MAX_SAFE_INTEGER) -
                (b.daysAgo ?? Number.MAX_SAFE_INTEGER)
              );
            })
          : result.items;

        setNotices(items.slice(0, 4));
      } catch (err) {
        if (!active || err?.code === "ABORTED") return;
        setNotices([]);
        setNoticesError(
          err?.message || "Failed to fetch notices from the FastAPI backend."
        );
      } finally {
        if (active) {
          setIsLoadingNotices(false);
        }
      }
    }

    loadRecentNotices();

    return () => {
      active = false;
      controller.abort();
    };
  }, [prioritizeExams, noticesReloadTick]);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function loadUpcomingDeadlines() {
      setIsLoadingDeadlines(true);
      setDeadlinesError(null);

      try {
        const [dueSoonRes, upcomingRes] = await Promise.all([
          fetchDeadlines(
            { status: "Due Soon", limit: 4, offset: 0 },
            { signal: controller.signal }
          ),
          fetchDeadlines(
            { status: "Upcoming", limit: 4, offset: 0 },
            { signal: controller.signal }
          ),
        ]);

        if (!active) return;

        const combined = [...dueSoonRes.items, ...upcomingRes.items].slice(0, 4);
        setDeadlines(combined);
      } catch (err) {
        if (!active || err?.code === "ABORTED") return;
        setDeadlines([]);
        setDeadlinesError(
          err?.message || "Failed to fetch deadlines from the FastAPI backend."
        );
      } finally {
        if (active) {
          setIsLoadingDeadlines(false);
        }
      }
    }

    loadUpcomingDeadlines();

    return () => {
      active = false;
      controller.abort();
    };
  }, [deadlinesReloadTick]);

  return (
    <div className="mx-auto w-full max-w-6xl space-y-7 px-4 py-6 sm:space-y-8 sm:px-6 lg:px-8 lg:py-8">
      {/* Hero Welcome & Prominent Chatbot Input */}
      <section className="relative overflow-hidden rounded-3xl border border-slate-200/90 bg-gradient-to-b from-indigo-50/90 via-white to-slate-50/80 px-5 py-8 text-center shadow-lg shadow-slate-200/50 sm:px-8 sm:py-11 dark:border-white/[0.07] dark:from-indigo-950/35 dark:via-[#0B1120]/90 dark:to-[#0B1120]/95 dark:shadow-2xl dark:shadow-black/30">
        <div className="pointer-events-none absolute -top-24 left-1/2 h-56 w-96 -translate-x-1/2 rounded-full bg-indigo-500/10 blur-3xl dark:bg-indigo-500/15" />

        <div className="relative mx-auto max-w-3xl">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/90 px-3.5 py-1 text-xs font-medium text-indigo-700 shadow-sm dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-300 dark:shadow-none">
            <Sparkles className="h-3.5 w-3.5 text-cyan-600 dark:text-cyan-400" />
            <span>{INSTITUTION_INFO.fullName}</span>
          </div>

          <h1 className="font-display text-2xl font-bold tracking-tight text-slate-900 sm:text-4xl dark:text-white">
            Welcome to CampusMate AI
          </h1>

          <p className="mt-2 text-sm text-slate-600 sm:text-base dark:text-slate-400">
            Your intelligent college information assistant.
          </p>

          <div className="mt-7">
            <ChatPromptBox
              value={promptInput}
              isResponding={isResponding}
              onChange={onPromptInputChange}
              onSubmit={onAskAI}
            />
          </div>
        </div>
      </section>

      {/* Quick Action Cards */}
      <QuickActionCards onSelectAction={onQuickAction} />

      {/* Main Content Bento Grid: Recent Notices (Live) + Upcoming Deadlines (Live) */}
      <div className="grid items-stretch gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <RecentNoticesSection
            notices={notices}
            isLoading={isLoadingNotices}
            error={noticesError}
            onRetry={handleRetryNotices}
            onViewAll={() => onNavigate("notices")}
            onPreviewNotice={onPreviewNotice}
            onAskAI={onAskAI}
          />
        </div>

        <div className="lg:col-span-5">
          <UpcomingDeadlinesSection
            deadlines={deadlines}
            isLoading={isLoadingDeadlines}
            error={deadlinesError}
            onRetry={handleRetryDeadlines}
            onViewAll={() => onNavigate("deadlines")}
            onPreviewNotice={onPreviewNotice}
            onAskAI={onAskAI}
          />
        </div>
      </div>

      {/* Live Backend Status Notice */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-dashed border-slate-300 bg-white/70 px-4 py-3 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-400">
        <div className="flex items-start gap-2 sm:items-center">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600 sm:mt-0 dark:text-indigo-400" />
          <span>
            <strong className="font-semibold text-slate-800 dark:text-slate-200">
              Live Backend Connected:
            </strong>{" "}
            Dashboard Recent Notices, Notice Explorer, Upcoming Deadlines, and
            AI Chat are powered by the FastAPI + SQLite + Gemini backend.
          </span>
        </div>
        <span className="rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:border-transparent dark:bg-slate-800/90 dark:text-slate-300">
          CampusMate AI v0.3
        </span>
      </div>
    </div>
  );
}
