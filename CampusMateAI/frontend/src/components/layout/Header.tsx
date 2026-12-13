import { GraduationCap, Menu, Sparkles } from "lucide-react";
import type { HealthStatus } from "../../types";

interface HeaderProps {
  health: HealthStatus | null;
  backendOnline: boolean;
  onToggleSidebar: () => void;
}

export function Header({ health, backendOnline, onToggleSidebar }: HeaderProps) {
  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-800/80 bg-slate-950/85 px-4 backdrop-blur-md sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onToggleSidebar}
          className="rounded-lg p-2 text-slate-400 transition hover:bg-slate-800 hover:text-slate-100 lg:hidden"
          aria-label="Toggle sidebar"
        >
          <Menu className="h-5 w-5" />
        </button>

        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500 shadow-lg shadow-indigo-500/20">
            <GraduationCap className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-semibold tracking-tight text-white">
                CampusMate AI
              </h1>
              <span className="rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-indigo-300">
                Scaffold
              </span>
            </div>
            <p className="hidden text-xs text-slate-400 sm:block">
              College Notice &amp; PDF Intelligence Assistant
            </p>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        <div
          className={`flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${
            backendOnline
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
              : "border-amber-500/30 bg-amber-500/10 text-amber-300"
          }`}
        >
          <span
            className={`h-2 w-2 rounded-full ${
              backendOnline ? "bg-emerald-400 animate-pulse" : "bg-amber-400"
            }`}
          />
          <span>{backendOnline ? "API Connected" : "API Offline"}</span>
        </div>

        <div
          className={`hidden items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium sm:flex ${
            health?.gemini_configured
              ? "border-cyan-500/30 bg-cyan-500/10 text-cyan-300"
              : "border-slate-700 bg-slate-900 text-slate-400"
          }`}
        >
          <Sparkles className="h-3.5 w-3.5" />
          <span>
            {health?.gemini_configured ? "Gemini Ready" : "Gemini Key Pending"}
          </span>
        </div>
      </div>
    </header>
  );
}
