import threading
import time
from datetime import UTC, datetime, timedelta

from app.db.session import SessionLocal
from app.domains.bookings.schemas import BookingCreate
from app.domains.bookings.status import ALLOWED_TRANSITIONS, can_transition
from app.domains.bookings.status import BookingStatus as S
from app.domains.users.models import User
from tests.conftest import booking_payload, slot


def test_transition_rules():
    assert can_transition(S.PENDING, S.CONFIRMED)
    assert can_transition(S.CONFIRMED, S.IN_PROGRESS)
    assert not can_transition(S.PENDING, S.COMPLETED)
    assert not can_transition(S.COMPLETED, S.PENDING)
    assert ALLOWED_TRANSITIONS[S.CANCELLED] == frozenset()


def test_create_and_list_own_bookings(client, bob, eve):
    r = bob.post("/api/v1/bookings", json=booking_payload())
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "PENDING" and body["total_price"] == 50 and body["can_cancel"] is True
    assert bob.get("/api/v1/bookings").json()["total"] == 1
    assert eve.get("/api/v1/bookings").json()["total"] == 0


def test_cannot_see_or_cancel_someone_elses_booking(client, bob, eve, admin):
    bid = bob.post("/api/v1/bookings", json=booking_payload()).json()["id"]
    assert eve.get(f"/api/v1/bookings/{bid}").status_code == 404
    assert eve.post(f"/api/v1/bookings/{bid}/cancel").status_code == 404
    assert admin.get(f"/api/v1/bookings/{bid}").status_code == 200


def test_past_and_misaligned_slots_rejected(client, bob):
    past = booking_payload(scheduled_at=slot(days=-1))
    assert bob.post("/api/v1/bookings", json=past).json()["error"]["code"] == "invalid_slot"
    odd = booking_payload(scheduled_at=(datetime.now(UTC) + timedelta(days=2)).replace(minute=7).isoformat())
    assert bob.post("/api/v1/bookings", json=odd).status_code == 422


def test_capacity_enforced_per_slot(client, bob, eve):
    assert bob.post("/api/v1/bookings", json=booking_payload(1)).status_code == 201
    full = eve.post("/api/v1/bookings", json=booking_payload(1))
    assert full.status_code == 409 and full.json()["error"]["code"] == "slot_full"
    # A different slot is fine.
    other = booking_payload(1, scheduled_at=slot(hour=14))
    assert eve.post("/api/v1/bookings", json=other).status_code == 201
    # Capacity-2 service takes two customers, but not the same customer twice.
    assert bob.post("/api/v1/bookings", json=booking_payload(2)).status_code == 201
    dup = bob.post("/api/v1/bookings", json=booking_payload(2))
    assert dup.json()["error"]["code"] == "duplicate_booking"


def test_cancel_frees_the_slot(client, bob, eve):
    bid = bob.post("/api/v1/bookings", json=booking_payload()).json()["id"]
    cancelled = bob.post(f"/api/v1/bookings/{bid}/cancel", json={"reason": "Plans changed"})
    assert (
        cancelled.json()["status"] == "CANCELLED"
        and cancelled.json()["cancellation_reason"] == "Plans changed"
    )
    assert eve.post("/api/v1/bookings", json=booking_payload()).status_code == 201
    again = bob.post(f"/api/v1/bookings/{bid}/cancel")
    assert again.status_code == 409 and again.json()["error"]["code"] == "not_cancellable"


def test_admin_status_workflow(client, bob, admin):
    bid = bob.post("/api/v1/bookings", json=booking_payload()).json()["id"]
    url = f"/api/v1/admin/bookings/{bid}/status"

    skip = admin.patch(url, json={"status": "COMPLETED"})
    assert skip.status_code == 409 and skip.json()["error"]["code"] == "invalid_transition"

    for nxt in ("CONFIRMED", "IN_PROGRESS", "COMPLETED"):
        r = admin.patch(url, json={"status": nxt})
        assert r.status_code == 200 and r.json()["status"] == nxt
    assert r.json()["allowed_transitions"] == []
    assert admin.patch(url, json={"status": "PENDING"}).status_code == 409
    # Customers cannot change status themselves.
    assert bob.patch(url, json={"status": "CANCELLED"}).status_code == 403


def test_admin_filters_and_stats(client, bob, eve, admin):
    bob.post("/api/v1/bookings", json=booking_payload(1))
    b2 = eve.post("/api/v1/bookings", json=booking_payload(2)).json()["id"]
    admin.patch(f"/api/v1/admin/bookings/{b2}/status", json={"status": "CONFIRMED"})

    assert admin.get("/api/v1/admin/bookings").json()["total"] == 2
    r = admin.get("/api/v1/admin/bookings", params={"status": "CONFIRMED"})
    assert [b["id"] for b in r.json()["items"]] == [b2]
    day = datetime.now(UTC) + timedelta(days=2)
    r = admin.get(
        "/api/v1/admin/bookings",
        params={
            "date_from": (day - timedelta(days=1)).isoformat(),
            "date_to": (day + timedelta(days=1)).isoformat(),
        },
    )
    assert r.json()["total"] == 2
    assert admin.get("/api/v1/admin/bookings", params={"q": "eve"}).json()["total"] == 1

    stats = admin.get("/api/v1/admin/stats").json()
    assert (
        stats["total_bookings"] == 2
        and stats["by_status"]["CONFIRMED"] == 1
        and stats["total_customers"] == 2
    )


def test_availability_endpoint(client, bob):
    bob.post("/api/v1/bookings", json=booking_payload(1))
    start = datetime.now(UTC)
    r = bob.get(
        "/api/v1/services/1/availability",
        params={
            "start": start.isoformat(),
            "end": (start + timedelta(days=5)).isoformat(),
        },
    )
    assert r.status_code == 200
    assert r.json()[0]["available"] == 0 and r.json()[0]["capacity"] == 1


def test_concurrent_requests_cannot_overbook(fresh_db, monkeypatch):
    """10 customers fight for the single seat in one slot: exactly one may win."""
    from app.core.exceptions import ConflictError
    from app.domains.bookings import service as crud
    from app.domains.bookings.models import Booking

    # The gap between "is there room?" and "insert" is microseconds wide, so without help the
    # threads rarely collide and even a broken implementation would pass. Stretch the gap:
    # with no row lock all ten reach the insert and overbook; with the lock the rest wait.
    original_init = Booking.__init__

    def slow_init(self, *args, **kwargs):
        time.sleep(0.05)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(Booking, "__init__", slow_init)

    with SessionLocal() as db:
        users = db.query(User).filter(User.email.in_(["bob@test.io", "eve@test.io"])).all()
    payload = BookingCreate(**booking_payload(1))
    results: list[str] = []
    barrier = threading.Barrier(10)

    def attempt(i: int):
        barrier.wait()
        with SessionLocal() as db:
            try:
                crud.create_booking(db, users[i % 2], payload.model_copy())
                results.append("ok")
            except ConflictError as e:
                results.append(e.code)

    threads = [threading.Thread(target=attempt, args=(i,)) for i in range(10)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert results.count("ok") == 1, results
    assert len(results) == 10
