import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { extractApiError, rfqApi } from "../api/api";
import { toLocalDateTimeInputValue } from "../utils/formatters";

const TRIGGER_OPTIONS = [
  { value: "BID_RECEIVED", label: "BID_RECEIVED (any accepted bid in window)" },
  { value: "ANY_RANK_CHANGE", label: "ANY_RANK_CHANGE (leaderboard order changes)" },
  { value: "L1_CHANGE", label: "L1_CHANGE (lowest bidder changes)" },
];

export default function CreateRfqPage() {
  const navigate = useNavigate();

  const now = new Date();
  const defaultStart = new Date(now.getTime() + 1 * 60 * 1000);
  const defaultClose = new Date(now.getTime() + 30 * 60 * 1000);
  const defaultForced = new Date(now.getTime() + 60 * 60 * 1000);
  const defaultPickup = new Date(now.getTime() + 3 * 24 * 60 * 60 * 1000)
    .toISOString()
    .slice(0, 10);

  const [form, setForm] = useState({
    reference_id: "",
    name: "",
    bid_start_time: toLocalDateTimeInputValue(defaultStart),
    bid_close_time: toLocalDateTimeInputValue(defaultClose),
    forced_close_time: toLocalDateTimeInputValue(defaultForced),
    pickup_date: defaultPickup,
    trigger_window_minutes: "5",
    extension_minutes: "5",
    trigger_type: "L1_CHANGE",
  });

  const [clientError, setClientError] = useState("");
  const [serverError, setServerError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const validateClient = () => {
    if (!form.reference_id.trim()) return "Reference ID is required.";
    if (!form.name.trim()) return "RFQ Name is required.";

    const start = new Date(form.bid_start_time);
    const close = new Date(form.bid_close_time);
    const forced = new Date(form.forced_close_time);

    if (Number.isNaN(start.getTime())) return "Invalid bid start time.";
    if (Number.isNaN(close.getTime())) return "Invalid bid close time.";
    if (Number.isNaN(forced.getTime())) return "Invalid forced close time.";

    if (close <= start) {
      return "Close time must be strictly after start time.";
    }
    if (forced <= close) {
      return "Forced close time must be strictly after close time.";
    }

    const x = Number(form.trigger_window_minutes);
    const y = Number(form.extension_minutes);
    if (!Number.isInteger(x) || x <= 0 || x > 1440) {
      return "Trigger window X must be an integer between 1 and 1440 minutes.";
    }
    if (!Number.isInteger(y) || y <= 0 || y > 240) {
      return "Extension duration Y must be an integer between 1 and 240 minutes.";
    }

    if (!form.pickup_date) return "Pickup date is required.";
    const todayUtc = new Date().toISOString().slice(0, 10);
    const startDateUtc = start.toISOString().slice(0, 10);
    if (form.pickup_date < todayUtc) {
      return "Pickup date cannot be in the past (UTC).";
    }
    if (form.pickup_date < startDateUtc) {
      return "Pickup date must be on or after the bid start UTC date.";
    }

    return "";
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setClientError("");
    setServerError(null);

    const validationMsg = validateClient();
    if (validationMsg) {
      setClientError(validationMsg);
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        reference_id: form.reference_id.trim(),
        name: form.name.trim(),
        bid_start_time: new Date(form.bid_start_time).toISOString(),
        bid_close_time: new Date(form.bid_close_time).toISOString(),
        forced_close_time: new Date(form.forced_close_time).toISOString(),
        pickup_date: form.pickup_date,
        config: {
          trigger_window_minutes: Number(form.trigger_window_minutes),
          extension_minutes: Number(form.extension_minutes),
          trigger_type: form.trigger_type,
        },
      };

      const created = await rfqApi.createRfq(payload);
      navigate(`/rfq/${created.id}`);
    } catch (err) {
      setServerError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Create RFQ</h1>
          <p className="mt-0.5 text-sm text-slate-500">
            Configure auction window, forced close ceiling, and auto-extension rules.
          </p>
        </div>
        <Link
          to="/"
          className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          Back to List
        </Link>
      </div>

      <form
        onSubmit={handleSubmit}
        className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        {(clientError || serverError) && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            <div className="font-semibold">
              {clientError || serverError?.message}
            </div>
            {serverError?.details?.length > 0 && (
              <ul className="mt-1 list-disc pl-5 text-xs">
                {serverError.details.map((d, idx) => (
                  <li key={idx}>{d}</li>
                ))}
              </ul>
            )}
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-slate-700">
              RFQ Name
            </label>
            <input
              type="text"
              name="name"
              value={form.name}
              onChange={handleChange}
              required
              placeholder="e.g. Mumbai to Rotterdam 40ft FCL"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Reference ID
            </label>
            <input
              type="text"
              name="reference_id"
              value={form.reference_id}
              onChange={handleChange}
              required
              placeholder="e.g. RFQ-2026-001"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono focus:border-slate-900 focus:outline-none"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Bid Start Time (Local → UTC)
            </label>
            <input
              type="datetime-local"
              name="bid_start_time"
              value={form.bid_start_time}
              onChange={handleChange}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Bid Close Time (Local → UTC)
            </label>
            <input
              type="datetime-local"
              name="bid_close_time"
              value={form.bid_close_time}
              onChange={handleChange}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Forced Close Time (Ceiling)
            </label>
            <input
              type="datetime-local"
              name="forced_close_time"
              value={form.forced_close_time}
              onChange={handleChange}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Pickup Date
            </label>
            <input
              type="date"
              name="pickup_date"
              value={form.pickup_date}
              onChange={handleChange}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>
        </div>

        <div className="border-t border-slate-100 pt-4">
          <h2 className="text-sm font-semibold text-slate-800">
            Auto-Extension Config
          </h2>
          <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Trigger Window X (min)
              </label>
              <input
                type="number"
                min="1"
                max="1440"
                name="trigger_window_minutes"
                value={form.trigger_window_minutes}
                onChange={handleChange}
                required
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Extension Duration Y (min)
              </label>
              <input
                type="number"
                min="1"
                max="240"
                name="extension_minutes"
                value={form.extension_minutes}
                onChange={handleChange}
                required
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Trigger Type
              </label>
              <select
                name="trigger_type"
                value={form.trigger_type}
                onChange={handleChange}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
              >
                {TRIGGER_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <div className="flex justify-end gap-3 border-t border-slate-100 pt-4">
          <Link
            to="/"
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </Link>
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-slate-900 px-5 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800 disabled:bg-slate-400"
          >
            {submitting ? "Creating..." : "Create RFQ"}
          </button>
        </div>
      </form>
    </div>
  );
}
