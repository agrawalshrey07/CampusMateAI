import { Bell, Building2, Database, Settings, ShieldCheck } from "lucide-react";
import { INSTITUTION_INFO } from "../../data/mockData";

export function SettingsView({ settings, onUpdateSettings }) {
  const { branch, semester, examAlerts, deadlineAlerts } = settings;

  return (
    <div className="mx-auto w-full max-w-3xl space-y-6 px-4 py-7 sm:px-6 lg:px-8">
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-600 dark:border-indigo-500/30 dark:bg-indigo-500/15 dark:text-indigo-300">
          <Settings className="h-5 w-5" />
        </div>
        <div>
          <h1 className="font-display text-xl font-bold text-slate-900 dark:text-white">
            Settings
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Customize your MITS Gwalior student profile &amp; local UI preferences.
          </p>
        </div>
      </div>

      <div className="space-y-4 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50 dark:border-white/[0.07] dark:bg-[#0B1120]/80 dark:shadow-none">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
          <Building2 className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <span>Campus Profile (Local UI State)</span>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-slate-600 dark:text-slate-400">
              Institution
            </span>
            <input
              type="text"
              readOnly
              value={INSTITUTION_INFO.fullName}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700 outline-none dark:border-white/[0.08] dark:bg-slate-900/60 dark:text-slate-300"
            />
          </label>

          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-slate-600 dark:text-slate-400">
              Department / Branch
            </span>
            <select
              value={branch}
              onChange={(e) => onUpdateSettings("branch", e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-indigo-400 dark:border-white/[0.08] dark:bg-slate-900 dark:text-slate-100 dark:focus:border-indigo-500/50"
            >
              <option>Computer Science &amp; Engineering</option>
              <option>Information Technology</option>
              <option>Electronics &amp; Communication</option>
              <option>Mechanical Engineering</option>
              <option>Civil Engineering</option>
            </select>
          </label>

          <label className="block">
            <span className="mb-1.5 block text-xs font-medium text-slate-600 dark:text-slate-400">
              Current Semester
            </span>
            <select
              value={semester}
              onChange={(e) => onUpdateSettings("semester", e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-indigo-400 dark:border-white/[0.08] dark:bg-slate-900 dark:text-slate-100 dark:focus:border-indigo-500/50"
            >
              <option>1st Semester</option>
              <option>3rd Semester</option>
              <option>5th Semester</option>
              <option>7th Semester</option>
            </select>
          </label>
        </div>
      </div>

      <div className="space-y-4 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50 dark:border-white/[0.07] dark:bg-[#0B1120]/80 dark:shadow-none">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
          <Bell className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
          <span>Alert Preferences</span>
        </div>

        <label className="flex cursor-pointer items-center justify-between rounded-xl border border-slate-200/80 bg-slate-50/80 px-4 py-3 dark:border-white/[0.06] dark:bg-slate-900/50">
          <div>
            <p className="text-xs font-medium text-slate-800 dark:text-slate-200">
              Examination Circular Highlights
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Prioritize timetable and exam form notices in dashboard feed.
            </p>
          </div>
          <input
            type="checkbox"
            checked={examAlerts}
            onChange={(e) => onUpdateSettings("examAlerts", e.target.checked)}
            className="h-4 w-4 accent-indigo-600"
          />
        </label>

        <label className="flex cursor-pointer items-center justify-between rounded-xl border border-slate-200/80 bg-slate-50/80 px-4 py-3 dark:border-white/[0.06] dark:bg-slate-900/50">
          <div>
            <p className="text-xs font-medium text-slate-800 dark:text-slate-200">
              Upcoming Deadline Reminders
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Show urgent badge counts in the left navigation bar.
            </p>
          </div>
          <input
            type="checkbox"
            checked={deadlineAlerts}
            onChange={(e) =>
              onUpdateSettings("deadlineAlerts", e.target.checked)
            }
            className="h-4 w-4 accent-indigo-600"
          />
        </label>
      </div>

      <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50/70 p-4 dark:border-amber-500/25 dark:bg-amber-500/5">
        <Database className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
        <div className="text-xs leading-relaxed text-slate-700 dark:text-slate-300">
          <p className="font-semibold text-amber-800 dark:text-amber-200">
            API &amp; Backend Status: Not Connected
          </p>
          <p className="mt-1 text-slate-600 dark:text-slate-400">
            This frontend build is intentionally running in standalone UI mode
            with temporary placeholder data. Live MITS Gwalior scraping and
            Gemini AI endpoints will be integrated in the next phase.
          </p>
        </div>
        <ShieldCheck className="hidden h-4 w-4 shrink-0 text-slate-400 sm:block dark:text-slate-500" />
      </div>
    </div>
  );
}
