"""Seed script creating 3 sample RFQs (ACTIVE near close, CLOSED, FORCE_CLOSED).

Usage:
    python -m scripts.seed
"""

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select

from app.database import SessionLocal
from app.models.activity_log import ActivityLog
from app.models.enums import ActivityEventType, RFQStatus, TriggerType
from app.models.rfq import RFQ, AuctionConfig
from app.schemas.bid import BidCreate
from app.services.auction_service import place_bid
from app.utils.datetime_utils import utc_now

DEMO_REFS = {
    "active": "RFQ-DEMO-ACTIVE",
    "closed": "RFQ-DEMO-CLOSED",
    "forced": "RFQ-DEMO-FORCED",
}


def _bid(
    supplier: str,
    freight: str,
    origin: str,
    destination: str,
    transit_days: int,
    validity_date,
) -> BidCreate:
    return BidCreate(
        supplier_name=supplier,
        freight_charges=Decimal(freight),
        origin_charges=Decimal(origin),
        destination_charges=Decimal(destination),
        transit_time_days=transit_days,
        quote_validity_date=validity_date,
    )


def seed() -> None:
    now = utc_now()
    pickup = (now + timedelta(days=5)).date()
    validity = (now + timedelta(days=15)).date()

    with SessionLocal() as db:
        existing_refs = set(
            db.scalars(
                select(RFQ.reference_id).where(
                    RFQ.reference_id.in_(list(DEMO_REFS.values()))
                )
            ).all()
        )

        # 1. ACTIVE RFQ near its close time (inside 5-min trigger window)
        if DEMO_REFS["active"] not in existing_refs:
            active_rfq = RFQ(
                reference_id=DEMO_REFS["active"],
                name="Shanghai to Los Angeles (40ft HC)",
                bid_start_time=now - timedelta(minutes=25),
                bid_close_time=now + timedelta(minutes=3),
                original_close_time=now + timedelta(minutes=3),
                forced_close_time=now + timedelta(minutes=30),
                pickup_date=pickup,
                status=RFQStatus.ACTIVE,
                config=AuctionConfig(
                    trigger_window_minutes=5,
                    extension_minutes=5,
                    trigger_type=TriggerType.L1_CHANGE,
                ),
            )
            db.add(active_rfq)
            db.commit()
            db.refresh(active_rfq)

            place_bid(
                db,
                active_rfq.id,
                _bid("Maersk Line", "1500.00", "200.00", "150.00", 18, validity),
                now=now - timedelta(minutes=20),
            )
            place_bid(
                db,
                active_rfq.id,
                _bid("MSC", "1450.00", "190.00", "150.00", 20, validity),
                now=now - timedelta(minutes=15),
            )
            place_bid(
                db,
                active_rfq.id,
                _bid("Hapag-Lloyd", "1400.00", "180.00", "140.00", 17, validity),
                now=now - timedelta(minutes=10),
            )
            print(f"Seeded {DEMO_REFS['active']} (ACTIVE, closes in 3 min)")
        else:
            print(f"Skipped {DEMO_REFS['active']} (already exists)")

        # 2. CLOSED RFQ (ended naturally before forced_close_time)
        if DEMO_REFS["closed"] not in existing_refs:
            closed_at = now - timedelta(minutes=30)
            closed_rfq = RFQ(
                reference_id=DEMO_REFS["closed"],
                name="Mumbai to Rotterdam (20ft FCL)",
                bid_start_time=now - timedelta(minutes=90),
                bid_close_time=closed_at,
                original_close_time=closed_at,
                forced_close_time=now + timedelta(minutes=30),
                pickup_date=pickup,
                status=RFQStatus.ACTIVE,
                config=AuctionConfig(
                    trigger_window_minutes=5,
                    extension_minutes=5,
                    trigger_type=TriggerType.BID_RECEIVED,
                ),
            )
            db.add(closed_rfq)
            db.commit()
            db.refresh(closed_rfq)

            place_bid(
                db,
                closed_rfq.id,
                _bid("Maersk Line", "1750.00", "200.00", "150.00", 22, validity),
                now=now - timedelta(minutes=75),
            )
            place_bid(
                db,
                closed_rfq.id,
                _bid("CMA CGM", "1680.00", "160.00", "140.00", 21, validity),
                now=now - timedelta(minutes=50),
            )

            closed_rfq.status = RFQStatus.CLOSED
            db.add(
                ActivityLog(
                    rfq_id=closed_rfq.id,
                    event_type=ActivityEventType.AUCTION_CLOSED,
                    message="Auction closed naturally at scheduled close time.",
                    created_at=closed_at,
                )
            )
            db.commit()
            print(f"Seeded {DEMO_REFS['closed']} (CLOSED)")
        else:
            print(f"Skipped {DEMO_REFS['closed']} (already exists)")

        # 3. FORCE_CLOSED RFQ (extended repeatedly until hitting forced_close_time)
        if DEMO_REFS["forced"] not in existing_refs:
            orig_close = now - timedelta(minutes=20)
            forced_close = now - timedelta(minutes=10)
            forced_rfq = RFQ(
                reference_id=DEMO_REFS["forced"],
                name="Singapore to Hamburg (Reefer 40ft)",
                bid_start_time=now - timedelta(minutes=120),
                bid_close_time=orig_close,
                original_close_time=orig_close,
                forced_close_time=forced_close,
                pickup_date=pickup,
                status=RFQStatus.ACTIVE,
                config=AuctionConfig(
                    trigger_window_minutes=5,
                    extension_minutes=5,
                    trigger_type=TriggerType.BID_RECEIVED,
                ),
            )
            db.add(forced_rfq)
            db.commit()
            db.refresh(forced_rfq)

            # Initial bid outside trigger window
            place_bid(
                db,
                forced_rfq.id,
                _bid("MSC", "2800.00", "220.00", "180.00", 24, validity),
                now=now - timedelta(minutes=100),
            )
            # Triggers extension 1: -20m -> -15m
            place_bid(
                db,
                forced_rfq.id,
                _bid("Maersk Line", "2650.00", "220.00", "180.00", 23, validity),
                now=now - timedelta(minutes=23),
            )
            # Triggers extension 2: -15m -> -10m (reaches forced_close)
            place_bid(
                db,
                forced_rfq.id,
                _bid("MSC", "2550.00", "220.00", "180.00", 24, validity),
                now=now - timedelta(minutes=17),
            )
            # Already at forced_close -> capped
            place_bid(
                db,
                forced_rfq.id,
                _bid("Hapag-Lloyd", "2500.00", "220.00", "180.00", 22, validity),
                now=now - timedelta(minutes=12),
            )

            forced_rfq.status = RFQStatus.FORCE_CLOSED
            db.add(
                ActivityLog(
                    rfq_id=forced_rfq.id,
                    event_type=ActivityEventType.FORCE_CLOSED,
                    message="Auction reached forced close ceiling and closed.",
                    created_at=forced_close,
                )
            )
            db.commit()
            print(f"Seeded {DEMO_REFS['forced']} (FORCE_CLOSED)")
        else:
            print(f"Skipped {DEMO_REFS['forced']} (already exists)")


if __name__ == "__main__":
    seed()
