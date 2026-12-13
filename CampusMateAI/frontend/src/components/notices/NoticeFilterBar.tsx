import { Calendar, RotateCcw } from "lucide-react";
import type { NoticeFilter } from "../../types";

interface NoticeFilterBarProps {
  filter: NoticeFilter;
  onChange: (next: NoticeFilter) => void;
}

export function NoticeFilterBar({ filter, onChange }: NoticeFilterBarProps) {
  const hasFilter = Boolean(filter.startDate || filter.endDate);

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
          <Calendar className="h-3.5 w-3.5 text-indigo-400" />
          <span>Notice Date Filter</span>
        </div>
        {hasFilter && (
          <button
            type="button"
            onClick={() => onChange({ startDate: "", endDate: "" })}
            className="flex items-center gap-1 text-xs text-slate-400 transition hover:text-indigo-300"
          >
            <RotateCcw className="h-3 w-3" />
            <span>Reset</span>
          </button>
        )}
      </div>

      <div className="space-y-2.5">
        <label className="block">
          <span className="mb-1 block text-xs text-slate-400">From</span>
          <input
            type="date"
            value={filter.startDate}
            onChange={(e) => onChange({ ...filter, startDate: e.target.value })}
            className="w-full rounded-lg border border-slate-700/80 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200 outline-none transition focus:border-indigo-500"
          />
        </label>

        <label className="block">
          <span className="mb-1 block text-xs text-slate-400">To</span>
          <input
            type="date"
            value={filter.endDate}
            onChange={(e) => onChange({ ...filter, endDate: e.target.value })}
            className="w-full rounded-lg border border-slate-700/80 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200 outline-none transition focus:border-indigo-500"
          />
        </label>
      </div>
    </div>
  );
}
