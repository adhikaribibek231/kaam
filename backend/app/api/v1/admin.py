from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import PageParams
from app.core.schemas import Page
from app.db.session import DbSession
from app.domains.auth.dependencies import AdminUser, require_admin
from app.domains.bookings import service as crud
from app.domains.bookings.schemas import BookingOut, BookingStatusUpdate, DashboardStats
from app.domains.bookings.status import BookingStatus

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


@router.get("/stats", response_model=DashboardStats)
def stats(db: DbSession):
    return crud.dashboard_stats(db)


@router.get("/bookings", response_model=Page[BookingOut])
def all_bookings(
    db: DbSession,
    paging: PageParams,
    status: BookingStatus | None = None,
    service_id: int | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    sort: Literal["scheduled_at", "created_at", "total_price", "status"] = "scheduled_at",
    order: Literal["asc", "desc"] = "desc",
):
    items, total = crud.list_bookings(
        db,
        user_id=None,
        status=status,
        service_id=service_id,
        date_from=date_from,
        date_to=date_to,
        q=q,
        sort=sort,
        order=order,
        page=paging.page,
        size=paging.size,
    )
    return Page.build([BookingOut.model_validate(b) for b in items], total, paging.page, paging.size)


@router.patch("/bookings/{booking_id}/status", response_model=BookingOut)
def update_status(booking_id: int, body: BookingStatusUpdate, db: DbSession, admin: AdminUser):
    return crud.transition(db, booking_id, body.status, reason=body.reason, viewer=admin)
