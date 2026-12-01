import { formatDateTime } from "../utils/formatters";

const EVENT_BADGES = {
  BID_PLACED: "bg-slate-100 text-slate-700",
  RANK_CHANGED: "bg-sky-100 text-sky-800",
  TIME_EXTENDED: "bg-amber-200 text-amber-900 font-semibold",
  AUCTION_CLOSED: "bg-slate-200 text-slate-800",
  FORCE_CLOSED: "bg-rose-100 text-rose-800",
};

export default function ActivityTimeline({ logs }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <h2 className="text-base font-semibold text-slate-900">
          Activity Timeline
        </h2>
        <span className="text-xs text-slate-500">Newest first</span>
      </div>

      {logs.length === 0 ? (
        <div className="py-8 text-center text-sm text-slate-500">
          No auction activity recorded yet.
        </div>
      ) : (
        <ul className="mt-4 space-y-3">
          {logs.map((log) => {
            const isExtended = log.event_type === "TIME_EXTENDED";
            return (
              <li
                key={log.id}
                className={`rounded-lg border p-3 text-sm ${
                  isExtended
                    ? "border-amber-300 bg-amber-50/90"
                    : "border-slate-200 bg-white"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span
                    className={`rounded px-2 py-0.5 text-xs font-medium ${
                      EVENT_BADGES[log.event_type] ||
                      "bg-slate-100 text-slate-700"
                    }`}
                  >
                    {log.event_type}
                  </span>
                  <span className="text-xs text-slate-500">
                    {formatDateTime(log.created_at)}
                  </span>
                </div>
                <p
                  className={`mt-1.5 ${
                    isExtended
                      ? "font-medium text-amber-950"
                      : "text-slate-700"
                  }`}
                >
                  {log.message}
                </p>
                {isExtended && log.old_close_time && log.new_close_time && (
                  <div className="mt-1.5 text-xs text-amber-800">
                    Close time: {formatDateTime(log.old_close_time)} →{" "}
                    <span className="font-semibold">
                      {formatDateTime(log.new_close_time)}
                    </span>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
