from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.core.schemas import Money, ORMModel

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=150)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
Price = Annotated[Decimal, Field(ge=0, le=1_000_000, max_digits=10, decimal_places=2)]


class ServiceCreate(BaseModel):
    name: Name
    description: str = Field("", max_length=5000)
    category: Category
    price: Price
    duration_minutes: int = Field(60, gt=0, le=24 * 60)
    capacity: int = Field(1, gt=0, le=1000)
    is_active: bool = True


class ServiceUpdate(BaseModel):
    """PATCH semantics: only the fields that are sent get changed."""

    name: Name | None = None
    description: str | None = Field(None, max_length=5000)
    category: Category | None = None
    price: Price | None = None
    duration_minutes: int | None = Field(None, gt=0, le=24 * 60)
    capacity: int | None = Field(None, gt=0, le=1000)
    is_active: bool | None = None


class ServiceOut(ORMModel):
    id: int
    name: str
    description: str
    category: str
    price: Money
    duration_minutes: int
    capacity: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SlotAvailability(BaseModel):
    scheduled_at: datetime
    booked: int
    capacity: int
    available: int
