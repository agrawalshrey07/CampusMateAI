import { ArrowUp, CalendarRange } from "lucide-react";
import type { FormEvent } from "react";
import type { NoticeFilter } from "../../types";

interface ChatInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  isLoading: boolean;
  filter: NoticeFilter;
}

export function ChatInput({
  value,
  onChange,
  onSubmit,
  isLoading,
  filter,
}: ChatInputProps) {
  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (!value.trim() || isLoading) return;
    onSubmit();
  };

  const hasDateFilter = Boolean(filter.startDate || filter.endDate);

  return (
    <form onSubmit={handleSubmit} className="mx-auto w-full max-w-3xl">
      {hasDateFilter && (
        <div className="mb-2 inline-flex items-center gap-1.5 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3 py-1 text-xs text-indigo-300">
          <CalendarRange className="h-3.5 w-3.5" />
          <span>
            Filter: {filter.startDate || "Any"} → {filter.endDate || "Today"}
          </span>
        </div>
      )}

      <div className="flex items-end gap-2 rounded-2xl border border-slate-800 bg-slate-900/90 p-2 shadow-xl shadow-black/20 transition focus-within:border-indigo-500/60">
        <textarea
          rows={1}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              if (value.trim() && !isLoading) {
                onSubmit();
              }
            }
          }}
          placeholder="Ask about college notices, exam schedules, or PDF announcements..."
          className="max-h-36 flex-1 resize-none bg-transparent px-3 py-2 text-sm text-slate-100 placeholder-slate-500 outline-none"
        />

        <button
          type="submit"
          disabled={!value.trim() || isLoading}
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:text-slate-500"
          aria-label="Send message"
        >
          <ArrowUp className="h-4 w-4" />
        </button>
      </div>

      <p className="mt-2 text-center text-[11px] text-slate-500">
        Initial scaffold mode — responses come from FastAPI stub endpoints until
        Gemini &amp; PDF pipelines are connected.
      </p>
    </form>
  );
}
