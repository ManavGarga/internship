# Database Schema Design — British Auction RFQ System

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    rfqs ||--|| auction_configs : "configured_by"
    rfqs ||--o{ bids : "receives"
    suppliers ||--o{ bids : "submits"
    rfqs ||--o{ activity_logs : "records"

    rfqs {
        uuid id PK
        varchar reference_id UK
        varchar name
        timestamptz bid_start_time
        timestamptz bid_close_time
        timestamptz original_close_time
        timestamptz forced_close_time
        date pickup_date
        rfq_status status
    }

    auction_configs {
        uuid rfq_id PK,FK
        int trigger_window_minutes
        int extension_minutes
        trigger_type_enum trigger_type
    }

    suppliers {
        uuid id PK
        varchar name
    }

    bids {
        uuid id PK
        uuid rfq_id FK
        uuid supplier_id FK
        numeric freight
        numeric origin_charges
        numeric destination_charges
        numeric total_price
        int transit_time_days
        date quote_validity_date
        timestamptz created_at
    }

    activity_logs {
        uuid id PK
        uuid rfq_id FK
        activity_event_enum event_type
        text message
        timestamptz old_close_time
        timestamptz new_close_time
        jsonb metadata
        timestamptz created_at
    }
```

---

## 2. PostgreSQL DDL (`CREATE TABLE`)

```sql
CREATE TYPE rfq_status AS ENUM (
    'UPCOMING',
    'ACTIVE',
    'CLOSED',
    'FORCE_CLOSED'
);

CREATE TYPE trigger_type_enum AS ENUM (
    'BID_RECEIVED',
    'ANY_RANK_CHANGE',
    'L1_CHANGE'
);

CREATE TYPE activity_event_enum AS ENUM (
    'BID_PLACED',
    'TIME_EXTENDED',
    'RANK_CHANGED',
    'AUCTION_CLOSED',
    'FORCE_CLOSED'
);

CREATE TABLE rfqs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reference_id        VARCHAR(64) NOT NULL UNIQUE,
    name                VARCHAR(255) NOT NULL,
    bid_start_time      TIMESTAMPTZ NOT NULL,
    bid_close_time      TIMESTAMPTZ NOT NULL,
    original_close_time TIMESTAMPTZ NOT NULL,
    forced_close_time   TIMESTAMPTZ NOT NULL,
    pickup_date         DATE NOT NULL,
    status              rfq_status NOT NULL DEFAULT 'UPCOMING',

    CONSTRAINT chk_rfq_start_before_orig_close CHECK (original_close_time > bid_start_time),
    CONSTRAINT chk_rfq_close_not_shrunk      CHECK (bid_close_time >= original_close_time),
    CONSTRAINT chk_rfq_forced_gt_orig_close  CHECK (forced_close_time > original_close_time),
    CONSTRAINT chk_rfq_forced_gte_close      CHECK (forced_close_time >= bid_close_time)
);

CREATE TABLE auction_configs (
    rfq_id                 UUID PRIMARY KEY REFERENCES rfqs(id) ON DELETE CASCADE,
    trigger_window_minutes INTEGER NOT NULL CHECK (trigger_window_minutes >= 0),
    extension_minutes      INTEGER NOT NULL CHECK (extension_minutes >= 0),
    trigger_type           trigger_type_enum NOT NULL
);

CREATE TABLE suppliers (
    id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL
);

CREATE TABLE bids (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rfq_id              UUID NOT NULL REFERENCES rfqs(id) ON DELETE CASCADE,
    supplier_id         UUID NOT NULL REFERENCES suppliers(id) ON DELETE RESTRICT,
    freight             NUMERIC(12, 2) NOT NULL CHECK (freight >= 0),
    origin_charges      NUMERIC(12, 2) NOT NULL CHECK (origin_charges >= 0),
    destination_charges NUMERIC(12, 2) NOT NULL CHECK (destination_charges >= 0),
    total_price         NUMERIC(12, 2) GENERATED ALWAYS AS (freight + origin_charges + destination_charges) STORED,
    transit_time_days   INTEGER NOT NULL CHECK (transit_time_days > 0),
    quote_validity_date DATE NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_bid_total_positive CHECK (freight + origin_charges + destination_charges > 0)
);

CREATE TABLE activity_logs (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rfq_id         UUID NOT NULL REFERENCES rfqs(id) ON DELETE CASCADE,
    event_type     activity_event_enum NOT NULL,
    message        TEXT NOT NULL,
    old_close_time TIMESTAMPTZ,
    new_close_time TIMESTAMPTZ,
    metadata       JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_bids_rfq_total_price      ON bids (rfq_id, total_price);
CREATE INDEX idx_bids_rfq_created_at       ON bids (rfq_id, created_at);
CREATE INDEX idx_bids_rfq_supplier_created ON bids (rfq_id, supplier_id, created_at DESC);
CREATE INDEX idx_activity_logs_rfq_created ON activity_logs (rfq_id, created_at);
```

---

## 3. Design Notes
- **`original_close_time` vs `bid_close_time`:** `forced_close_time > original_close_time` enforces that forced close is strictly greater than initial close, while `forced_close_time >= bid_close_time` permits extensions to reach the forced-close ceiling.
- **Generated `total_price`:** Computed and stored directly by PostgreSQL (`freight + origin_charges + destination_charges`), guaranteeing zero drift between charge components and leaderboard ranking.
- **Append-only `bids` & `activity_logs`:** Every bid revision is preserved for auditability while `(rfq_id, supplier_id, created_at DESC)` enables fast latest-bid lookups per supplier.
