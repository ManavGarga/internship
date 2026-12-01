import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.bid import Bid
from app.models.enums import ActivityEventType, RFQStatus, TriggerType
from app.models.rfq import RFQ, AuctionConfig
from app.models.supplier import Supplier
from app.schemas.bid import BidCreate, BidRead, BidSubmitResponse
from app.utils.datetime_utils import ensure_utc, utc_now
from app.utils.exceptions import BadRequestError, ConflictError, NotFoundError


@dataclass(frozen=True)
class RankedBidder:
    rank: int
    supplier_id: uuid.UUID
    supplier_name: str
    bid_id: uuid.UUID
    total_price: Decimal
    created_at: datetime


def get_auction_status(rfq: RFQ, now: datetime | None = None) -> RFQStatus:
    """Derive auction status from server/injected UTC time and RFQ timestamps.

    - UPCOMING: now < bid_start_time
    - ACTIVE: bid_start_time <= now < min(bid_close_time, forced_close_time)
    - FORCE_CLOSED: auction has ended and bid_close_time reached forced_close_time
    - CLOSED: auction ended naturally before reaching forced_close_time
    """
    current_time = ensure_utc(now) if now is not None else utc_now()
    start_time = ensure_utc(rfq.bid_start_time)
    close_time = ensure_utc(rfq.bid_close_time)
    forced_close = ensure_utc(rfq.forced_close_time)
    effective_close = min(close_time, forced_close)

    if current_time < start_time:
        return RFQStatus.UPCOMING
    if current_time < effective_close:
        return RFQStatus.ACTIVE
    if close_time >= forced_close:
        return RFQStatus.FORCE_CLOSED
    return RFQStatus.CLOSED


def _get_or_create_supplier(db: Session, supplier_name: str) -> Supplier:
    """Fetch supplier by case-insensitive name, or create a new record."""
    supplier = db.scalars(
        select(Supplier)
        .where(func.lower(Supplier.name) == supplier_name.lower())
        .limit(1)
    ).first()
    if supplier is None:
        supplier = Supplier(name=supplier_name)
        db.add(supplier)
        db.flush()
    return supplier


def _compute_rankings(db: Session, rfq_id: uuid.UUID) -> list[RankedBidder]:
    """Rank suppliers by their latest accepted bid (lowest total_price, earliest tie-break)."""
    latest_per_supplier = (
        select(
            Bid.id.label("bid_id"),
            Bid.supplier_id.label("supplier_id"),
            Bid.total_price.label("total_price"),
            Bid.created_at.label("created_at"),
            func.row_number()
            .over(
                partition_by=Bid.supplier_id,
                order_by=[Bid.created_at.desc(), Bid.id.desc()],
            )
            .label("rn"),
        )
        .where(Bid.rfq_id == rfq_id)
        .subquery()
    )

    rows = db.execute(
        select(
            latest_per_supplier.c.bid_id,
            latest_per_supplier.c.supplier_id,
            Supplier.name.label("supplier_name"),
            latest_per_supplier.c.total_price,
            latest_per_supplier.c.created_at,
        )
        .join(Supplier, Supplier.id == latest_per_supplier.c.supplier_id)
        .where(latest_per_supplier.c.rn == 1)
        .order_by(
            latest_per_supplier.c.total_price.asc(),
            latest_per_supplier.c.created_at.asc(),
            latest_per_supplier.c.bid_id.asc(),
        )
    ).all()

    return [
        RankedBidder(
            rank=idx,
            supplier_id=row.supplier_id,
            supplier_name=row.supplier_name,
            bid_id=row.bid_id,
            total_price=row.total_price,
            created_at=ensure_utc(row.created_at),
        )
        for idx, row in enumerate(rows, start=1)
    ]


def _evaluate_trigger(
    trigger_type: TriggerType,
    supplier: Supplier,
    before_ranks: list[RankedBidder],
    after_ranks: list[RankedBidder],
) -> tuple[bool, str | None]:
    """Determine if the auto-extension trigger fires and build a human-readable reason."""
    if trigger_type == TriggerType.BID_RECEIVED:
        return True, f"bid received from {supplier.name}"

    before_order = [entry.supplier_id for entry in before_ranks]
    after_order = [entry.supplier_id for entry in after_ranks]

    if trigger_type == TriggerType.ANY_RANK_CHANGE:
        if before_order != after_order:
            before_l1 = before_ranks[0] if before_ranks else None
            after_l1 = after_ranks[0]
            if before_l1 is None:
                return True, f"{after_l1.supplier_name} took L1"
            if before_l1.supplier_id != after_l1.supplier_id:
                return (
                    True,
                    f"L1 changed from {before_l1.supplier_name} to {after_l1.supplier_name}",
                )
            return True, f"rankings changed after bid from {supplier.name}"
        return False, None

    if trigger_type == TriggerType.L1_CHANGE:
        before_l1 = before_ranks[0] if before_ranks else None
        after_l1 = after_ranks[0]
        before_l1_id = before_l1.supplier_id if before_l1 is not None else None
        if before_l1_id != after_l1.supplier_id:
            if before_l1 is None:
                return True, f"{after_l1.supplier_name} became L1"
            return (
                True,
                f"L1 changed from {before_l1.supplier_name} to {after_l1.supplier_name}",
            )
        return False, None

    return False, None


def _format_minutes(delta: timedelta) -> str:
    minutes = delta.total_seconds() / 60
    if minutes.is_integer():
        return str(int(minutes))
    return f"{minutes:.2f}".rstrip("0").rstrip(".")


def place_bid(
    db: Session,
    rfq_id: uuid.UUID,
    payload: BidCreate,
    now: datetime | None = None,
) -> BidSubmitResponse:
    """Process a supplier bid atomically under a pessimistic row lock on the RFQ."""
    current_time = ensure_utc(now) if now is not None else utc_now()

    try:
        # Lock ONLY the rfqs row first (avoids Postgres FOR UPDATE + outer-join restrictions).
        rfq = db.scalars(
            select(RFQ).where(RFQ.id == rfq_id).with_for_update()
        ).first()
        if rfq is None:
            raise NotFoundError(
                message=f"RFQ '{rfq_id}' not found.",
                error="RFQ_NOT_FOUND",
            )

        config = db.scalars(
            select(AuctionConfig).where(AuctionConfig.rfq_id == rfq.id)
        ).first()
        if config is None:
            raise BadRequestError(
                message=f"Auction configuration missing for RFQ '{rfq_id}'.",
                error="MISSING_AUCTION_CONFIG",
            )

        # 1. Reject if the auction is not currently ACTIVE.
        auction_status = get_auction_status(rfq, now=current_time)
        if auction_status != RFQStatus.ACTIVE:
            raise ConflictError(
                message=f"Auction is not active (current status: {auction_status.value}).",
                error="AUCTION_NOT_ACTIVE",
                details=[{"field": "status", "message": auction_status.value}],
            )

        if payload.quote_validity_date < current_time.date():
            raise BadRequestError(
                message="quote_validity_date cannot be earlier than the current UTC date.",
                error="INVALID_QUOTE_VALIDITY",
                details=[
                    {
                        "field": "quote_validity_date",
                        "message": "Must be on or after the current UTC date.",
                    }
                ],
            )

        # 2. Compute total_price = freight + origin_charges + destination_charges.
        total_price = (
            payload.freight_charges
            + payload.origin_charges
            + payload.destination_charges
        ).quantize(Decimal("0.01"))

        supplier = _get_or_create_supplier(db, payload.supplier_name)

        # 3. Reject if the supplier's new total is not strictly lower than their previous total.
        previous_bid = db.scalars(
            select(Bid)
            .where(Bid.rfq_id == rfq.id, Bid.supplier_id == supplier.id)
            .order_by(Bid.created_at.desc(), Bid.id.desc())
            .limit(1)
        ).first()
        if previous_bid is not None and total_price >= previous_bid.total_price:
            raise BadRequestError(
                message=(
                    f"New bid total ({total_price}) must be strictly lower than "
                    f"previous bid total ({previous_bid.total_price})."
                ),
                error="BID_NOT_LOWER",
                details=[
                    {
                        "field": "total_price",
                        "message": f"Must be < {previous_bid.total_price}.",
                    }
                ],
            )

        # 4. Snapshot rankings BEFORE inserting the bid.
        before_ranks = _compute_rankings(db, rfq.id)
        before_rank_map = {entry.supplier_id: entry.rank for entry in before_ranks}
        before_order = [entry.supplier_id for entry in before_ranks]

        # 5. Insert the bid (with server/injected UTC timestamp) and compute rankings AFTER.
        new_bid = Bid(
            rfq_id=rfq.id,
            supplier_id=supplier.id,
            freight=payload.freight_charges,
            origin_charges=payload.origin_charges,
            destination_charges=payload.destination_charges,
            transit_time_days=payload.transit_time_days,
            quote_validity_date=payload.quote_validity_date,
            created_at=current_time,
        )
        db.add(new_bid)
        db.flush()
        db.refresh(new_bid)

        after_ranks = _compute_rankings(db, rfq.id)
        after_rank_map = {entry.supplier_id: entry.rank for entry in after_ranks}
        after_order = [entry.supplier_id for entry in after_ranks]
        supplier_rank = after_rank_map[supplier.id]

        # 6. Log BID_PLACED (and RANK_CHANGED if leaderboard ordering changed).
        db.add(
            ActivityLog(
                rfq_id=rfq.id,
                event_type=ActivityEventType.BID_PLACED,
                message=(
                    f"Bid placed by {supplier.name} for {total_price} "
                    f"(Rank #{supplier_rank})"
                ),
                event_metadata={
                    "bid_id": str(new_bid.id),
                    "supplier_id": str(supplier.id),
                    "supplier_name": supplier.name,
                    "total_price": str(total_price),
                    "rank": supplier_rank,
                    "previous_rank": before_rank_map.get(supplier.id),
                },
                created_at=current_time,
            )
        )

        if before_order != after_order:
            db.add(
                ActivityLog(
                    rfq_id=rfq.id,
                    event_type=ActivityEventType.RANK_CHANGED,
                    message=f"Leaderboard updated after bid by {supplier.name} (Rank #{supplier_rank})",
                    event_metadata={
                        "bid_id": str(new_bid.id),
                        "before_order": [str(sid) for sid in before_order],
                        "after_order": [str(sid) for sid in after_order],
                    },
                    created_at=current_time,
                )
            )

        # 7. Check whether the bid arrived inside the trigger window [close - X, close).
        close_time = ensure_utc(rfq.bid_close_time)
        forced_close = ensure_utc(rfq.forced_close_time)
        trigger_window_start = close_time - timedelta(
            minutes=config.trigger_window_minutes
        )
        in_trigger_window = current_time >= trigger_window_start

        extended = False
        extension_capped = False

        if in_trigger_window and config.extension_minutes > 0:
            # 8. Evaluate the configured trigger rule.
            triggered, reason = _evaluate_trigger(
                trigger_type=config.trigger_type,
                supplier=supplier,
                before_ranks=before_ranks,
                after_ranks=after_ranks,
            )

            if triggered:
                # 9. Compute new_close = min(close_time + Y, forced_close_time).
                candidate_close = close_time + timedelta(
                    minutes=config.extension_minutes
                )
                new_close = min(candidate_close, forced_close)

                if new_close > close_time:
                    rfq.bid_close_time = new_close
                    extended = True
                    extension_capped = candidate_close > forced_close
                    actual_mins = _format_minutes(new_close - close_time)
                    cap_note = " (capped at forced close)" if extension_capped else ""
                    db.add(
                        ActivityLog(
                            rfq_id=rfq.id,
                            event_type=ActivityEventType.TIME_EXTENDED,
                            message=f"Extended by {actual_mins} min{cap_note}: {reason}",
                            old_close_time=close_time,
                            new_close_time=new_close,
                            event_metadata={
                                "trigger_type": config.trigger_type.value,
                                "configured_extension_minutes": config.extension_minutes,
                                "capped_by_forced_close": extension_capped,
                                "bid_id": str(new_bid.id),
                            },
                            created_at=current_time,
                        )
                    )
                else:
                    # Already at forced_close_time; record that extension was capped.
                    extension_capped = True
                    db.add(
                        ActivityLog(
                            rfq_id=rfq.id,
                            event_type=ActivityEventType.TIME_EXTENDED,
                            message=(
                                f"Extension capped at forced close "
                                f"({forced_close.isoformat()}): {reason}"
                            ),
                            old_close_time=close_time,
                            new_close_time=close_time,
                            event_metadata={
                                "trigger_type": config.trigger_type.value,
                                "configured_extension_minutes": config.extension_minutes,
                                "capped_by_forced_close": True,
                                "already_at_forced_close": True,
                                "bid_id": str(new_bid.id),
                            },
                            created_at=current_time,
                        )
                    )

        # Keep persisted status synchronized while auction remains ACTIVE.
        updated_status = get_auction_status(rfq, now=current_time)
        rfq.status = updated_status

        db.commit()
        db.refresh(rfq)
        db.refresh(new_bid)

        # 10. Return the bid, its rank, and the updated close time.
        return BidSubmitResponse(
            bid=BidRead(
                id=new_bid.id,
                rfq_id=new_bid.rfq_id,
                supplier_id=new_bid.supplier_id,
                supplier_name=supplier.name,
                freight=new_bid.freight,
                origin_charges=new_bid.origin_charges,
                destination_charges=new_bid.destination_charges,
                total_price=new_bid.total_price,
                transit_time_days=new_bid.transit_time_days,
                quote_validity_date=new_bid.quote_validity_date,
                created_at=ensure_utc(new_bid.created_at),
            ),
            rank=supplier_rank,
            updated_close_time=ensure_utc(rfq.bid_close_time),
            extended=extended,
            extension_capped=extension_capped,
            auction_status=updated_status,
        )
    except Exception:
        db.rollback()
        raise
