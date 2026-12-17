import { ArrowUp, Loader2, Sparkles } from "lucide-react";
import { useEffect, useRef } from "react";

export function ChatComposer({ value, onChange, onSubmit, isResponding }) {
  const textareaRef = useRef(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 136)}px`;
  }, [value]);

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!value.trim() || isResponding) return;
    onSubmit(value.trim());
  };

  return (
    <form onSubmit={handleSubmit} className="pt-3">
      <div className="group relative rounded-2xl border border-slate-200/90 bg-white p-2.5 shadow-lg shadow-slate-200/50 transition-colors focus-within:border-indigo-400 dark:border-white/[0.1] dark:bg-[#0D1322] dark:shadow-xl dark:shadow-black/30 dark:focus-within:border-indigo-500/50">
        <div className="flex items-end gap-2">
          <textarea
            ref={textareaRef}
            rows={1}
            value={value}
            disabled={isResponding}
            onChange={(e) => onChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                if (value.trim() && !isResponding) {
                  onSubmit(value.trim());
                }
              }
            }}
            placeholder={
              isResponding
                ? "Waiting for CampusMate AI response..."
                : "Ask about MITS Gwalior notices, exams, scholarships, or deadlines..."
            }
            className="max-h-36 min-h-[40px] flex-1 resize-none bg-transparent px-3 py-2 text-sm leading-relaxed text-slate-900 placeholder-slate-400 outline-none disabled:opacity-60 dark:text-slate-100 dark:placeholder-slate-500"
            aria-label="Message input"
          />

          <button
            type="submit"
            disabled={!value.trim() || isResponding}
            className="inline-flex h-10 shrink-0 items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 px-3.5 text-xs font-semibold text-white shadow-md shadow-indigo-500/20 transition-all hover:brightness-110 active:scale-[0.98] disabled:cursor-not-allowed disabled:bg-none disabled:bg-slate-200 disabled:text-slate-400 disabled:shadow-none dark:disabled:bg-slate-800 dark:disabled:text-slate-500"
            aria-label="Send message"
          >
            {isResponding ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <>
                <span className="hidden sm:inline">Send</span>
                <ArrowUp className="h-4 w-4" />
              </>
            )}
          </button>
        </div>

        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 px-2 pt-2 text-[11px] text-slate-400 dark:border-white/[0.06] dark:text-slate-500">
          <span className="inline-flex items-center gap-1.5">
            <Sparkles className="h-3 w-3 text-indigo-500 dark:text-indigo-400" />
            <span>MITS Gwalior Notice Assistant • Grounded AI</span>
          </span>
          <span className="hidden sm:inline">
            <kbd className="rounded border border-slate-200 bg-slate-100 px-1 py-0.5 text-[10px] text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
              Enter
            </kbd>{" "}
            to send •{" "}
            <kbd className="rounded border border-slate-200 bg-slate-100 px-1 py-0.5 text-[10px] text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
              Shift + Enter
            </kbd>{" "}
            new line
          </span>
        </div>
      </div>
    </form>
  );
}
