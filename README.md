# British (Reverse) Auction RFQ System

A full-stack reverse-auction freight RFQ system built with **FastAPI**, **SQLAlchemy 2.0**, **Alembic**, **PostgreSQL**, and **React (Vite + Tailwind CSS)**. Suppliers compete by submitting progressively lower quotes, with configurable anti-sniping auto-extensions bounded by a hard forced-close ceiling.

---

## Deliverables
- **High-Level Design & Architecture Diagram:** [docs/HLD.md](docs/HLD.md) and [Architecture Diagram](<docs/British Auction RFQ Architecture Diagram.png>)
- **Database Schema & ER Diagram:** [docs/SCHEMA.md](docs/SCHEMA.md)
- **Backend Code:** `app/`, `alembic/`, `scripts/`, `tests/`
- **Frontend Code:** `frontend/`

---

## Technologies Used
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, Uvicorn, Psycopg 3
- **Database:** PostgreSQL 14+
- **Frontend:** React 18, Vite, Tailwind CSS, React Router, Axios
- **Testing:** Pytest, FastAPI `TestClient`

---

## Project Structure

```text
.
├── docs/
│   ├── British Auction RFQ Architecture Diagram.png
│   ├── HLD.md               # High-level architecture & concurrency flow (Mermaid)
│   └── SCHEMA.md            # ER diagram, PostgreSQL DDL, constraints & indexes
├── app/
│   ├── main.py              # FastAPI app, CORS, error handlers
│   ├── config.py            # Environment settings (Pydantic Settings)
│   ├── database.py          # SQLAlchemy engine, SessionLocal, Base
│   ├── models/              # ORM models (RFQ, AuctionConfig, Supplier, Bid, ActivityLog)
│   ├── schemas/             # Pydantic request/response schemas
│   ├── routers/             # REST endpoints (/rfqs)
│   ├── services/            # Auction engine (FOR UPDATE) & N+1-free read queries
│   └── utils/               # UTC datetime helpers & domain exceptions
├── alembic/                 # Database migrations
├── scripts/
│   └── seed.py              # Idempotent demo seed script (3 RFQs)
├── tests/
│   ├── conftest.py          # Transactional SAVEPOINT pytest fixtures
│   └── test_auction_engine.py
├── frontend/                # React (Vite + Tailwind + React Router + Axios)
├── requirements.txt
└── .env.example
```

---

## Setup Steps

### Prerequisites
- Python 3.11+
- PostgreSQL 14+
- Node.js 20+ & npm

### 1. Backend Setup
```bash
# Create virtual environment and install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and set DATABASE_URL to your PostgreSQL database

# Run Alembic migrations
alembic upgrade head

# (Optional) Seed 3 demo RFQs (1 ACTIVE near close, 1 CLOSED, 1 FORCE_CLOSED)
python -m scripts.seed

# Start FastAPI dev server
uvicorn app.main:app --reload --port 8000
```

### 2. Running Tests
The test suite uses PostgreSQL features (`UUID`, `JSONB`, `GENERATED ALWAYS AS`, `SELECT ... FOR UPDATE`) and wraps each test in a rolled-back `SAVEPOINT`.
```bash
# Point TEST_DATABASE_URL (or DATABASE_URL in .env) to a test Postgres database
export TEST_DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5432/british_auction_test"
pytest -v
```

### 3. Frontend Setup
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Open `http://localhost:5173`.

### 4. How to Run the Application (Both Servers)
1. Start PostgreSQL and ensure `DATABASE_URL` in `.env` is valid.
2. In terminal 1 (backend):
   ```bash
   source .venv/bin/activate
   uvicorn app.main:app --reload --port 8000
   ```
3. In terminal 2 (frontend):
   ```bash
   cd frontend
   npm run dev
   ```
4. Visit `http://localhost:5173` in your browser (API Swagger docs are at `http://localhost:8000/docs`).

---

## API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Health check (`{"status": "ok"}`). |
| `POST` | `/rfqs` | Create an RFQ and its 1:1 `auction_configs` record. Validates `forced_close_time > bid_close_time > bid_start_time`, `X > 0`, `0 < Y <= 240`, valid `trigger_type`, and non-past `pickup_date`. |
| `GET` | `/rfqs` | List RFQs with `current_lowest_bid`, `bid_close_time`, `forced_close_time`, and live `status`. Supports `?status=UPCOMING\|ACTIVE\|CLOSED\|FORCE_CLOSED`, `?skip=`, and `?limit=`. |
| `GET` | `/rfqs/{id}` | Fetch full RFQ detail, auction config, all bids sorted by `total_price ASC` with `L1`/`L2`/`L3` rank badges, newest-first `activity_logs`, live `status`, and `seconds_remaining`. |
| `POST` | `/rfqs/{id}/bids` | Submit a quote (`supplier_name`, `freight_charges`, `origin_charges`, `destination_charges`, `transit_time_days`, `quote_validity_date`) inside a locked transaction. Returns the created bid, current rank, and `updated_close_time`. |

---

## Key Assumptions & Design Decisions

1. **Single-Currency Reverse Auction:** `total_price = freight + origin_charges + destination_charges` is stored as a PostgreSQL `GENERATED ALWAYS ... STORED` column. Lower `total_price` ranks higher (`L1` = lowest bidder).
2. **Multiple Bids per Supplier:** Suppliers may bid repeatedly while the auction is `ACTIVE`, provided `new_total_price < previous_total_price`. Every bid is kept in an append-only audit ledger, while only each supplier's **latest** accepted bid counts on the active leaderboard.
3. **Tie-Breaking:** Equal `total_price` values are broken by earliest `created_at` (then `bid_id`), so matching an L1 price does not unseat the incumbent L1 bidder.
4. **Live Status Derivation (Server UTC):** All timestamps are stored and evaluated in UTC:
   - `UPCOMING`: `now < bid_start_time`
   - `ACTIVE`: `bid_start_time <= now < min(bid_close_time, forced_close_time)`
   - `FORCE_CLOSED`: auction ended and `bid_close_time == forced_close_time`
   - `CLOSED`: auction ended normally with `bid_close_time < forced_close_time`
5. **Concurrency Control:** `POST /rfqs/{id}/bids` executes inside a single database transaction holding a pessimistic row lock (`SELECT ... FROM rfqs WHERE id = :id FOR UPDATE`), serializing simultaneous bids on the same RFQ.

---

## Auto-Extension Logic Explained

Each RFQ defines a **trigger window** $X$ minutes, an **extension duration** $Y$ minutes, and a **trigger type**:

1. **Window Check:** When an accepted bid arrives at server time `now`, it is inside the trigger window if:
   $$\text{bid\_close\_time} - X\text{ min} \le \text{now} < \text{bid\_close\_time}$$
2. **Trigger Evaluation:** Before inserting the bid and again after inserting it, rankings are snapshotted:
   - `BID_RECEIVED`: Fires on any accepted bid inside the window.
   - `ANY_RANK_CHANGE`: Fires inside the window if the ordered list of supplier IDs changes (`before_order != after_order`, including a new supplier entering the leaderboard).
   - `L1_CHANGE`: Fires inside the window only if the Rank 1 (`L1`) `supplier_id` changes.
3. **Close Time Update & Ceiling Cap:** When triggered:
   $$\text{new\_close} = \min(\text{bid\_close\_time} + Y\text{ min},\ \text{forced\_close\_time})$$
   - If `new_close > bid_close_time`, `bid_close_time` is updated and a `TIME_EXTENDED` entry (with old/new timestamps and reason) is written to `activity_logs`.
   - If `bid_close_time` is already at `forced_close_time`, the close time does not move and a capped `TIME_EXTENDED` audit entry is logged.
4. **Sliding Window on Sequential Bids:** Extensions shift `bid_close_time` forward immediately under the row lock. Subsequent bids are evaluated against the *updated* window `[new_close - X, new_close)`, preventing duplicate extensions from two bids that arrived during the same prior minute.

---

## Future Improvements

- **Real-Time Push (WebSockets / SSE):** Replace 5s/10s polling on the React client with FastAPI WebSockets or Server-Sent Events backed by PostgreSQL `LISTEN/NOTIFY` or Redis Pub/Sub for sub-second leaderboard and extension broadcasts.
- **Authentication & RBAC:** Add JWT/OAuth2 authentication separating Buyer (RFQ creation/management) and Supplier (scoped quote submission without viewing competitor identities if sealed/masked).
- **Background Scheduler for Auction Finalization:** Run a periodic worker (e.g., Celery/APScheduler/arq) to transition expired auctions' persisted `status` column to `CLOSED`/`FORCE_CLOSED`, emit `AUCTION_CLOSED`/`FORCE_CLOSED` activity logs, and send winner notifications.
- **Idempotency Keys & Rate Limiting:** Support `Idempotency-Key` headers on `POST /rfqs/{id}/bids` to safely handle client retries in high-traffic auction windows.
- **Multi-Currency Support:** Store quote currency alongside normalized FX rates at RFQ creation so suppliers can bid in local currencies while ranking on a unified base currency.
