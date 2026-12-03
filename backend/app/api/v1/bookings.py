from typing import Literal

from fastapi import APIRouter, status

from app.api.deps import PageParams
from app.core import rate_limit
from app.core.schemas import Page
from app.db.session import DbSession
from app.domains.auth.dependencies import CurrentUser
from app.domains.bookings import service as crud
from app.domains.bookings.schemas import BookingCreate, BookingOut, BookingSummary, CancelRequest
from app.domains.bookings.status import BookingStatus

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.post("", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(data: BookingCreate, db: DbSession, user: CurrentUser):
    # Per account, so one customer can't flood the calendar however many IPs they use.
    rate_limit.enforce("booking-create", str(user.id), limit=20, window_seconds=600)
    return crud.create_booking(db, user, data)


@router.get("", response_model=Page[BookingOut])
def my_bookings(
    db: DbSession,
    user: CurrentUser,
    paging: PageParams,
    status: BookingStatus | None = None,
    sort: Literal["scheduled_at", "created_at", "total_price"] = "scheduled_at",
    order: Literal["asc", "desc"] = "desc",
):
    """The signed-in user's own booking history."""
    items, total = crud.list_bookings(
        db,
        user_id=user.id,
        status=status,
        service_id=None,
        date_from=None,
        date_to=None,
        q=None,
        sort=sort,
        order=order,
        page=paging.page,
        size=paging.size,
    )
    return Page.build([BookingOut.model_validate(b) for b in items], total, paging.page, paging.size)


@router.get("/summary", response_model=BookingSummary)
def my_summary(db: DbSession, user: CurrentUser):
    """Counts by status, number of upcoming visits and the next one: for the dashboard."""
    return crud.customer_summary(db, user)


# Declared after /summary so "summary" isn't parsed as a booking id.
@router.get("/{booking_id}", response_model=BookingOut)
def get_booking(booking_id: int, db: DbSession, user: CurrentUser):
    return crud.get_booking(db, booking_id, viewer=user)


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: int, db: DbSession, user: CurrentUser, body: CancelRequest | None = None):
    return crud.cancel_by_customer(db, booking_id, reason=body.reason if body else None, user=user)
