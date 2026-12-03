from datetime import UTC, datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    Field,
    StringConstraints,
    computed_field,
    field_validator,
)

from app.core.schemas import Money, ORMModel
from app.domains.bookings.status import CUSTOMER_CANCELLABLE, BookingStatus, next_statuses
from app.domains.catalog.schemas import ServiceOut
from app.domains.users.schemas import UserOut


class BookingCreate(BaseModel):
    service_id: int
    scheduled_at: datetime
    contact_phone: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=7,
            max_length=30,
            pattern=r"^[0-9+()\-\s]+$",
        ),
    ]
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=255)]
    notes: str | None = Field(None, max_length=2000)

    @field_validator("scheduled_at")
    @classmethod
    def require_tz_and_align(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("scheduled_at must include a timezone offset (e.g. 2026-01-01T10:00:00Z)")
        v = v.astimezone(UTC)
        # Slots start on a 15-minute grid. Capacity is tracked per exact slot.
        if v.minute % 15 or v.second or v.microsecond:
            raise ValueError("scheduled_at must be on a 15-minute boundary")
        return v


class BookingStatusUpdate(BaseModel):
    status: BookingStatus
    reason: str | None = Field(None, max_length=255)


class CancelRequest(BaseModel):
    reason: str | None = Field(None, max_length=255)


class BookingOut(ORMModel):
    id: int
    status: BookingStatus
    scheduled_at: datetime
    contact_phone: str
    address: str
    notes: str | None
    total_price: Money
    cancellation_reason: str | None
    created_at: datetime
    updated_at: datetime
    service: ServiceOut
    user: UserOut

    @computed_field  # type: ignore[prop-decorator]
    @property
    def allowed_transitions(self) -> list[BookingStatus]:
        """What an admin may move this booking to next."""
        return next_statuses(self.status)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def can_cancel(self) -> bool:
        """Whether the owning customer may still cancel."""
        return self.status in CUSTOMER_CANCELLABLE and self.scheduled_at > datetime.now(UTC)


class DashboardStats(BaseModel):
    total_bookings: int
    by_status: dict[BookingStatus, int]
    total_customers: int
    active_services: int
    revenue: Money
    upcoming_bookings: int


class BookingSummary(BaseModel):
    """Counts for the signed-in customer's dashboard (computed in SQL, not by paging)."""

    by_status: dict[BookingStatus, int]
    upcoming: int
    next: BookingOut | None
