import { useState } from "react";
import { extractApiError, rfqApi } from "../api/api";
import { formatCurrency } from "../utils/formatters";

export default function SubmitQuoteForm({
  rfqId,
  status,
  defaultValidityDate,
  onBidSubmitted,
}) {
  const isActive = status === "ACTIVE";

  const [form, setForm] = useState({
    supplier_name: "",
    freight_charges: "",
    origin_charges: "0",
    destination_charges: "0",
    transit_time_days: "",
    quote_validity_date: defaultValidityDate || "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState("");

  const totalPreview =
    (Number(form.freight_charges) || 0) +
    (Number(form.origin_charges) || 0) +
    (Number(form.destination_charges) || 0);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!isActive) return;

    setError(null);
    setSuccessMsg("");

    if (!form.supplier_name.trim()) {
      setError({ message: "Supplier name is required.", details: [] });
      return;
    }
    if (totalPreview <= 0) {
      setError({
        message: "Total quote price must be greater than 0.",
        details: [],
      });
      return;
    }
    if (Number(form.transit_time_days) <= 0) {
      setError({
        message: "Transit time must be at least 1 day.",
        details: [],
      });
      return;
    }

    setSubmitting(true);
    try {
      const result = await rfqApi.submitBid(rfqId, {
        supplier_name: form.supplier_name.trim(),
        freight_charges: Number(form.freight_charges || 0).toFixed(2),
        origin_charges: Number(form.origin_charges || 0).toFixed(2),
        destination_charges: Number(form.destination_charges || 0).toFixed(2),
        transit_time_days: Number(form.transit_time_days),
        quote_validity_date: form.quote_validity_date,
      });

      setSuccessMsg(
        `Quote accepted at Rank L${result.rank} (${formatCurrency(
          result.bid.total_price
        )}).`
      );
      setForm((prev) => ({
        ...prev,
        freight_charges: "",
        origin_charges: "0",
        destination_charges: "0",
      }));
      onBidSubmitted?.(result);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold text-slate-900">Submit Quote</h2>
        {!isActive && (
          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
            Bidding Disabled ({status.replace("_", " ")})
          </span>
        )}
      </div>

      {!isActive && (
        <p className="mt-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
          Quotes can only be submitted while the auction status is Active.
        </p>
      )}

      {error && (
        <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800">
          <div className="font-semibold">{error.message}</div>
          {error.details.length > 0 && (
            <ul className="mt-1 list-disc pl-4">
              {error.details.map((d, idx) => (
                <li key={idx}>{d}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {successMsg && (
        <div className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800">
          {successMsg}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-4 space-y-3">
        <div>
          <label className="block text-xs font-medium text-slate-700">
            Supplier Name
          </label>
          <input
            type="text"
            name="supplier_name"
            value={form.supplier_name}
            onChange={handleChange}
            disabled={!isActive || submitting}
            required
            placeholder="e.g. Maersk Line"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none disabled:bg-slate-100 disabled:text-slate-400"
          />
        </div>

        <div className="grid grid-cols-3 gap-2.5">
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Freight ($)
            </label>
            <input
              type="number"
              step="0.01"
              min="0"
              name="freight_charges"
              value={form.freight_charges}
              onChange={handleChange}
              disabled={!isActive || submitting}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm focus:border-slate-900 focus:outline-none disabled:bg-slate-100"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Origin ($)
            </label>
            <input
              type="number"
              step="0.01"
              min="0"
              name="origin_charges"
              value={form.origin_charges}
              onChange={handleChange}
              disabled={!isActive || submitting}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm focus:border-slate-900 focus:outline-none disabled:bg-slate-100"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Destination ($)
            </label>
            <input
              type="number"
              step="0.01"
              min="0"
              name="destination_charges"
              value={form.destination_charges}
              onChange={handleChange}
              disabled={!isActive || submitting}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm focus:border-slate-900 focus:outline-none disabled:bg-slate-100"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2.5">
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Transit Time (days)
            </label>
            <input
              type="number"
              min="1"
              name="transit_time_days"
              value={form.transit_time_days}
              onChange={handleChange}
              disabled={!isActive || submitting}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm focus:border-slate-900 focus:outline-none disabled:bg-slate-100"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Quote Validity
            </label>
            <input
              type="date"
              name="quote_validity_date"
              value={form.quote_validity_date}
              onChange={handleChange}
              disabled={!isActive || submitting}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm focus:border-slate-900 focus:outline-none disabled:bg-slate-100"
            />
          </div>
        </div>

        <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-sm">
          <span className="text-slate-600">Total Quote</span>
          <span className="font-bold tabular-nums text-slate-900">
            {formatCurrency(totalPreview)}
          </span>
        </div>

        <button
          type="submit"
          disabled={!isActive || submitting}
          className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {submitting ? "Submitting Quote..." : "Submit Quote"}
        </button>
      </form>
    </div>
  );
}
