const VARIANT_STYLES = {
  indigo:
    "border-indigo-200 bg-indigo-50 text-indigo-700 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-300",
  cyan:
    "border-cyan-200 bg-cyan-50 text-cyan-700 dark:border-cyan-500/30 dark:bg-cyan-500/10 dark:text-cyan-300",
  emerald:
    "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300",
  amber:
    "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-300",
  rose:
    "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300",
  slate:
    "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700/80 dark:bg-slate-800/70 dark:text-slate-300",
};

const CATEGORY_VARIANTS = {
  Examination: "indigo",
  Scholarship: "emerald",
  Academic: "cyan",
  Academics: "cyan",
  Events: "emerald",
  Fees: "amber",
  Registration: "indigo",
  Admission: "indigo",
  "Admission Notification": "indigo",
  Recruitment: "amber",
  Tenders: "slate",
  Notifications: "slate",
  "T&P Cell": "amber",
  General: "slate",
  Urgent: "rose",
  High: "amber",
  Normal: "cyan",
  "Due Soon": "rose",
  Upcoming: "cyan",
  Expired: "slate",
};

export function Badge({ children, variant, className = "" }) {
  const resolvedVariant =
    variant ?? CATEGORY_VARIANTS[children] ?? "slate";
  const styles = VARIANT_STYLES[resolvedVariant] ?? VARIANT_STYLES.slate;

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium tracking-wide ${styles} ${className}`}
    >
      {children}
    </span>
  );
}
