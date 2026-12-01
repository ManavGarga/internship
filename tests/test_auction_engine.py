import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.enums import ActivityEventType, RFQStatus, TriggerType
from app.models.rfq import RFQ, AuctionConfig
from app.schemas.bid import BidCreate
from app.schemas.rfq import AuctionConfigCreate, RFQCreate
from app.services.auction_service import get_auction_status, place_bid
from app.utils.exceptions import BadRequestError, ConflictError

BASE_TIME = datetime(2026, 12, 10, 10, 0, 0, tzinfo=timezone.utc)


def _create_rfq_record(
    db: Session,
    *,
    start_time: datetime = BASE_TIME,
    close_time: datetime = BASE_TIME + timedelta(minutes=30),
    forced_close_time: datetime = BASE_TIME + timedelta(minutes=60),
    trigger_window_minutes: int = 5,
    extension_minutes: int = 5,
    trigger_type: TriggerType = TriggerType.L1_CHANGE,
) -> RFQ:
    rfq = RFQ(
        reference_id=f"RFQ-{uuid.uuid4().hex[:8].upper()}",
        name="Test Ocean Freight RFQ",
        bid_start_time=start_time,
        bid_close_time=close_time,
        original_close_time=close_time,
        forced_close_time=forced_close_time,
        pickup_date=date(2026, 12, 20),
        status=RFQStatus.ACTIVE,
        config=AuctionConfig(
            trigger_window_minutes=trigger_window_minutes,
            extension_minutes=extension_minutes,
            trigger_type=trigger_type,
        ),
    )
    db.add(rfq)
    db.commit()
    db.refresh(rfq)
    return rfq


def _bid_payload(
    supplier_name: str,
    freight: str,
    origin: str = "0.00",
    destination: str = "0.00",
    transit_days: int = 12,
    validity: date = date(2026, 12, 25),
) -> BidCreate:
    return BidCreate(
        supplier_name=supplier_name,
        freight_charges=Decimal(freight),
        origin_charges=Decimal(origin),
        destination_charges=Decimal(destination),
        transit_time_days=transit_days,
        quote_validity_date=validity,
    )


def test_bid_outside_trigger_window_does_not_extend(db_session: Session):
    close_at = BASE_TIME + timedelta(minutes=30)
    rfq = _create_rfq_record(
        db_session,
        close_time=close_at,
        forced_close_time=BASE_TIME + timedelta(minutes=60),
        trigger_window_minutes=5,
        extension_minutes=5,
        trigger_type=TriggerType.BID_RECEIVED,
    )

    # 10 minutes before close -> outside 5-minute trigger window
    res = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier A", "1000.00"),
        now=close_at - timedelta(minutes=10),
    )

    assert res.extended is False
    assert res.updated_close_time == close_at
    assert res.rank == 1


def test_trigger_bid_received_inside_window_extends(db_session: Session):
    close_at = BASE_TIME + timedelta(minutes=30)
    rfq = _create_rfq_record(
        db_session,
        close_time=close_at,
        trigger_window_minutes=5,
        extension_minutes=5,
        trigger_type=TriggerType.BID_RECEIVED,
    )

    # First bid outside window to establish L1
    place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier A", "1000.00"),
        now=close_at - timedelta(minutes=15),
    )

    # Even a worse (non-L1) bid inside the window triggers BID_RECEIVED
    res = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier B", "1200.00"),
        now=close_at - timedelta(minutes=2),
    )

    assert res.extended is True
    assert res.rank == 2
    assert res.updated_close_time == close_at + timedelta(minutes=5)


def test_trigger_any_rank_change_extends_and_skips_appropriately(db_session: Session):
    close_at = BASE_TIME + timedelta(minutes=30)
    rfq = _create_rfq_record(
        db_session,
        close_time=close_at,
        trigger_window_minutes=5,
        extension_minutes=5,
        trigger_type=TriggerType.ANY_RANK_CHANGE,
    )

    # Outside window: A=1000 (L1), B=1200 (L2)
    place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier A", "1000.00"),
        now=close_at - timedelta(minutes=20),
    )
    place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier B", "1200.00"),
        now=close_at - timedelta(minutes=15),
    )

    # Inside window: B lowers to 1100 -> still L2, supplier ordering [A, B] unchanged -> NO extension
    res_no_change = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier B", "1100.00"),
        now=close_at - timedelta(minutes=4),
    )
    assert res_no_change.extended is False
    assert res_no_change.rank == 2
    assert res_no_change.updated_close_time == close_at

    # Inside window: C bids 1050 -> overtakes B (ordering becomes [A, C, B]) -> EXTENDS
    res_rank_change = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier C", "1050.00"),
        now=close_at - timedelta(minutes=2),
    )
    assert res_rank_change.extended is True
    assert res_rank_change.rank == 2
    assert res_rank_change.updated_close_time == close_at + timedelta(minutes=5)


def test_trigger_l1_change_extends_only_when_l1_supplier_changes(db_session: Session):
    close_at = BASE_TIME + timedelta(minutes=30)
    rfq = _create_rfq_record(
        db_session,
        close_time=close_at,
        trigger_window_minutes=5,
        extension_minutes=5,
        trigger_type=TriggerType.L1_CHANGE,
    )

    # Establish A=1000 (L1), B=1200 (L2) outside window
    place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier A", "1000.00"),
        now=close_at - timedelta(minutes=20),
    )
    place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier B", "1200.00"),
        now=close_at - timedelta(minutes=15),
    )

    # Inside window: A lowers own L1 to 950 -> L1 supplier is still A -> NO extension
    res_same_l1 = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier A", "950.00"),
        now=close_at - timedelta(minutes=4),
    )
    assert res_same_l1.extended is False
    assert res_same_l1.updated_close_time == close_at

    # Inside window: C enters at 1100 (L2) -> L1 is still A -> NO extension
    res_new_l2 = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier C", "1100.00"),
        now=close_at - timedelta(minutes=3),
    )
    assert res_new_l2.extended is False
    assert res_new_l2.rank == 2

    # Inside window: B bids 900 -> B becomes new L1 -> EXTENDS
    res_new_l1 = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier B", "900.00"),
        now=close_at - timedelta(minutes=1),
    )
    assert res_new_l1.extended is True
    assert res_new_l1.rank == 1
    assert res_new_l1.updated_close_time == close_at + timedelta(minutes=5)

    ext_log = db_session.scalars(
        select(ActivityLog)
        .where(
            ActivityLog.rfq_id == rfq.id,
            ActivityLog.event_type == ActivityEventType.TIME_EXTENDED,
        )
        .order_by(ActivityLog.created_at.desc())
    ).first()
    assert ext_log is not None
    assert "L1 changed from Supplier A to Supplier B" in ext_log.message


def test_extension_capped_at_forced_close_time(db_session: Session):
    close_at = BASE_TIME + timedelta(minutes=30)
    forced_at = BASE_TIME + timedelta(minutes=33)  # Only 3 min headroom
    rfq = _create_rfq_record(
        db_session,
        close_time=close_at,
        forced_close_time=forced_at,
        trigger_window_minutes=5,
        extension_minutes=5,
        trigger_type=TriggerType.BID_RECEIVED,
    )

    # First bid inside window extends by 3 min (capped at forced_at)
    res1 = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier A", "1000.00"),
        now=close_at - timedelta(minutes=2),
    )
    assert res1.extended is True
    assert res1.extension_capped is True
    assert res1.updated_close_time == forced_at

    # Second bid inside window while already at forced_at: capped, does not move past forced_at
    res2 = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier B", "950.00"),
        now=forced_at - timedelta(minutes=1),
    )
    assert res2.extended is False
    assert res2.extension_capped is True
    assert res2.updated_close_time == forced_at


def test_bid_before_start_after_close_and_after_force_close_rejected(db_session: Session):
    close_at = BASE_TIME + timedelta(minutes=30)
    forced_at = BASE_TIME + timedelta(minutes=35)

    # Normal closed RFQ (bid_close_time < forced_close_time)
    closed_rfq = _create_rfq_record(
        db_session,
        close_time=close_at,
        forced_close_time=forced_at,
    )

    # Before start -> UPCOMING -> rejected
    with pytest.raises(ConflictError) as exc_upcoming:
        place_bid(
            db_session,
            closed_rfq.id,
            _bid_payload("Supplier A", "1000.00"),
            now=BASE_TIME - timedelta(seconds=1),
        )
    assert exc_upcoming.value.error == "AUCTION_NOT_ACTIVE"

    # Exact close time -> CLOSED -> rejected
    assert get_auction_status(closed_rfq, now=close_at) == RFQStatus.CLOSED
    with pytest.raises(ConflictError):
        place_bid(
            db_session,
            closed_rfq.id,
            _bid_payload("Supplier A", "1000.00"),
            now=close_at,
        )

    # Force-closed RFQ (bid_close_time == forced_close_time)
    force_closed_rfq = _create_rfq_record(
        db_session,
        close_time=close_at,
        forced_close_time=forced_at,
        trigger_window_minutes=5,
        extension_minutes=5,
        trigger_type=TriggerType.BID_RECEIVED,
    )
    place_bid(
        db_session,
        force_closed_rfq.id,
        _bid_payload("Supplier A", "1000.00"),
        now=close_at - timedelta(minutes=1),
    )
    db_session.refresh(force_closed_rfq)
    assert (
        get_auction_status(force_closed_rfq, now=forced_at)
        == RFQStatus.FORCE_CLOSED
    )
    with pytest.raises(ConflictError):
        place_bid(
            db_session,
            force_closed_rfq.id,
            _bid_payload("Supplier B", "900.00"),
            now=forced_at,
        )


def test_multiple_extensions_in_sequence(db_session: Session):
    close_at = BASE_TIME + timedelta(minutes=30)
    forced_at = BASE_TIME + timedelta(minutes=50)
    rfq = _create_rfq_record(
        db_session,
        close_time=close_at,
        forced_close_time=forced_at,
        trigger_window_minutes=5,
        extension_minutes=5,
        trigger_type=TriggerType.L1_CHANGE,
    )

    # 10:27 -> inside [10:25, 10:30) -> extends close to 10:35
    r1 = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier A", "1000.00"),
        now=BASE_TIME + timedelta(minutes=27),
    )
    assert r1.extended is True
    assert r1.updated_close_time == BASE_TIME + timedelta(minutes=35)

    # 10:28 -> outside shifted window [10:30, 10:35) -> does NOT extend again
    r2 = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier B", "950.00"),
        now=BASE_TIME + timedelta(minutes=28),
    )
    assert r2.extended is False
    assert r2.updated_close_time == BASE_TIME + timedelta(minutes=35)

    # 10:32 -> inside shifted window [10:30, 10:35) -> extends close to 10:40
    r3 = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier A", "900.00"),
        now=BASE_TIME + timedelta(minutes=32),
    )
    assert r3.extended is True
    assert r3.updated_close_time == BASE_TIME + timedelta(minutes=40)


def test_tie_breaking_earliest_bid_and_repeat_bid_must_be_lower(db_session: Session):
    close_at = BASE_TIME + timedelta(minutes=30)
    rfq = _create_rfq_record(
        db_session,
        close_time=close_at,
        trigger_window_minutes=5,
        extension_minutes=5,
        trigger_type=TriggerType.L1_CHANGE,
    )

    # Supplier A bids 1000 (800 + 100 + 100) at +5m
    res_a = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier A", "800.00", "100.00", "100.00"),
        now=BASE_TIME + timedelta(minutes=5),
    )
    assert res_a.rank == 1
    assert res_a.bid.total_price == Decimal("1000.00")

    # Supplier B matches 1000 inside trigger window -> earliest bid (A) stays L1; B is L2; L1_CHANGE does not trigger
    res_b = place_bid(
        db_session,
        rfq.id,
        _bid_payload("Supplier B", "900.00", "50.00", "50.00"),
        now=close_at - timedelta(minutes=2),
    )
    assert res_b.rank == 2
    assert res_b.extended is False

    # Supplier A submits same total 1000 again -> rejected (must be strictly lower)
    with pytest.raises(BadRequestError) as exc_not_lower:
        place_bid(
            db_session,
            rfq.id,
            _bid_payload("Supplier A", "1000.00"),
            now=close_at - timedelta(minutes=1),
        )
    assert exc_not_lower.value.error == "BID_NOT_LOWER"


def test_validation_forced_close_lte_close_rejected(client: TestClient):
    start = datetime.now(timezone.utc) + timedelta(minutes=5)
    close = start + timedelta(minutes=30)

    # 1. Direct Pydantic schema check: forced_close == close
    with pytest.raises(ValidationError):
        RFQCreate(
            reference_id="RFQ-INVALID-1",
            name="Invalid Timeline RFQ",
            bid_start_time=start,
            bid_close_time=close,
            forced_close_time=close,
            pickup_date=(start + timedelta(days=2)).date(),
            config=AuctionConfigCreate(
                trigger_window_minutes=5,
                extension_minutes=5,
                trigger_type=TriggerType.L1_CHANGE,
            ),
        )

    # 2. HTTP API check: forced_close < close returns 422 with structured error
    resp = client.post(
        "/rfqs",
        json={
            "reference_id": "RFQ-INVALID-2",
            "name": "Invalid Timeline RFQ",
            "bid_start_time": start.isoformat(),
            "bid_close_time": close.isoformat(),
            "forced_close_time": (close - timedelta(minutes=5)).isoformat(),
            "pickup_date": (start + timedelta(days=2)).date().isoformat(),
            "config": {
                "trigger_window_minutes": 5,
                "extension_minutes": 5,
                "trigger_type": "L1_CHANGE",
            },
        },
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["error"] == "VALIDATION_ERROR"
