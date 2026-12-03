import pytest
from sqlalchemy import func, select, update

from app.db.session import SessionLocal
from app.domains.bookings.models import Booking
from app.domains.catalog.models import Service
from scripts.seed import seed


@pytest.mark.parametrize("active_services", [2, 0])
def test_seed_works_with_a_small_existing_catalogue(active_services):
    """Demo data switched on after an admin already built a catalogue smaller than four."""
    if not active_services:
        with SessionLocal() as db:
            db.execute(update(Service).values(is_active=False))
            db.commit()

    seed()
    seed()  # runs on every container start

    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Service)) == 2
        assert db.scalar(select(func.count()).select_from(Booking)) == active_services
