import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.config import settings
from app.models.enums import ActivityEventType, RFQStatus, TriggerType
from app.utils.datetime_utils import ensure_utc, today_utc

UTCDatetime = Annotated[datetime, AfterValidator(ensure_utc)]


class AuctionConfigCreate(BaseModel):
    trigger_window_minutes: int = Field(
        ...,
        gt=0,
        le=settings.MAX_TRIGGER_WINDOW_MINUTES,
        description=(
            f"Trigger window X in minutes (1 to {settings.MAX_TRIGGER_WINDOW_MINUTES})."
        ),
    )
    extension_minutes: int = Field(
        ...,
        gt=0,
        le=settings.MAX_EXTENSION_MINUTES,
        description=(
            f"Extension duration Y in minutes (1 to {settings.MAX_EXTENSION_MINUTES})."
        ),
    )
    trigger_type: TriggerType


class AuctionConfigRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    trigger_window_minutes: int
    extension_minutes: int
    trigger_type: TriggerType


class RFQCreate(BaseModel):
    reference_id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=255)
    bid_start_time: UTCDatetime
    bid_close_time: UTCDatetime
    forced_close_time: UTCDatetime
    pickup_date: date
    config: AuctionConfigCreate

    @field_validator("reference_id", "name")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be blank or whitespace only.")
        return stripped

    @model_validator(mode="after")
    def validate_timeline(self) -> "RFQCreate":
        if self.bid_close_time <= self.bid_start_time:
            raise ValueError("bid_close_time must be strictly after bid_start_time.")
        if self.forced_close_time <= self.bid_close_time:
            raise ValueError("forced_close_time must be strictly after bid_close_time.")
        if self.pickup_date < today_utc():
            raise ValueError("pickup_date cannot be in the past (UTC).")
        if self.pickup_date < self.bid_start_time.date():
            raise ValueError(
                "pickup_date must be on or after the bid_start_time UTC date."
            )
        return self


class RFQRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reference_id: str
    name: str
    bid_start_time: UTCDatetime
    bid_close_time: UTCDatetime
    original_close_time: UTCDatetime
    forced_close_time: UTCDatetime
    pickup_date: date
    status: RFQStatus
    config: AuctionConfigRead


class RFQListItem(BaseModel):
    id: uuid.UUID
    reference_id: str
    name: str
    current_lowest_bid: Decimal | None = None
    bid_start_time: UTCDatetime
    bid_close_time: UTCDatetime
    forced_close_time: UTCDatetime
    pickup_date: date
    status: RFQStatus


class RFQBidsItem(BaseModel):
    id: uuid.UUID
    supplier_id: uuid.UUID
    supplier_name: str
    rank: str | None = Field(
        default=None,
        description="Leaderboard rank label (L1, L2, L3...) for the supplier's latest bid; null for superseded bids.",
    )
    rank_position: int | None = None
    is_latest: bool
    freight: Decimal
    origin_charges: Decimal
    destination_charges: Decimal
    total_price: Decimal
    transit_time_days: int
    quote_validity_date: date
    created_at: UTCDatetime


class ActivityLogItem(BaseModel):
    id: uuid.UUID
    event_type: ActivityEventType
    message: str
    old_close_time: UTCDatetime | None = None
    new_close_time: UTCDatetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: UTCDatetime


class RFQDetailRead(BaseModel):
    id: uuid.UUID
    reference_id: str
    name: str
    bid_start_time: UTCDatetime
    bid_close_time: UTCDatetime
    original_close_time: UTCDatetime
    forced_close_time: UTCDatetime
    pickup_date: date
    status: RFQStatus
    seconds_remaining: int = Field(
        ...,
        ge=0,
        description="Seconds remaining until effective close when ACTIVE; 0 otherwise.",
    )
    seconds_until_start: int = Field(
        ...,
        ge=0,
        description="Seconds until bid_start_time when UPCOMING; 0 otherwise.",
    )
    config: AuctionConfigRead
    bids: list[RFQBidsItem]
    activity_logs: list[ActivityLogItem]
