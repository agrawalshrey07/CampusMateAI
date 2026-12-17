import { Bot } from "lucide-react";

export function TypingIndicator() {
  return (
    <div
      className="flex items-start gap-3 animate-fade-up"
      role="status"
      aria-live="polite"
      aria-label="CampusMate AI is typing"
    >
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-cyan-200 bg-cyan-50 text-cyan-700 shadow-sm dark:border-cyan-500/30 dark:bg-cyan-500/15 dark:text-cyan-300 dark:shadow-none">
        <Bot className="h-4 w-4" />
      </div>

      <div className="max-w-[85%] rounded-2xl rounded-tl-md border border-slate-200/90 bg-white px-4 py-3 shadow-sm shadow-slate-200/50 sm:max-w-[75%] dark:border-white/[0.08] dark:bg-slate-900/90 dark:shadow-none">
        <div className="flex items-center gap-2.5">
          <div className="flex items-center gap-1">
            <span className="h-2 w-2 animate-bounce rounded-full bg-indigo-500 [animation-delay:-0.3s] dark:bg-indigo-400" />
            <span className="h-2 w-2 animate-bounce rounded-full bg-cyan-500 [animation-delay:-0.15s] dark:bg-cyan-400" />
            <span className="h-2 w-2 animate-bounce rounded-full bg-indigo-500 dark:bg-indigo-400" />
          </div>
          <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
            CampusMate AI is reviewing MITS notices...
          </span>
        </div>
      </div>
    </div>
  );
}
