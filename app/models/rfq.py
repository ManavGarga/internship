import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import RFQStatus, TriggerType

if TYPE_CHECKING:
    from app.models.activity_log import ActivityLog
    from app.models.bid import Bid


class RFQ(Base):
    __tablename__ = "rfqs"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    reference_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    bid_start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    bid_close_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    original_close_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    forced_close_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    pickup_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[RFQStatus] = mapped_column(
        SAEnum(RFQStatus, name="rfq_status"),
        nullable=False,
        default=RFQStatus.UPCOMING,
        server_default=text("'UPCOMING'"),
    )

    config: Mapped["AuctionConfig"] = relationship(
        back_populates="rfq",
        uselist=False,
        cascade="all, delete-orphan",
    )
    bids: Mapped[list["Bid"]] = relationship(
        back_populates="rfq",
        cascade="all, delete-orphan",
    )
    activity_logs: Mapped[list["ActivityLog"]] = relationship(
        back_populates="rfq",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint(
            "original_close_time > bid_start_time",
            name="chk_rfq_start_before_orig_close",
        ),
        CheckConstraint(
            "bid_close_time >= original_close_time",
            name="chk_rfq_close_not_shrunk",
        ),
        CheckConstraint(
            "forced_close_time > original_close_time",
            name="chk_rfq_forced_gt_orig_close",
        ),
        CheckConstraint(
            "forced_close_time >= bid_close_time",
            name="chk_rfq_forced_gte_close",
        ),
    )


class AuctionConfig(Base):
    __tablename__ = "auction_configs"

    rfq_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rfqs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    trigger_window_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    extension_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    trigger_type: Mapped[TriggerType] = mapped_column(
        SAEnum(TriggerType, name="trigger_type_enum"),
        nullable=False,
    )

    rfq: Mapped["RFQ"] = relationship(back_populates="config")

    __table_args__ = (
        CheckConstraint(
            "trigger_window_minutes >= 0",
            name="chk_config_trigger_window_non_negative",
        ),
        CheckConstraint(
            "extension_minutes >= 0",
            name="chk_config_extension_non_negative",
        ),
    )
