"""Idempotent seed: admin + demo customer + sample services. Run from the repo root:

python -m scripts.seed
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.db.session import SessionLocal
from app.domains.bookings.models import Booking
from app.domains.catalog.models import Service
from app.domains.users import service as users
from app.domains.users.models import Role

logger = logging.getLogger("seed")

SERVICES = [
    (
        "Deep Home Cleaning",
        "Cleaning",
        120,
        180,
        2,
        "Top-to-bottom clean of every room, including kitchen and bathrooms. Supplies included.",
    ),
    (
        "Standard Home Cleaning",
        "Cleaning",
        65,
        90,
        3,
        "A refreshing regular clean: dusting, vacuuming, mopping and surfaces.",
    ),
    (
        "Sofa & Carpet Shampooing",
        "Cleaning",
        85,
        120,
        2,
        "Deep steam extraction to remove stains, dust and allergens.",
    ),
    (
        "Plumbing Repair",
        "Repairs",
        75,
        60,
        2,
        "Leaks, clogs, taps and fittings fixed by a licensed plumber.",
    ),
    (
        "Electrical Inspection",
        "Repairs",
        90,
        60,
        1,
        "Safety check of wiring, switches and fuse boards with a written report.",
    ),
    (
        "AC Servicing",
        "Appliances",
        55,
        60,
        3,
        "Filter wash, gas check and performance tune-up for split and window units.",
    ),
    (
        "Washing Machine Repair",
        "Appliances",
        60,
        60,
        2,
        "Diagnosis and repair for all major brands. Parts quoted upfront.",
    ),
    (
        "Interior Painting (per room)",
        "Home Improvement",
        220,
        300,
        1,
        "Two coats of premium paint, furniture covered and cleanup included.",
    ),
    (
        "Garden Maintenance",
        "Outdoor",
        70,
        120,
        2,
        "Mowing, trimming, weeding and tidy-up of small to medium gardens.",
    ),
    (
        "Pest Control Treatment",
        "Outdoor",
        95,
        90,
        2,
        "Safe, odourless treatment against ants, cockroaches and rodents.",
    ),
    ("Legacy Lawn Aeration (paused)", "Outdoor", 80, 90, 1, "Currently unavailable."),
]


def seed() -> None:
    settings = get_settings()
    with SessionLocal() as db:
        if not users.get_by_email(db, settings.seed_admin_email):
            users.create_user(
                db,
                email=settings.seed_admin_email,
                full_name="Admin User",
                password=settings.seed_admin_password,
                role=Role.ADMIN,
            )
            logger.info("Created admin %s", settings.seed_admin_email)

        if not settings.seed_demo_data:
            logger.info("SEED_DEMO_DATA=false: skipping demo customer, services and bookings")
            db.commit()
            return

        customer = users.get_by_email(db, "customer@example.com")
        if not customer:
            customer = users.create_user(
                db, email="customer@example.com", full_name="Demo Customer", password="Customer123"
            )
            logger.info("Created demo customer customer@example.com")

        if db.scalar(select(func.count()).select_from(Service)) == 0:
            db.add_all(
                Service(
                    name=n,
                    category=c,
                    price=p,
                    duration_minutes=d,
                    capacity=cap,
                    description=desc,
                    is_active="paused" not in n,
                )
                for n, c, p, d, cap, desc in SERVICES
            )
            db.commit()
            logger.info("Created %d sample services", len(SERVICES))

        if db.scalar(select(func.count()).select_from(Booking)) == 0:
            svcs = db.scalars(select(Service).where(Service.is_active.is_(True)).limit(4)).all()
            # Whole hours at 10:00 UTC keep the demo data tidy in most timezones.
            base = datetime.now(UTC).replace(hour=10, minute=0, second=0, microsecond=0)
            demo = [
                (timedelta(days=2, hours=2), "PENDING"),
                (timedelta(days=4, hours=1), "CONFIRMED"),
                (timedelta(days=-3), "COMPLETED"),
                (timedelta(days=-6), "CANCELLED"),
            ]
            # zip: there may be fewer than four active services (admin-made catalogue).
            for svc, (delta, status) in zip(svcs, demo, strict=False):
                db.add(
                    Booking(
                        user_id=customer.id,
                        service_id=svc.id,
                        scheduled_at=base + delta,
                        status=status,
                        contact_phone="+977 9800000000",
                        address="12 Lakeside Road, Pokhara",
                        total_price=svc.price,
                        notes="Demo booking",
                    )
                )
            db.commit()
            logger.info("Created %d demo bookings", min(len(svcs), len(demo)))


if __name__ == "__main__":
    setup_logging("INFO")
    seed()
