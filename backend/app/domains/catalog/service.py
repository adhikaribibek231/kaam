from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.schemas import contains_pattern
from app.domains.bookings.models import Booking
from app.domains.bookings.status import ACTIVE_STATUSES
from app.domains.catalog.models import Service
from app.domains.catalog.schemas import ServiceCreate, ServiceUpdate, SlotAvailability

SORTABLE = {
    "name": Service.name,
    "price": Service.price,
    "duration": Service.duration_minutes,
    "created_at": Service.created_at,
}


def get_service(db: Session, service_id: int, *, include_inactive: bool = False) -> Service:
    service = db.get(Service, service_id)
    if not service or (not service.is_active and not include_inactive):
        raise NotFoundError("Service not found")
    return service


def list_services(
    db: Session,
    *,
    q: str | None,
    category: str | None,
    min_price: float | None,
    max_price: float | None,
    include_inactive: bool,
    sort: str,
    order: str,
    page: int,
    size: int,
):
    stmt = select(Service)
    if not include_inactive:
        stmt = stmt.where(Service.is_active.is_(True))
    if q:
        like = contains_pattern(q)
        stmt = stmt.where(
            or_(
                func.lower(Service.name).like(like, escape="\\"),
                func.lower(Service.description).like(like, escape="\\"),
            )
        )
    if category:
        stmt = stmt.where(func.lower(Service.category) == category.lower())
    if min_price is not None:
        stmt = stmt.where(Service.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Service.price <= max_price)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    column = SORTABLE.get(sort, Service.created_at)
    column = column.asc() if order == "asc" else column.desc()
    items = db.scalars(stmt.order_by(column, Service.id).limit(size).offset((page - 1) * size)).all()
    return items, total


def list_categories(db: Session) -> list[str]:
    return list(
        db.scalars(
            select(Service.category).where(Service.is_active.is_(True)).distinct().order_by(Service.category)
        )
    )


def create_service(db: Session, data: ServiceCreate) -> Service:
    service = Service(**data.model_dump())
    db.add(service)
    db.commit()
    return service


def update_service(db: Session, service_id: int, data: ServiceUpdate) -> Service:
    service = get_service(db, service_id, include_inactive=True)
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is None and field != "description":
            continue
        setattr(service, field, value)
    db.commit()
    return service


def delete_service(db: Session, service_id: int) -> None:
    service = get_service(db, service_id, include_inactive=True)
    has_bookings = db.scalar(
        select(func.count()).select_from(Booking).where(Booking.service_id == service_id)
    )
    if has_bookings:
        raise ConflictError(
            "This service has bookings and can't be deleted. Deactivate it instead.",
            code="service_has_bookings",
        )
    db.delete(service)
    db.commit()


def availability(db: Session, service_id: int, start: datetime, end: datetime) -> list[SlotAvailability]:
    """Booked/remaining capacity for every slot in [start, end) that has bookings."""
    service = get_service(db, service_id)
    rows = db.execute(
        select(Booking.scheduled_at, func.count())
        .where(
            Booking.service_id == service_id,
            Booking.status.in_(ACTIVE_STATUSES),
            Booking.scheduled_at >= start,
            Booking.scheduled_at < end,
        )
        .group_by(Booking.scheduled_at)
    ).all()
    return [
        SlotAvailability(
            scheduled_at=slot,
            booked=n,
            capacity=service.capacity,
            available=max(0, service.capacity - n),
        )
        for slot, n in rows
    ]
