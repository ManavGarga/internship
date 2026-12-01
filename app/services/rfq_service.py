import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.bid import Bid
from app.models.enums import RFQStatus
from app.models.rfq import RFQ, AuctionConfig
from app.schemas.rfq import (
    ActivityLogItem,
    AuctionConfigRead,
    RFQBidsItem,
    RFQCreate,
    RFQDetailRead,
    RFQListItem,
    RFQRead,
)
from app.services.auction_service import get_auction_status
from app.utils.datetime_utils import ensure_utc, utc_now
from app.utils.exceptions import ConflictError, NotFoundError


def to_rfq_read(rfq: RFQ, now: datetime | None = None) -> RFQRead:
    """Serialize an RFQ ORM instance with its dynamically derived UTC status."""
    return RFQRead(
        id=rfq.id,
        reference_id=rfq.reference_id,
        name=rfq.name,
        bid_start_time=ensure_utc(rfq.bid_start_time),
        bid_close_time=ensure_utc(rfq.bid_close_time),
        original_close_time=ensure_utc(rfq.original_close_time),
        forced_close_time=ensure_utc(rfq.forced_close_time),
        pickup_date=rfq.pickup_date,
        status=get_auction_status(rfq, now=now),
        config=AuctionConfigRead.model_validate(rfq.config),
    )


def create_rfq(db: Session, payload: RFQCreate) -> RFQRead:
    """Create a new RFQ and its 1:1 auction configuration."""
    existing = db.scalar(
        select(RFQ.id).where(RFQ.reference_id == payload.reference_id)
    )
    if existing is not None:
        raise ConflictError(
            message=f"RFQ with reference_id '{payload.reference_id}' already exists.",
            error="DUPLICATE_REFERENCE_ID",
            details=[{"field": "reference_id", "message": "Must be unique."}],
        )

    now = utc_now()
    rfq = RFQ(
        reference_id=payload.reference_id,
        name=payload.name,
        bid_start_time=payload.bid_start_time,
        bid_close_time=payload.bid_close_time,
        original_close_time=payload.bid_close_time,
        forced_close_time=payload.forced_close_time,
        pickup_date=payload.pickup_date,
        status=RFQStatus.UPCOMING,
        config=AuctionConfig(
            trigger_window_minutes=payload.config.trigger_window_minutes,
            extension_minutes=payload.config.extension_minutes,
            trigger_type=payload.config.trigger_type,
        ),
    )
    rfq.status = get_auction_status(rfq, now=now)

    db.add(rfq)
    db.commit()
    db.refresh(rfq)
    return to_rfq_read(rfq, now=now)


def list_rfqs(
    db: Session,
    status: RFQStatus | None = None,
    skip: int = 0,
    limit: int = 50,
    now: datetime | None = None,
) -> list[RFQListItem]:
    """List RFQs with SQL-aggregated lowest bid and live UTC-derived status (no N+1)."""
    current_time = ensure_utc(now) if now is not None else utc_now()

    stmt = (
        select(
            RFQ,
            func.min(Bid.total_price).label("current_lowest_bid"),
        )
        .outerjoin(Bid, Bid.rfq_id == RFQ.id)
        .group_by(RFQ.id)
        .order_by(RFQ.bid_start_time.desc())
    )
    rows = db.execute(stmt).all()

    items: list[RFQListItem] = []
    for rfq, current_lowest_bid in rows:
        live_status = get_auction_status(rfq, now=current_time)
        if status is not None and live_status != status:
            continue
        items.append(
            RFQListItem(
                id=rfq.id,
                reference_id=rfq.reference_id,
                name=rfq.name,
                current_lowest_bid=current_lowest_bid,
                bid_start_time=ensure_utc(rfq.bid_start_time),
                bid_close_time=ensure_utc(rfq.bid_close_time),
                forced_close_time=ensure_utc(rfq.forced_close_time),
                pickup_date=rfq.pickup_date,
                status=live_status,
            )
        )

    return items[skip : skip + limit]


def get_rfq_detail(
    db: Session,
    rfq_id: uuid.UUID,
    now: datetime | None = None,
) -> RFQDetailRead:
    """Fetch full RFQ details, ranked bids, activity logs, status, and countdown without N+1 queries."""
    rfq = db.scalars(
        select(RFQ)
        .options(
            joinedload(RFQ.config),
            selectinload(RFQ.bids).joinedload(Bid.supplier),
            selectinload(RFQ.activity_logs),
        )
        .where(RFQ.id == rfq_id)
    ).first()
    if rfq is None:
        raise NotFoundError(
            message=f"RFQ '{rfq_id}' not found.",
            error="RFQ_NOT_FOUND",
        )

    current_time = ensure_utc(now) if now is not None else utc_now()
    live_status = get_auction_status(rfq, now=current_time)

    start_time = ensure_utc(rfq.bid_start_time)
    close_time = ensure_utc(rfq.bid_close_time)
    forced_close = ensure_utc(rfq.forced_close_time)
    effective_close = min(close_time, forced_close)

    seconds_remaining = (
        max(0, int((effective_close - current_time).total_seconds()))
        if live_status == RFQStatus.ACTIVE
        else 0
    )
    seconds_until_start = (
        max(0, int((start_time - current_time).total_seconds()))
        if live_status == RFQStatus.UPCOMING
        else 0
    )

    # Identify each supplier's latest bid, then assign leaderboard ranks (L1, L2, L3...).
    latest_bid_by_supplier: dict[uuid.UUID, Bid] = {}
    for bid in sorted(
        rfq.bids,
        key=lambda b: (ensure_utc(b.created_at), str(b.id)),
        reverse=True,
    ):
        if bid.supplier_id not in latest_bid_by_supplier:
            latest_bid_by_supplier[bid.supplier_id] = bid

    ranked_latest = sorted(
        latest_bid_by_supplier.values(),
        key=lambda b: (b.total_price, ensure_utc(b.created_at), str(b.id)),
    )
    rank_by_bid_id: dict[uuid.UUID, int] = {
        bid.id: idx for idx, bid in enumerate(ranked_latest, start=1)
    }

    sorted_bids = sorted(
        rfq.bids,
        key=lambda b: (b.total_price, ensure_utc(b.created_at), str(b.id)),
    )
    bid_items = [
        RFQBidsItem(
            id=bid.id,
            supplier_id=bid.supplier_id,
            supplier_name=bid.supplier.name,
            rank=(
                f"L{rank_by_bid_id[bid.id]}"
                if bid.id in rank_by_bid_id
                else None
            ),
            rank_position=rank_by_bid_id.get(bid.id),
            is_latest=bid.id in rank_by_bid_id,
            freight=bid.freight,
            origin_charges=bid.origin_charges,
            destination_charges=bid.destination_charges,
            total_price=bid.total_price,
            transit_time_days=bid.transit_time_days,
            quote_validity_date=bid.quote_validity_date,
            created_at=ensure_utc(bid.created_at),
        )
        for bid in sorted_bids
    ]

    sorted_logs = sorted(
        rfq.activity_logs,
        key=lambda log: (ensure_utc(log.created_at), str(log.id)),
        reverse=True,
    )
    log_items = [
        ActivityLogItem(
            id=log.id,
            event_type=log.event_type,
            message=log.message,
            old_close_time=(
                ensure_utc(log.old_close_time)
                if log.old_close_time is not None
                else None
            ),
            new_close_time=(
                ensure_utc(log.new_close_time)
                if log.new_close_time is not None
                else None
            ),
            metadata=log.event_metadata or {},
            created_at=ensure_utc(log.created_at),
        )
        for log in sorted_logs
    ]

    return RFQDetailRead(
        id=rfq.id,
        reference_id=rfq.reference_id,
        name=rfq.name,
        bid_start_time=start_time,
        bid_close_time=close_time,
        original_close_time=ensure_utc(rfq.original_close_time),
        forced_close_time=forced_close,
        pickup_date=rfq.pickup_date,
        status=live_status,
        seconds_remaining=seconds_remaining,
        seconds_until_start=seconds_until_start,
        config=AuctionConfigRead.model_validate(rfq.config),
        bids=bid_items,
        activity_logs=log_items,
    )
