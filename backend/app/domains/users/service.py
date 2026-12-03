from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.core.schemas import contains_pattern
from app.core.security import hash_password
from app.domains.users.models import Role, User


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def create_user(
    db: Session, *, email: str, full_name: str, password: str, role: Role = Role.CUSTOMER
) -> User:
    if get_by_email(db, email):
        raise ConflictError("An account with this email already exists", code="email_taken")
    user = User(email=email.lower(), full_name=full_name, hashed_password=hash_password(password), role=role)
    db.add(user)
    db.commit()
    return user


SORTABLE = {
    "full_name": func.lower(User.full_name),
    "email": func.lower(User.email),
    "role": User.role,
    "created_at": User.created_at,
}


def list_users(
    db: Session,
    *,
    q: str | None,
    role: Role | None,
    sort: str = "created_at",
    order: str = "desc",
    page: int,
    size: int,
):
    stmt = select(User)
    if q:
        like = contains_pattern(q)
        stmt = stmt.where(
            or_(
                func.lower(User.email).like(like, escape="\\"),
                func.lower(User.full_name).like(like, escape="\\"),
            )
        )
    if role:
        stmt = stmt.where(User.role == role)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    column = SORTABLE.get(sort, User.created_at)
    column = column.asc() if order == "asc" else column.desc()
    # `id` as the last key keeps pages stable when many rows share the sort value.
    items = db.scalars(stmt.order_by(column, User.id).limit(size).offset((page - 1) * size)).all()
    return items, total
