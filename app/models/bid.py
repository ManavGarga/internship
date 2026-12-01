import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.rfq import RFQ
    from app.models.supplier import Supplier


class Bid(Base):
    __tablename__ = "bids"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    rfq_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rfqs.id", ondelete="CASCADE"),
        nullable=False,
    )
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        nullable=False,
    )
    freight: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    origin_charges: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    destination_charges: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        Computed(
            "freight + origin_charges + destination_charges",
            persisted=True,
        ),
    )
    transit_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    quote_validity_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    rfq: Mapped["RFQ"] = relationship(back_populates="bids")
    supplier: Mapped["Supplier"] = relationship(back_populates="bids")

    __table_args__ = (
        CheckConstraint("freight >= 0", name="chk_bid_freight_non_negative"),
        CheckConstraint("origin_charges >= 0", name="chk_bid_origin_non_negative"),
        CheckConstraint(
            "destination_charges >= 0", name="chk_bid_destination_non_negative"
        ),
        CheckConstraint(
            "freight + origin_charges + destination_charges > 0",
            name="chk_bid_total_positive",
        ),
        CheckConstraint("transit_time_days > 0", name="chk_bid_transit_positive"),
        Index("idx_bids_rfq_total_price", "rfq_id", "total_price"),
        Index("idx_bids_rfq_created_at", "rfq_id", "created_at"),
        Index(
            "idx_bids_rfq_supplier_created",
            "rfq_id",
            "supplier_id",
            text("created_at DESC"),
        ),
    )
