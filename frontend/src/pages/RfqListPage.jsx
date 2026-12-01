import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { extractApiError, rfqApi } from "../api/api";
import StatusBadge from "../components/StatusBadge";
import { formatCurrency, formatDateTime } from "../utils/formatters";

const STATUS_FILTERS = [
  { value: "", label: "All Statuses" },
  { value: "ACTIVE", label: "Active" },
  { value: "UPCOMING", label: "Upcoming" },
  { value: "CLOSED", label: "Closed" },
  { value: "FORCE_CLOSED", label: "Force Closed" },
];

export default function RfqListPage() {
  const navigate = useNavigate();
  const [rfqs, setRfqs] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  const fetchRfqs = useCallback(async () => {
    try {
      const data = await rfqApi.listRfqs(statusFilter);
      setRfqs(data);
      setError(null);
      setLastUpdated(new Date());
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    setLoading(true);
    fetchRfqs();
    const interval = setInterval(fetchRfqs, 10000);
    return () => clearInterval(interval);
  }, [fetchRfqs]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">RFQ Auctions</h1>
          <p className="mt-0.5 text-sm text-slate-500">
            Live reverse auctions (auto-refreshes every 10s
            {lastUpdated
              ? ` · updated ${lastUpdated.toLocaleTimeString()}`
              : ""}
            )
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by status"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 focus:border-slate-900 focus:outline-none"
          >
            {STATUS_FILTERS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <Link
            to="/create"
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800"
          >
            Create RFQ
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error.message}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        {loading && rfqs.length === 0 ? (
          <div className="px-6 py-14 text-center text-sm text-slate-500">
            Loading auctions...
          </div>
        ) : rfqs.length === 0 ? (
          <div className="px-6 py-14 text-center">
            <p className="text-sm text-slate-500">
              No RFQs found{statusFilter ? ` with status ${statusFilter}` : ""}.
            </p>
            <Link
              to="/create"
              className="mt-3 inline-block rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              Create your first RFQ
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">RFQ Name / Reference ID</th>
                  <th className="px-5 py-3.5 text-right">Current Lowest Bid</th>
                  <th className="px-5 py-3.5">Current Close Time</th>
                  <th className="px-5 py-3.5">Forced Close Time</th>
                  <th className="px-5 py-3.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rfqs.map((rfq) => (
                  <tr
                    key={rfq.id}
                    onClick={() => navigate(`/rfq/${rfq.id}`)}
                    className="cursor-pointer transition hover:bg-slate-50"
                  >
                    <td className="px-5 py-3.5">
                      <div className="font-semibold text-slate-900">
                        {rfq.name}
                      </div>
                      <div className="font-mono text-xs text-slate-500">
                        {rfq.reference_id}
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-5 py-3.5 text-right font-semibold tabular-nums text-slate-900">
                      {formatCurrency(rfq.current_lowest_bid)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-3.5 text-slate-700">
                      {formatDateTime(rfq.bid_close_time)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-3.5 text-slate-700">
                      {formatDateTime(rfq.forced_close_time)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-3.5">
                      <StatusBadge status={rfq.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
