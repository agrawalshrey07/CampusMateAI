import {
  Building2,
  Menu,
  MessageSquarePlus,
  Moon,
  Sparkles,
  Sun,
} from "lucide-react";
import { INSTITUTION_INFO } from "../../data/mockData";

const VIEW_LABELS = {
  dashboard: "Dashboard",
  chat: "AI Chat Assistant",
  notices: "Notice Explorer",
  deadlines: "Upcoming Deadlines",
  settings: "Settings",
};

export function TopBar({
  activeView,
  theme,
  backendOnline = null,
  onToggleTheme,
  onToggleSidebar,
  onNewChat,
}) {
  const isDark = theme === "dark";

  return (
    <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between border-b border-slate-200/80 bg-white/80 px-4 backdrop-blur-xl transition-colors sm:px-6 lg:px-8 dark:border-white/[0.06] dark:bg-[#070B14]/80">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onToggleSidebar}
          className="rounded-xl border border-slate-200 bg-white p-2 text-slate-600 shadow-sm transition hover:bg-slate-100 hover:text-slate-900 lg:hidden dark:border-white/[0.08] dark:bg-slate-900/80 dark:text-slate-300 dark:shadow-none dark:hover:bg-slate-800 dark:hover:text-white"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>

        <div className="flex items-center gap-2.5">
          <span className="hidden text-xs font-medium text-slate-400 sm:inline dark:text-slate-500">
            CampusMate AI
          </span>
          <span className="hidden text-slate-300 sm:inline dark:text-slate-700">
            /
          </span>
          <span className="font-display text-sm font-semibold text-slate-900 dark:text-slate-100">
            {VIEW_LABELS[activeView] ?? "Dashboard"}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-2.5">
        <div className="hidden items-center gap-1.5 rounded-full border border-slate-200 bg-slate-100/80 px-3 py-1.5 text-xs font-medium text-slate-700 sm:flex dark:border-white/[0.08] dark:bg-slate-900/70 dark:text-slate-300">
          <Building2 className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400" />
          <span>{INSTITUTION_INFO.name}</span>
        </div>

        {backendOnline !== null && (
          <div
            className={`hidden items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium md:flex ${
              backendOnline
                ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/25 dark:bg-emerald-500/10 dark:text-emerald-300"
                : "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-500/25 dark:bg-rose-500/10 dark:text-rose-300"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                backendOnline
                  ? "bg-emerald-500 animate-pulse-soft dark:bg-emerald-400"
                  : "bg-rose-500 dark:bg-rose-400"
              }`}
            />
            <span>{backendOnline ? "API Connected" : "API Offline"}</span>
          </div>
        )}

        <button
          type="button"
          onClick={onToggleTheme}
          aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
          title={isDark ? "Switch to light mode" : "Switch to dark mode"}
          className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 shadow-sm transition hover:border-indigo-300 hover:bg-slate-50 hover:text-indigo-700 active:scale-[0.98] dark:border-white/[0.08] dark:bg-slate-900/80 dark:text-slate-300 dark:shadow-none dark:hover:border-indigo-500/40 dark:hover:bg-slate-800 dark:hover:text-white"
        >
          {isDark ? (
            <>
              <Sun className="h-4 w-4 text-amber-400" />
              <span className="hidden sm:inline">Light</span>
            </>
          ) : (
            <>
              <Moon className="h-4 w-4 text-indigo-600" />
              <span className="hidden sm:inline">Dark</span>
            </>
          )}
        </button>

        <button
          type="button"
          onClick={onNewChat}
          className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 px-3.5 text-xs font-semibold text-white shadow-md shadow-indigo-500/20 transition hover:brightness-110 active:scale-[0.98]"
        >
          <MessageSquarePlus className="h-3.5 w-3.5" />
          <span>Ask AI</span>
          <Sparkles className="hidden h-3 w-3 opacity-80 sm:inline" />
        </button>
      </div>
    </header>
  );
}
