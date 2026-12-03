import os
from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

# Tests run against a real PostgreSQL (the same engine as production), in their own
# `*_test` database so a dev database is never touched. Start one with the command in the README.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://kaam:kaam@localhost:5432/kaam_test"
)
_url = make_url(TEST_DATABASE_URL)
assert _url.database and _url.database.endswith("test"), "refusing to run tests on a non-test database"


def _create_database_if_missing() -> None:
    admin = create_engine(_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(text("select 1 from pg_database where datname = :n"), {"n": _url.database})
        if not exists:
            conn.execute(text(f'create database "{_url.database}"'))
    admin.dispose()


_create_database_if_missing()

# Must be set before the app is imported.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["SECRET_KEY"] = "test-secret-key-0123456789-0123456789"
# Most tests hammer login/booking endpoints; the rate-limit tests switch this on themselves.
os.environ["RATE_LIMIT_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.domains.catalog.models import Service
from app.domains.users.models import Role, User
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def fresh_db(schema):
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    with SessionLocal() as db:
        db.add(
            User(
                email="admin@test.io",
                full_name="Admin",
                hashed_password=hash_password("Admin1234"),
                role=Role.ADMIN,
            )
        )
        db.add(
            User(
                email="bob@test.io",
                full_name="Bob",
                hashed_password=hash_password("Password1"),
            )
        )
        db.add(
            User(
                email="eve@test.io",
                full_name="Eve",
                hashed_password=hash_password("Password1"),
            )
        )
        db.add(
            Service(
                name="Cleaning",
                category="Home",
                price=50,
                duration_minutes=60,
                capacity=1,
            )
        )
        db.add(
            Service(
                name="Gym Class",
                category="Fitness",
                price=10,
                duration_minutes=60,
                capacity=2,
            )
        )
        db.commit()
    yield


def new_client() -> TestClient:
    """A fresh client with its own cookie jar (like a browser tab on our own site)."""
    return TestClient(app)


def login(email: str, password: str) -> TestClient:
    c = new_client()
    r = c.post("/api/v1/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return c


@pytest.fixture
def client():
    """Anonymous visitor."""
    return new_client()


@pytest.fixture
def admin():
    return login("admin@test.io", "Admin1234")


@pytest.fixture
def bob():
    return login("bob@test.io", "Password1")


@pytest.fixture
def eve():
    return login("eve@test.io", "Password1")


def slot(days: int = 2, hour: int = 10) -> str:
    t = (datetime.now(UTC) + timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0)
    return t.isoformat().replace("+00:00", "Z")


def booking_payload(service_id: int = 1, **kw) -> dict:
    return {
        "service_id": service_id,
        "scheduled_at": slot(),
        "contact_phone": "+977 9800000000",
        "address": "Baneshwor, Kathmandu",
        **kw,
    }
