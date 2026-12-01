import { Link, useLocation } from "react-router-dom";

export default function Navbar() {
  const { pathname } = useLocation();

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6">
        <Link to="/" className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-sm font-bold text-white">
            BA
          </span>
          <div>
            <div className="text-sm font-semibold text-slate-900">
              British Auction RFQ
            </div>
            <div className="text-xs text-slate-500">
              Reverse Freight Bidding Platform
            </div>
          </div>
        </Link>

        <nav className="flex items-center gap-3">
          <Link
            to="/"
            className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
              pathname === "/"
                ? "bg-slate-100 text-slate-900"
                : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
            }`}
          >
            Auctions
          </Link>
          <Link
            to="/create"
            className="rounded-lg bg-slate-900 px-3.5 py-1.5 text-sm font-medium text-white shadow-sm transition hover:bg-slate-800"
          >
            + Create RFQ
          </Link>
        </nav>
      </div>
    </header>
  );
}
