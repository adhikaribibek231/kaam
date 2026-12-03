from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status

from app.api.deps import PageParams
from app.core.exceptions import AppError
from app.core.schemas import Page
from app.db.session import DbSession
from app.domains.auth.dependencies import AdminUser, CurrentUser
from app.domains.catalog import service as crud
from app.domains.catalog.schemas import (
    ServiceCreate,
    ServiceOut,
    ServiceUpdate,
    SlotAvailability,
)
from app.domains.users.models import Role

router = APIRouter(prefix="/services", tags=["Services"])


@router.get("", response_model=Page[ServiceOut])
def list_services(
    db: DbSession,
    user: CurrentUser,
    paging: PageParams,
    q: Annotated[str | None, Query(max_length=100, description="Search name/description")] = None,
    category: str | None = None,
    min_price: Annotated[float | None, Query(ge=0)] = None,
    max_price: Annotated[float | None, Query(ge=0)] = None,
    include_inactive: Annotated[bool, Query(description="Admins only")] = False,
    sort: Literal["name", "price", "duration", "created_at"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
):
    items, total = crud.list_services(
        db,
        q=q,
        category=category,
        min_price=min_price,
        max_price=max_price,
        include_inactive=include_inactive and user.role == Role.ADMIN,
        sort=sort,
        order=order,
        page=paging.page,
        size=paging.size,
    )
    return Page.build([ServiceOut.model_validate(s) for s in items], total, paging.page, paging.size)


@router.get("/categories", response_model=list[str])
def categories(db: DbSession, _: CurrentUser):
    return crud.list_categories(db)


@router.get("/{service_id}", response_model=ServiceOut)
def get_service(service_id: int, db: DbSession, user: CurrentUser):
    return crud.get_service(db, service_id, include_inactive=user.role == Role.ADMIN)


@router.get("/{service_id}/availability", response_model=list[SlotAvailability])
def availability(service_id: int, db: DbSession, _: CurrentUser, start: datetime, end: datetime):
    """Slots in [start, end) that already have bookings. Slots not listed are fully open."""
    if start.tzinfo is None or end.tzinfo is None:
        raise AppError("start and end need a timezone offset", code="validation_error")
    if end <= start or (end - start).days > 31:
        raise AppError("end must be after start, within 31 days", code="validation_error")
    return crud.availability(db, service_id, start, end)


@router.post("", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
def create_service(data: ServiceCreate, db: DbSession, _: AdminUser):
    return crud.create_service(db, data)


@router.patch("/{service_id}", response_model=ServiceOut)
def update_service(service_id: int, data: ServiceUpdate, db: DbSession, _: AdminUser):
    return crud.update_service(db, service_id, data)


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(service_id: int, db: DbSession, _: AdminUser):
    crud.delete_service(db, service_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
