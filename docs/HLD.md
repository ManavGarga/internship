# High-Level Design (HLD) — British Auction RFQ System

## 1. Architecture Diagram

![British Auction RFQ Architecture Diagram](<./British Auction RFQ Architecture Diagram.png>)

```mermaid
flowchart LR
    subgraph Client["Client (React + Vite + Tailwind)"]
        UI["RFQ Listing, Create & Details UI"]
    end

    subgraph API["API Layer (FastAPI)"]
        Routes["REST Routes (/rfqs, /rfqs/{id}, /rfqs/{id}/bids)"]
        Valid["Pydantic Request Validation & Error Formatting"]
    end

    subgraph Service["Service Layer"]
        StatusSvc["Status Resolver (Server UTC)"]
        BidSvc["Bid Transaction Orchestrator"]
        Engine["Auction & Extension Engine (Rank, Trigger Window, Close Update)"]
    end

    subgraph DB["PostgreSQL"]
        Lock["Row-Level Pessimistic Lock (SELECT ... FOR UPDATE on rfqs)"]
        Store[("rfqs, auction_configs, suppliers, bids, activity_logs")]
    end

    UI -->|"HTTPS JSON"| Routes
    Routes --> Valid
    Valid --> StatusSvc
    Valid --> BidSvc
    BidSvc -->|"1. Begin Tx + Acquire Lock"| Lock
    Lock -->|"2. Serialized RFQ State"| Engine
    Engine -->|"3. Validate, Insert Bid, Extend Close, Log"| Store
    Store -->|"4. Commit & Return Updated Ranks"| BidSvc
```

---

## 2. Request & Concurrency Flow

1. **RFQ Creation (`POST /rfqs`):**
   - Validates UTC timezone-aware datetimes, `forced_close_time > bid_close_time > bid_start_time`, `trigger_window_minutes > 0`, `0 < extension_minutes <= 240`, valid `trigger_type`, and non-past `pickup_date`.
   - Persists `rfqs` (initializing `original_close_time = bid_close_time`) and `auction_configs` atomically.

2. **Concurrent Bid Processing (`POST /rfqs/{id}/bids`):**
   - Opens a single PostgreSQL transaction and acquires a row lock on the target `rfqs` row (`SELECT ... FROM rfqs WHERE id = :id FOR UPDATE`).
   - Any concurrent bid on the **same** RFQ waits until the active transaction commits, preventing race conditions in:
     - Active/closed checks
     - Strict price improvement checks (`new_total < previous_total`)
     - Before/after leaderboard ranking snapshots
     - Close-time extension updates (`new_close = min(bid_close_time + Y, forced_close_time)`)

3. **Live Status & Read Queries (`GET /rfqs`, `GET /rfqs/{id}`):**
   - Auction status (`UPCOMING`, `ACTIVE`, `CLOSED`, `FORCE_CLOSED`) is derived dynamically from server UTC time against `bid_start_time`, `bid_close_time`, and `forced_close_time`.
   - `GET /rfqs` uses a single `LEFT OUTER JOIN` + `GROUP BY` aggregate (`MIN(bids.total_price)`).
   - `GET /rfqs/{id}` uses SQLAlchemy `joinedload` + `selectinload` to load config, bids + suppliers, and activity logs in constant query count without N+1 queries.
