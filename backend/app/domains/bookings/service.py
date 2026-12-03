from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.core.schemas import contains_pattern
from app.domains.bookings.models import Booking
from app.domains.bookings.schemas import BookingCreate, BookingSummary, DashboardStats
from app.domains.bookings.status import (
    ACTIVE_STATUSES,
    CUSTOMER_CANCELLABLE,
    BookingStatus,
    can_transition,
)
from app.domains.catalog.models import Service
from app.domains.users.models import Role, User

SORTABLE = {
    "scheduled_at": Booking.scheduled_at,
    "created_at": Booking.created_at,
    "total_price": Booking.total_price,
    "status": Booking.status,
}


def _with_relations(stmt):
    # One query (JOINs) instead of 1 + 2N lazy loads when serializing a list.
    return stmt.options(joinedload(Booking.service), joinedload(Booking.user))


def get_booking(db: Session, booking_id: int, *, viewer: User) -> Booking:
    booking = db.scalar(_with_relations(select(Booking).where(Booking.id == booking_id)))
    # Customers get a 404 (not 403) for other people's bookings: don't leak existence.
    if not booking or (viewer.role != Role.ADMIN and booking.user_id != viewer.id):
        raise NotFoundError("Booking not found")
    return booking


def create_booking(db: Session, user: User, data: BookingCreate) -> Booking:
    settings = get_settings()
    now = datetime.now(UTC)
    if data.scheduled_at < now + timedelta(minutes=settings.min_booking_lead_minutes):
        raise AppError(
            f"Bookings must be made at least {settings.min_booking_lead_minutes} minutes in advance",
            code="invalid_slot",
        )

    if data.scheduled_at > now + timedelta(days=settings.max_booking_horizon_days):
        raise AppError(
            f"Bookings can be made at most {settings.max_booking_horizon_days} days ahead",
            code="invalid_slot",
        )

    # --- Concurrency control -------------------------------------------------
    # Two customers racing for the last seat in a slot must not both succeed.
    # Locking the service row makes the count-then-insert below run one booking at a
    # time per service: a concurrent request waits here until we commit, then sees our
    # booking when it counts.
    service = db.scalar(
        select(Service)
        .where(Service.id == data.service_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if service is None:
        db.rollback()
        raise NotFoundError("Service not found")
    if not service.is_active:
        db.rollback()
        raise ConflictError("This service is currently unavailable", code="service_inactive")

    active = (
        Booking.service_id == service.id,
        Booking.scheduled_at == data.scheduled_at,
        Booking.status.in_(ACTIVE_STATUSES),
    )
    if db.scalar(select(func.count()).select_from(Booking).where(*active, Booking.user_id == user.id)):
        db.rollback()
        raise ConflictError(
            "You already have a booking for this service at that time",
            code="duplicate_booking",
        )
    if (db.scalar(select(func.count()).select_from(Booking).where(*active)) or 0) >= service.capacity:
        db.rollback()
        raise ConflictError("That time slot is fully booked, please choose another", code="slot_full")

    booking = Booking(
        user_id=user.id,
        service_id=service.id,
        scheduled_at=data.scheduled_at,
        contact_phone=data.contact_phone,
        address=data.address,
        notes=data.notes,
        total_price=service.price,
    )
    db.add(booking)
    db.commit()
    return get_booking(db, booking.id, viewer=user)


def list_bookings(
    db: Session,
    *,
    user_id: int | None,
    status: BookingStatus | None,
    service_id: int | None,
    date_from: datetime | None,
    date_to: datetime | None,
    q: str | None,
    sort: str,
    order: str,
    page: int,
    size: int,
):
    stmt = select(Booking)
    if user_id is not None:
        stmt = stmt.where(Booking.user_id == user_id)
    if status:
        stmt = stmt.where(Booking.status == status)
    if service_id:
        stmt = stmt.where(Booking.service_id == service_id)
    if date_from:
        stmt = stmt.where(Booking.scheduled_at >= date_from)
    if date_to:
        stmt = stmt.where(Booking.scheduled_at < date_to)
    if q:
        like = contains_pattern(q)
        stmt = (
            stmt.join(Booking.user)
            .join(Booking.service)
            .where(
                or_(
                    func.lower(User.email).like(like, escape="\\"),
                    func.lower(User.full_name).like(like, escape="\\"),
                    func.lower(Service.name).like(like, escape="\\"),
                )
            )
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    column = SORTABLE.get(sort, Booking.scheduled_at)
    column = column.asc() if order == "asc" else column.desc()
    stmt = _with_relations(stmt).order_by(column, Booking.id.desc()).limit(size).offset((page - 1) * size)
    return list(db.scalars(stmt).unique()), total


def transition(
    db: Session,
    booking_id: int,
    target: BookingStatus,
    *,
    reason: str | None,
    viewer: User,
) -> Booking:
    booking = get_booking(db, booking_id, viewer=viewer)
    current = booking.status
    if not can_transition(current, target):
        raise ConflictError(
            f"A {current.value} booking cannot be moved to {target.value}",
            code="invalid_transition",
        )
    # Compare-and-set: only update if nobody changed the status since we read it.
    values = {"status": target}
    if target == BookingStatus.CANCELLED:
        values["cancellation_reason"] = reason
    result = db.execute(
        update(Booking).where(Booking.id == booking_id, Booking.status == current).values(**values)
    )
    if result.rowcount == 0:
        db.rollback()
        raise ConflictError(
            "This booking was just updated by someone else, please refresh",
            code="stale_status",
        )
    db.commit()
    return get_booking(db, booking_id, viewer=viewer)


def cancel_by_customer(db: Session, booking_id: int, *, reason: str | None, user: User) -> Booking:
    booking = get_booking(db, booking_id, viewer=user)
    if booking.user_id != user.id:  # admins use the status endpoint
        raise NotFoundError("Booking not found")
    if booking.status not in CUSTOMER_CANCELLABLE:
        raise ConflictError(
            f"A {booking.status.value} booking can no longer be cancelled",
            code="not_cancellable",
        )
    if booking.scheduled_at <= datetime.now(UTC):
        raise ConflictError("This booking has already started", code="not_cancellable")
    return transition(db, booking_id, BookingStatus.CANCELLED, reason=reason, viewer=user)


def dashboard_stats(db: Session) -> DashboardStats:
    by_status = {s: 0 for s in BookingStatus}
    for status, n in db.execute(select(Booking.status, func.count()).group_by(Booking.status)):
        by_status[status] = n
    revenue = db.scalar(
        select(func.coalesce(func.sum(Booking.total_price), 0)).where(
            Booking.status == BookingStatus.COMPLETED
        )
    )
    upcoming = db.scalar(
        select(func.count())
        .select_from(Booking)
        .where(
            Booking.status.in_(ACTIVE_STATUSES),
            Booking.scheduled_at > datetime.now(UTC),
        )
    )
    return DashboardStats(
        total_bookings=sum(by_status.values()),
        by_status=by_status,
        total_customers=db.scalar(select(func.count()).select_from(User).where(User.role == Role.CUSTOMER))
        or 0,
        active_services=db.scalar(
            select(func.count()).select_from(Service).where(Service.is_active.is_(True))
        )
        or 0,
        revenue=revenue or 0,
        upcoming_bookings=upcoming or 0,
    )


def customer_summary(db: Session, user: User) -> BookingSummary:
    by_status = {s: 0 for s in BookingStatus}
    rows = db.execute(
        select(Booking.status, func.count()).where(Booking.user_id == user.id).group_by(Booking.status)
    )
    for status, n in rows:
        by_status[status] = n
    future_active = (
        Booking.user_id == user.id,
        Booking.status.in_(ACTIVE_STATUSES),
        Booking.scheduled_at > datetime.now(UTC),
    )
    upcoming = db.scalar(select(func.count()).select_from(Booking).where(*future_active)) or 0
    next_booking = db.scalar(
        _with_relations(select(Booking).where(*future_active))
        .order_by(Booking.scheduled_at, Booking.id)
        .limit(1)
    )
    return BookingSummary(by_status=by_status, upcoming=upcoming, next=next_booking)
