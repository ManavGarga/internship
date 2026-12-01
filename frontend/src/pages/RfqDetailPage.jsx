import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { extractApiError, rfqApi } from "../api/api";
import ActivityTimeline from "../components/ActivityTimeline";
import AuctionConfigCard from "../components/AuctionConfigCard";
import BidsTable from "../components/BidsTable";
import CountdownTimer from "../components/CountdownTimer";
import StatusBadge from "../components/StatusBadge";
import SubmitQuoteForm from "../components/SubmitQuoteForm";
import { formatDateTime } from "../utils/formatters";

export default function RfqDetailPage() {
  const { id } = useParams();
  const [rfq, setRfq] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [flashKey, setFlashKey] = useState(0);
  const [extensionBanner, setExtensionBanner] = useState("");

  const previousCloseRef = useRef(null);

  const fetchDetail = useCallback(async () => {
    try {
      const data = await rfqApi.getRfqDetail(id);
      if (
        previousCloseRef.current &&
        data.bid_close_time !== previousCloseRef.current
      ) {
        setFlashKey((k) => k + 1);
        setExtensionBanner(
          `Auction close time extended to ${formatDateTime(data.bid_close_time)}`
        );
      }
      previousCloseRef.current = data.bid_close_time;
      setRfq(data);
      setError(null);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    previousCloseRef.current = null;
    setLoading(true);
    fetchDetail();
    const interval = setInterval(fetchDetail, 5000);
    return () => clearInterval(interval);
  }, [fetchDetail]);

  const handleBidSubmitted = (submitResult) => {
    if (submitResult?.extended) {
      setFlashKey((k) => k + 1);
      setExtensionBanner(
        `Auction close time extended to ${formatDateTime(
          submitResult.updated_close_time
        )}`
      );
    }
    fetchDetail();
  };

  if (loading && !rfq) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white px-6 py-16 text-center text-sm text-slate-500">
        Loading auction details...
      </div>
    );
  }

  if (error && !rfq) {
    return (
      <div className="space-y-4">
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-800">
          {error.message}
        </div>
        <Link
          to="/"
          className="inline-block rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          Back to Auctions
        </Link>
      </div>
    );
  }

  if (!rfq) return null;

  return (
    <div className="space-y-6">
      {extensionBanner && (
        <div className="flex items-center justify-between rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm font-medium text-amber-900 shadow-sm">
          <span>{extensionBanner}</span>
          <button
            type="button"
            onClick={() => setExtensionBanner("")}
            className="text-xs font-semibold text-amber-800 underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link
            to="/"
            className="text-xs font-medium text-slate-500 hover:text-slate-800"
          >
            ← All RFQ Auctions
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900">{rfq.name}</h1>
            <StatusBadge status={rfq.status} />
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-500">
            <span className="font-mono">{rfq.reference_id}</span>
            <span>·</span>
            <span>Auto-polling every 5s</span>
          </div>
        </div>

        <CountdownTimer
          status={rfq.status}
          secondsRemaining={rfq.seconds_remaining}
          secondsUntilStart={rfq.seconds_until_start}
          closeTime={rfq.bid_close_time}
          flashKey={flashKey}
        />
      </div>

      {/* Config Card */}
      <AuctionConfigCard rfq={rfq} flashKey={flashKey} />

      {/* Bids Leaderboard + Submit Quote Form */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <BidsTable bids={rfq.bids} />
        </div>
        <div>
          <SubmitQuoteForm
            rfqId={rfq.id}
            status={rfq.status}
            defaultValidityDate={rfq.pickup_date}
            onBidSubmitted={handleBidSubmitted}
          />
        </div>
      </div>

      {/* Activity Timeline */}
      <ActivityTimeline logs={rfq.activity_logs} />
    </div>
  );
}
