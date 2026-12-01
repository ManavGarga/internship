export default function RankBadge({ rank, isLatest }) {
  if (!isLatest || !rank) {
    return (
      <span className="inline-flex items-center rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs font-medium text-slate-400">
        Superseded
      </span>
    );
  }

  let classes = "border-slate-200 bg-slate-100 text-slate-700";
  if (rank === "L1") {
    classes = "border-emerald-300 bg-emerald-100 text-emerald-900 font-bold";
  } else if (rank === "L2") {
    classes = "border-sky-200 bg-sky-100 text-sky-900 font-semibold";
  } else if (rank === "L3") {
    classes = "border-indigo-200 bg-indigo-100 text-indigo-900 font-semibold";
  }

  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs ${classes}`}
    >
      {rank}
    </span>
  );
}
