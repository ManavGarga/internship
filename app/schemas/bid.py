import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import RFQStatus
from app.schemas.rfq import UTCDatetime


class BidCreate(BaseModel):
    supplier_name: str = Field(..., min_length=1, max_length=255)
    freight_charges: Decimal = Field(..., ge=Decimal("0"), max_digits=12, decimal_places=2)
    origin_charges: Decimal = Field(..., ge=Decimal("0"), max_digits=12, decimal_places=2)
    destination_charges: Decimal = Field(
        ..., ge=Decimal("0"), max_digits=12, decimal_places=2
    )
    transit_time_days: int = Field(..., gt=0)
    quote_validity_date: date

    @field_validator("supplier_name")
    @classmethod
    def strip_supplier_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("supplier_name cannot be blank or whitespace only.")
        return stripped

    @model_validator(mode="after")
    def validate_total_positive(self) -> "BidCreate":
        if self.freight_charges + self.origin_charges + self.destination_charges <= 0:
            raise ValueError(
                "Sum of freight_charges, origin_charges, and destination_charges must be > 0."
            )
        return self


class BidRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rfq_id: uuid.UUID
    supplier_id: uuid.UUID
    supplier_name: str
    freight: Decimal
    origin_charges: Decimal
    destination_charges: Decimal
    total_price: Decimal
    transit_time_days: int
    quote_validity_date: date
    created_at: UTCDatetime


class BidSubmitResponse(BaseModel):
    bid: BidRead
    rank: int
    updated_close_time: UTCDatetime
    extended: bool
    extension_capped: bool
    auction_status: RFQStatus
