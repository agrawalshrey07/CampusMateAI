import { ArrowUp, CalendarRange, FileText, Sparkles } from "lucide-react";
import { PROMPT_SUGGESTIONS } from "../../data/mockData";

export function ChatPromptBox({ value, isResponding = false, onChange, onSubmit }) {
  const handleSubmit = (event) => {
    event.preventDefault();
    if (!value.trim() || isResponding) return;
    onSubmit(value.trim());
  };

  return (
    <div className="mx-auto w-full max-w-3xl">
      <form onSubmit={handleSubmit} className="group relative">
        {/* Ambient gradient halo on hover / focus */}
        <div className="pointer-events-none absolute -inset-0.5 rounded-2xl bg-gradient-to-r from-indigo-500/25 via-cyan-500/20 to-indigo-500/25 opacity-40 blur-md transition duration-300 group-focus-within:opacity-95 group-hover:opacity-70 dark:from-indigo-500/30 dark:via-cyan-500/20 dark:to-indigo-500/30 dark:opacity-50" />

        <div className="relative overflow-hidden rounded-2xl border border-slate-200/90 bg-white/95 p-3.5 shadow-xl shadow-slate-900/5 backdrop-blur-xl transition-colors group-focus-within:border-indigo-400 sm:p-4 dark:border-white/[0.1] dark:bg-[#0D1322]/95 dark:shadow-2xl dark:shadow-black/40 dark:group-focus-within:border-indigo-400/50">
          <div className="flex items-start gap-3">
            <div className="mt-0.5 hidden h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-600 sm:flex dark:border-indigo-500/30 dark:bg-gradient-to-br dark:from-indigo-500/20 dark:to-cyan-500/20 dark:text-indigo-300">
              <Sparkles className="h-4 w-4" />
            </div>

            <textarea
              rows={2}
              value={value}
              onChange={(e) => onChange(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  if (value.trim() && !isResponding) {
                    onSubmit(value.trim());
                  }
                }
              }}
              placeholder="Ask CampusMate AI about MITS Gwalior notices, exam dates, scholarships, or circulars..."
              className="min-h-[52px] w-full resize-none bg-transparent py-1 text-left text-sm leading-relaxed text-slate-900 placeholder-slate-400 outline-none sm:text-[15px] dark:text-slate-100 dark:placeholder-slate-500"
              aria-label="Ask CampusMate AI"
            />
          </div>

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2.5 border-t border-slate-100 pt-3 dark:border-white/[0.06]">
            <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500 dark:text-slate-400">
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 font-medium text-slate-700 dark:border-white/[0.06] dark:bg-white/[0.03] dark:text-slate-300">
                <FileText className="h-3 w-3 text-indigo-600 dark:text-indigo-400" />
                MITS Circulars &amp; PDFs
              </span>
              <span className="hidden items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 font-medium text-slate-600 sm:inline-flex dark:border-white/[0.06] dark:bg-white/[0.03] dark:text-slate-300">
                <CalendarRange className="h-3 w-3 text-cyan-600 dark:text-cyan-400" />
                Last 10 Days Scope
              </span>
            </div>

            <div className="flex items-center gap-3">
              <span className="hidden text-[11px] text-slate-400 md:inline dark:text-slate-500">
                Press{" "}
                <kbd className="rounded border border-slate-200 bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  Enter
                </kbd>{" "}
                to send
              </span>

              <button
                type="submit"
                disabled={!value.trim() || isResponding}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-indigo-500/20 transition-all hover:brightness-110 active:scale-[0.98] disabled:cursor-not-allowed disabled:bg-none disabled:bg-slate-200 disabled:text-slate-400 disabled:shadow-none dark:disabled:bg-slate-800 dark:disabled:text-slate-500"
              >
                <span>{isResponding ? "Sending..." : "Ask AI"}</span>
                <ArrowUp className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      </form>

      {/* Prompt Suggestion Chips */}
      <div className="mt-3.5 flex flex-wrap items-center justify-center gap-2">
        <span className="text-[11px] font-medium text-slate-500">
          Try asking:
        </span>
        {PROMPT_SUGGESTIONS.map((suggestion) => (
          <button
            key={suggestion}
            type="button"
            onClick={() => onSubmit(suggestion)}
            className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-600 shadow-sm transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 dark:border-white/[0.08] dark:bg-slate-900/70 dark:text-slate-300 dark:shadow-none dark:hover:border-indigo-500/40 dark:hover:bg-indigo-500/10 dark:hover:text-white"
          >
            {suggestion}
          </button>
        ))}
      </div>
    </div>
  );
}
