import { formatDate, formatDateTime } from "../utils/formatters";

const TRIGGER_LABELS = {
  BID_RECEIVED: "Any Bid Received",
  ANY_RANK_CHANGE: "Any Rank Change",
  L1_CHANGE: "L1 (Lowest Bidder) Change",
};

export default function AuctionConfigCard({ rfq, flashKey }) {
  const { config } = rfq;
  const wasExtended = rfq.bid_close_time !== rfq.original_close_time;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
        Auction Configuration & Schedule
      </h2>

      <dl className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div>
          <dt className="text-xs text-slate-500">Trigger Window (X)</dt>
          <dd className="mt-0.5 text-base font-semibold text-slate-900">
            {config.trigger_window_minutes} min
          </dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Extension Duration (Y)</dt>
          <dd className="mt-0.5 text-base font-semibold text-slate-900">
            {config.extension_minutes} min
          </dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Trigger Type</dt>
          <dd className="mt-0.5 text-sm font-semibold text-slate-900">
            {TRIGGER_LABELS[config.trigger_type] || config.trigger_type}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Pickup Date</dt>
          <dd className="mt-0.5 text-sm font-semibold text-slate-900">
            {formatDate(rfq.pickup_date)}
          </dd>
        </div>
      </dl>

      <div className="mt-4 grid grid-cols-1 gap-3 border-t border-slate-100 pt-4 text-xs sm:grid-cols-4">
        <div>
          <span className="text-slate-500">Start Time:</span>
          <div className="mt-0.5 font-medium text-slate-800">
            {formatDateTime(rfq.bid_start_time)}
          </div>
        </div>
        <div>
          <span className="text-slate-500">Original Close:</span>
          <div className="mt-0.5 font-medium text-slate-800">
            {formatDateTime(rfq.original_close_time)}
          </div>
        </div>
        <div
          key={`close-${flashKey}`}
          className={`rounded-md px-2 py-1 ${
            flashKey > 0 ? "animate-extend-flash" : ""
          }`}
        >
          <span className="text-slate-500">
            Current Close {wasExtended ? "(Extended)" : ""}:
          </span>
          <div
            className={`mt-0.5 font-semibold ${
              wasExtended ? "text-amber-700" : "text-slate-900"
            }`}
          >
            {formatDateTime(rfq.bid_close_time)}
          </div>
        </div>
        <div>
          <span className="text-slate-500">Forced Close Ceiling:</span>
          <div className="mt-0.5 font-medium text-rose-700">
            {formatDateTime(rfq.forced_close_time)}
          </div>
        </div>
      </div>
    </div>
  );
}
