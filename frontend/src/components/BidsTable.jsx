import RankBadge from "./RankBadge";
import { formatCurrency, formatDate, formatDateTime } from "../utils/formatters";

export default function BidsTable({ bids }) {
  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
        <h2 className="text-base font-semibold text-slate-900">
          Bids Leaderboard
        </h2>
        <span className="text-xs font-medium text-slate-500">
          {bids.length} {bids.length === 1 ? "quote" : "quotes"} submitted
        </span>
      </div>

      {bids.length === 0 ? (
        <div className="px-5 py-10 text-center text-sm text-slate-500">
          No quotes submitted yet.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Rank</th>
                <th className="px-4 py-3">Supplier</th>
                <th className="px-4 py-3 text-right">Freight</th>
                <th className="px-4 py-3 text-right">Origin</th>
                <th className="px-4 py-3 text-right">Destination</th>
                <th className="px-4 py-3 text-right">Total Price</th>
                <th className="px-4 py-3 text-right">Transit</th>
                <th className="px-4 py-3">Valid Until</th>
                <th className="px-4 py-3">Submitted At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {bids.map((bid) => (
                <tr
                  key={bid.id}
                  className={
                    bid.rank === "L1"
                      ? "bg-emerald-50/50"
                      : !bid.is_latest
                      ? "bg-slate-50/60 text-slate-400"
                      : "hover:bg-slate-50"
                  }
                >
                  <td className="whitespace-nowrap px-4 py-3">
                    <RankBadge rank={bid.rank} isLatest={bid.is_latest} />
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-900">
                    {bid.supplier_name}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">
                    {formatCurrency(bid.freight)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">
                    {formatCurrency(bid.origin_charges)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">
                    {formatCurrency(bid.destination_charges)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right font-semibold tabular-nums text-slate-900">
                    {formatCurrency(bid.total_price)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right">
                    {bid.transit_time_days}d
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    {formatDate(bid.quote_validity_date)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                    {formatDateTime(bid.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
