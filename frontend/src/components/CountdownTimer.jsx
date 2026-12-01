import { useEffect, useState } from "react";
import { formatDateTime, formatDurationSeconds } from "../utils/formatters";

export default function CountdownTimer({
  status,
  secondsRemaining,
  secondsUntilStart,
  closeTime,
  flashKey,
}) {
  const [remaining, setRemaining] = useState(
    status === "UPCOMING" ? secondsUntilStart : secondsRemaining
  );

  useEffect(() => {
    setRemaining(status === "UPCOMING" ? secondsUntilStart : secondsRemaining);
  }, [status, secondsRemaining, secondsUntilStart, closeTime]);

  useEffect(() => {
    if (status !== "ACTIVE" && status !== "UPCOMING") {
      return undefined;
    }
    const timer = setInterval(() => {
      setRemaining((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [status]);

  const label =
    status === "ACTIVE"
      ? "Time Remaining"
      : status === "UPCOMING"
      ? "Starts In"
      : status === "FORCE_CLOSED"
      ? "Force Closed At"
      : "Closed At";

  return (
    <div
      key={flashKey}
      className={`rounded-xl border border-slate-200 bg-white px-4 py-3 text-right shadow-sm ${
        flashKey > 0 ? "animate-extend-flash border-amber-400" : ""
      }`}
    >
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">
        {label}
      </div>
      {status === "ACTIVE" || status === "UPCOMING" ? (
        <div
          className={`mt-0.5 font-mono text-2xl font-bold ${
            status === "ACTIVE" && remaining <= 300
              ? "text-amber-600"
              : "text-slate-900"
          }`}
        >
          {formatDurationSeconds(remaining)}
        </div>
      ) : (
        <div className="mt-0.5 text-sm font-semibold text-slate-700">
          {formatDateTime(closeTime)}
        </div>
      )}
      <div className="mt-0.5 text-xs text-slate-500">
        Close: {formatDateTime(closeTime)}
      </div>
    </div>
  );
}
