from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import PageParams
from app.core.schemas import Page
from app.db.session import DbSession
from app.domains.auth.dependencies import AdminUser
from app.domains.users import service as crud
from app.domains.users.models import Role
from app.domains.users.schemas import UserOut

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=Page[UserOut])
def list_users(
    db: DbSession,
    _: AdminUser,
    paging: PageParams,
    q: Annotated[str | None, Query(max_length=100)] = None,
    role: Role | None = None,
    sort: Literal["created_at", "full_name", "email", "role"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
):
    items, total = crud.list_users(
        db, q=q, role=role, sort=sort, order=order, page=paging.page, size=paging.size
    )
    return Page.build([UserOut.model_validate(u) for u in items], total, paging.page, paging.size)
