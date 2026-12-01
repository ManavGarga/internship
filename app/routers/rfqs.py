import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.enums import RFQStatus
from app.schemas.bid import BidCreate, BidSubmitResponse
from app.schemas.error import ErrorResponse
from app.schemas.rfq import RFQCreate, RFQDetailRead, RFQListItem, RFQRead
from app.services.auction_service import place_bid
from app.services.rfq_service import create_rfq, get_rfq_detail, list_rfqs

router = APIRouter(prefix="/rfqs", tags=["RFQs"])


@router.post(
    "",
    response_model=RFQRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
def create_rfq_endpoint(
    payload: RFQCreate,
    db: Session = Depends(get_db),
) -> RFQRead:
    """Create an RFQ along with its auction extension configuration."""
    return create_rfq(db, payload)


@router.get(
    "",
    response_model=list[RFQListItem],
    responses={422: {"model": ErrorResponse}},
)
def list_rfqs_endpoint(
    rfq_status: RFQStatus | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[RFQListItem]:
    """List RFQs with live status and current lowest bid."""
    return list_rfqs(db, status=rfq_status, skip=skip, limit=limit)


@router.get(
    "/{rfq_id}",
    response_model=RFQDetailRead,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
def get_rfq_detail_endpoint(
    rfq_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RFQDetailRead:
    """Return full RFQ details, ranked bids, activity logs, live status, and countdown."""
    return get_rfq_detail(db, rfq_id=rfq_id)


@router.post(
    "/{rfq_id}/bids",
    response_model=BidSubmitResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
def submit_bid_endpoint(
    rfq_id: uuid.UUID,
    payload: BidCreate,
    db: Session = Depends(get_db),
) -> BidSubmitResponse:
    """Submit a supplier bid inside a locked, transactional auction step."""
    return place_bid(db=db, rfq_id=rfq_id, payload=payload)
