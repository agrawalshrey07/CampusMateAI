import { ArrowUpRight, CalendarClock, FileSpreadsheet, Sparkles } from "lucide-react";
import { QUICK_ACTIONS } from "../../data/mockData";

const ICON_MAP = {
  "summarize-10-days": Sparkles,
  "exam-updates": FileSpreadsheet,
  "upcoming-deadlines": CalendarClock,
};

const ACCENT_MAP = {
  indigo: {
    iconWrap:
      "border-indigo-200 bg-indigo-50 text-indigo-600 dark:border-indigo-500/30 dark:bg-indigo-500/15 dark:text-indigo-300",
    hoverBorder: "hover:border-indigo-300 dark:hover:border-indigo-500/40",
    metaBadge:
      "border-indigo-200 bg-indigo-50 text-indigo-700 dark:border-indigo-500/20 dark:bg-indigo-500/10 dark:text-indigo-300",
  },
  cyan: {
    iconWrap:
      "border-cyan-200 bg-cyan-50 text-cyan-700 dark:border-cyan-500/30 dark:bg-cyan-500/15 dark:text-cyan-300",
    hoverBorder: "hover:border-cyan-300 dark:hover:border-cyan-500/40",
    metaBadge:
      "border-cyan-200 bg-cyan-50 text-cyan-700 dark:border-cyan-500/20 dark:bg-cyan-500/10 dark:text-cyan-300",
  },
  amber: {
    iconWrap:
      "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/15 dark:text-amber-300",
    hoverBorder: "hover:border-amber-300 dark:hover:border-amber-500/40",
    metaBadge:
      "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/20 dark:bg-amber-500/10 dark:text-amber-300",
  },
};

export function QuickActionCards({ onSelectAction }) {
  return (
    <section aria-label="Quick actions">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {QUICK_ACTIONS.map((action, index) => {
          const Icon = ICON_MAP[action.id] ?? Sparkles;
          const styles = ACCENT_MAP[action.accent] ?? ACCENT_MAP.indigo;

          return (
            <button
              key={action.id}
              type="button"
              onClick={() => onSelectAction(action)}
              style={{ animationDelay: `${index * 60}ms` }}
              className={`group relative flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white p-5 text-left shadow-sm shadow-slate-200/60 backdrop-blur-md transition-all duration-200 hover:-translate-y-0.5 hover:shadow-lg hover:shadow-slate-300/40 animate-fade-up [&:nth-child(3)]:sm:col-span-2 [&:nth-child(3)]:lg:col-span-1 dark:border-white/[0.08] dark:bg-slate-900/55 dark:shadow-none dark:hover:bg-slate-900/90 dark:hover:shadow-xl dark:hover:shadow-black/30 ${styles.hoverBorder}`}
            >
              <div>
                <div className="mb-4 flex items-center justify-between gap-2">
                  <div
                    className={`flex h-10 w-10 items-center justify-center rounded-xl border transition-transform duration-200 group-hover:scale-105 ${styles.iconWrap}`}
                  >
                    <Icon className="h-5 w-5" />
                  </div>

                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${styles.metaBadge}`}
                  >
                    {action.meta}
                  </span>
                </div>

                <h3 className="font-display text-[15px] font-semibold text-slate-900 transition-colors group-hover:text-indigo-700 dark:text-white dark:group-hover:text-indigo-200">
                  {action.title}
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                  {action.description}
                </p>
              </div>

              <div className="mt-4 flex items-center gap-1 text-xs font-medium text-slate-700 transition-colors group-hover:text-indigo-700 dark:text-slate-300 dark:group-hover:text-white">
                <span>Run quick action</span>
                <ArrowUpRight className="h-3.5 w-3.5 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
