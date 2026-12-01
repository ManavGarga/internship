const STATUS_STYLES = {
  ACTIVE: {
    label: "Active",
    classes: "bg-emerald-100 text-emerald-800 border-emerald-200",
    dot: "bg-emerald-500",
  },
  CLOSED: {
    label: "Closed",
    classes: "bg-slate-100 text-slate-700 border-slate-300",
    dot: "bg-slate-500",
  },
  FORCE_CLOSED: {
    label: "Force Closed",
    classes: "bg-rose-100 text-rose-800 border-rose-200",
    dot: "bg-rose-600",
  },
  UPCOMING: {
    label: "Upcoming",
    classes: "bg-sky-100 text-sky-800 border-sky-200",
    dot: "bg-sky-500",
  },
};

export default function StatusBadge({ status }) {
  const style = STATUS_STYLES[status] || STATUS_STYLES.CLOSED;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style.classes}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
      {style.label}
    </span>
  );
}
