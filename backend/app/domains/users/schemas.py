from datetime import datetime

from pydantic import EmailStr

from app.core.schemas import ORMModel
from app.domains.users.models import Role


class UserOut(ORMModel):
    id: int
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime
