from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.db.types import UTCDateTime
from app.domains.bookings.status import BookingStatus
from app.domains.catalog.models import Service
from app.domains.users.models import User


class Booking(TimestampMixin, Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("total_price >= 0", name="total_price_non_negative"),
        # Capacity checks and availability lookups filter on (service, slot).
        Index("ix_bookings_service_id_scheduled_at", "service_id", "scheduled_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # RESTRICT: bookings are a financial record, never silently cascade-delete them.
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="RESTRICT"))
    scheduled_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    status: Mapped[BookingStatus] = mapped_column(
        Enum(
            BookingStatus,
            native_enum=False,
            length=20,
            create_constraint=True,
            name="booking_status",
        ),
        default=BookingStatus.PENDING,
        server_default=BookingStatus.PENDING.value,
        index=True,
    )
    contact_phone: Mapped[str] = mapped_column(String(30))
    address: Mapped[str] = mapped_column(String(255))
    notes: Mapped[str | None] = mapped_column(Text, default=None)
    # Snapshot of the price at booking time: later price edits must not rewrite history.
    total_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    cancellation_reason: Mapped[str | None] = mapped_column(String(255), default=None)

    user: Mapped[User] = relationship(back_populates="bookings")
    service: Mapped[Service] = relationship(back_populates="bookings")
