import {
  CalendarClock,
  FileSearch,
  GraduationCap,
  LayoutDashboard,
  MessageSquareText,
  Settings,
  Sparkles,
  X,
} from "lucide-react";
import { INSTITUTION_INFO } from "../../data/mockData";

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "chat", label: "AI Chat", icon: MessageSquareText },
  { id: "notices", label: "Notice Explorer", icon: FileSearch },
  {
    id: "deadlines",
    label: "Upcoming Deadlines",
    icon: CalendarClock,
  },
  { id: "settings", label: "Settings", icon: Settings },
];

export function Sidebar({
  activeView,
  onSelectView,
  isOpen,
  onClose,
  showDeadlineBadge = true,
  dueSoonCount = null,
}) {
  return (
    <>
      {isOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/50 backdrop-blur-sm lg:hidden dark:bg-slate-950/75"
          onClick={onClose}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 flex-col border-r border-slate-200/90 bg-white/95 backdrop-blur-xl transition-transform duration-300 ease-out xl:w-[272px] lg:static lg:translate-x-0 dark:border-white/[0.07] dark:bg-[#0A0F1D]/95 ${
          isOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand Header */}
        <div className="flex h-16 items-center justify-between border-b border-slate-200/80 px-5 dark:border-white/[0.06]">
          <button
            type="button"
            onClick={() => {
              onSelectView("dashboard");
              onClose();
            }}
            className="flex items-center gap-3 text-left"
          >
            <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 via-indigo-600 to-cyan-500 shadow-lg shadow-indigo-500/25">
              <GraduationCap className="h-5 w-5 text-white" />
              <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-emerald-400 dark:border-[#0A0F1D]" />
            </div>
            <div>
              <span className="block font-display text-[15px] font-bold tracking-tight text-slate-900 dark:text-white">
                CampusMate AI
              </span>
              <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                {INSTITUTION_INFO.name}
              </p>
            </div>
          </button>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900 lg:hidden dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav
          className="flex-1 space-y-1 overflow-y-auto px-3 py-5"
          aria-label="Main navigation"
        >
          <p className="mb-2.5 px-3 text-[10px] font-semibold uppercase tracking-widest text-slate-400 dark:text-slate-500">
            Workspace
          </p>

          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeView === item.id;
            const badgeText =
              item.id === "deadlines" &&
              showDeadlineBadge &&
              typeof dueSoonCount === "number" &&
              dueSoonCount > 0
                ? String(dueSoonCount)
                : null;

            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectView(item.id);
                  onClose();
                }}
                className={`group relative flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-[13.5px] font-medium transition-all duration-200 ${
                  isActive
                    ? "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200/80 dark:bg-gradient-to-r dark:from-indigo-500/15 dark:via-indigo-500/10 dark:to-transparent dark:text-white dark:shadow-sm dark:ring-indigo-500/30"
                    : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-white/[0.04] dark:hover:text-slate-100"
                }`}
              >
                {isActive && (
                  <span className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r-full bg-gradient-to-b from-indigo-500 to-cyan-500 dark:from-indigo-400 dark:to-cyan-400" />
                )}

                <span className="flex items-center gap-3">
                  <Icon
                    className={`h-4 w-4 shrink-0 transition-colors ${
                      isActive
                        ? "text-indigo-600 dark:text-indigo-400"
                        : "text-slate-400 group-hover:text-slate-700 dark:text-slate-500 dark:group-hover:text-slate-300"
                    }`}
                  />
                  <span className="truncate">{item.label}</span>
                </span>

                {badgeText && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold tabular-nums ${
                      isActive
                        ? "bg-indigo-100 text-indigo-700 dark:bg-indigo-500/25 dark:text-indigo-200"
                        : "bg-slate-100 text-slate-600 group-hover:bg-slate-200/70 dark:bg-slate-800/90 dark:text-slate-400 dark:group-hover:text-slate-200"
                    }`}
                  >
                    {badgeText}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Bottom Campus Status & Profile */}
        <div className="space-y-3 border-t border-slate-200/80 p-4 dark:border-white/[0.06]">
          <div className="rounded-xl border border-indigo-200/70 bg-gradient-to-br from-indigo-50 via-white to-cyan-50/70 p-3.5 dark:border-indigo-500/20 dark:from-indigo-500/10 dark:via-slate-900/60 dark:to-cyan-500/5">
            <div className="flex items-center gap-2 text-xs font-semibold text-indigo-700 dark:text-indigo-200">
              <Sparkles className="h-3.5 w-3.5 text-cyan-600 dark:text-cyan-400" />
              <span>MITS Notice Intelligence</span>
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-600 dark:text-slate-400">
              Grounded in official MITS Gwalior circulars, extracted PDFs, and
              deadlines.
            </p>
          </div>

          <div className="flex items-center gap-3 rounded-xl border border-slate-200/80 bg-slate-50/80 px-3 py-2.5 dark:border-white/[0.06] dark:bg-white/[0.02]">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-600 to-cyan-600 text-xs font-bold text-white shadow-sm">
              MG
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-slate-800 dark:text-slate-200">
                MITS Student
              </p>
              <p className="truncate text-[11px] text-slate-500">
                {INSTITUTION_INFO.academicTerm}
              </p>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
