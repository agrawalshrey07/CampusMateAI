import { FileText, Globe, Sparkles, X } from "lucide-react";
import type { NoticeFilter } from "../../types";
import { NoticeFilterBar } from "../notices/NoticeFilterBar";

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
  filter: NoticeFilter;
  onFilterChange: (next: NoticeFilter) => void;
  onSelectPrompt: (prompt: string) => void;
}

const SAMPLE_PROMPTS = [
  "Summarize all examination notices from this week",
  "Are there any scholarship PDF deadlines this month?",
  "What changes were announced in the academic calendar?",
];

const PIPELINE_MODULES = [
  {
    icon: Globe,
    label: "Public Notice Fetcher",
    status: "Scaffold",
  },
  {
    icon: FileText,
    label: "PDF Content Reader",
    status: "Scaffold",
  },
  {
    icon: Sparkles,
    label: "Gemini Summarizer",
    status: "Scaffold",
  },
];

export function Sidebar({
  isOpen,
  onClose,
  filter,
  onFilterChange,
  onSelectPrompt,
}: SidebarProps) {
  return (
    <>
      {isOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/70 backdrop-blur-sm lg:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-slate-800/80 bg-slate-950 p-4 transition-transform duration-200 lg:static lg:translate-x-0 ${
          isOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="mb-4 flex items-center justify-between lg:hidden">
          <span className="text-sm font-semibold text-white">Workspace</span>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
            aria-label="Close sidebar"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto pr-1">
          <NoticeFilterBar filter={filter} onChange={onFilterChange} />

          <div>
            <h2 className="mb-2.5 px-1 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Pipeline Modules
            </h2>
            <div className="space-y-2">
              {PIPELINE_MODULES.map((item) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.label}
                    className="flex items-center justify-between rounded-xl border border-slate-800/80 bg-slate-900/40 px-3 py-2.5"
                  >
                    <div className="flex items-center gap-2.5">
                      <Icon className="h-4 w-4 text-indigo-400" />
                      <span className="text-xs font-medium text-slate-200">
                        {item.label}
                      </span>
                    </div>
                    <span className="rounded-md bg-slate-800 px-2 py-0.5 text-[10px] font-medium text-slate-400">
                      {item.status}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          <div>
            <h2 className="mb-2.5 px-1 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Quick Prompts
            </h2>
            <div className="space-y-2">
              {SAMPLE_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => {
                    onSelectPrompt(prompt);
                    onClose();
                  }}
                  className="w-full rounded-xl border border-slate-800/80 bg-slate-900/40 p-2.5 text-left text-xs leading-relaxed text-slate-300 transition hover:border-indigo-500/40 hover:bg-slate-900 hover:text-white"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="mt-4 rounded-xl border border-slate-800/80 bg-slate-900/50 p-3 text-[11px] leading-relaxed text-slate-400">
          Configure your Gemini API key and college portal URL in{" "}
          <code className="rounded bg-slate-800 px-1 py-0.5 text-slate-200">
            .env
          </code>{" "}
          before enabling live scraping &amp; AI summaries.
        </div>
      </aside>
    </>
  );
}
