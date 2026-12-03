import pytest

from app.core.config import get_settings
from tests.conftest import booking_payload, slot

LOGIN = "/api/v1/auth/login"


@pytest.fixture
def limits_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)


def _login(client, email, password="wrong-password", **headers):
    return client.post(LOGIN, data={"username": email, "password": password}, headers=headers)


def test_login_is_throttled_per_account(client, limits_on):
    codes = [_login(client, "bob@test.io").status_code for _ in range(9)]
    assert codes[:8] == [401] * 8
    blocked = _login(client, "bob@test.io", password="Password1")  # even the right password
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert int(blocked.headers["Retry-After"]) > 0
    # A different account is unaffected.
    assert _login(client, "eve@test.io", password="Password1").status_code == 200


def test_login_email_limit_ignores_case_and_whitespace(client, limits_on):
    # Eight attempts spread over four spellings of one address use up a single budget...
    for variant in ("bob@test.io", "BOB@test.io", " bob@test.io", "Bob@Test.io"):
        for _ in range(2):
            assert _login(client, variant).status_code == 401
    # ...so a ninth, in any spelling, is blocked.
    assert _login(client, "bOb@test.IO").status_code == 429


def test_login_is_throttled_per_ip(client, limits_on):
    codes = [_login(client, f"nobody{i}@test.io").status_code for i in range(21)]
    assert codes[:20] == [401] * 20 and codes[20] == 429


def test_forged_forwarded_for_is_ignored_when_no_proxy_is_trusted(client, limits_on):
    # Rotating a fake X-Forwarded-For must not buy a fresh per-IP budget.
    codes = [
        _login(client, f"nobody{i}@test.io", **{"X-Forwarded-For": f"9.9.9.{i}"}).status_code
        for i in range(21)
    ]
    assert codes[20] == 429


def test_trusted_proxy_uses_rightmost_entry_not_client_supplied_one(client, limits_on, monkeypatch):
    monkeypatch.setattr(get_settings(), "trusted_proxy_hops", 1)
    # The attacker prepends fake addresses; the proxy appends the real one (5.5.5.5) on the right.
    codes = [
        _login(client, f"nobody{i}@test.io", **{"X-Forwarded-For": f"9.9.9.{i}, 5.5.5.5"}).status_code
        for i in range(21)
    ]
    assert codes[20] == 429
    # A genuinely different client (different rightmost entry) still gets through.
    assert _login(client, "other@test.io", **{"X-Forwarded-For": "6.6.6.6"}).status_code == 401


def test_register_is_throttled(client, limits_on):
    def register(i):
        return client.post(
            "/api/v1/auth/register",
            json={"email": f"new{i}@test.io", "full_name": "New Person", "password": "Password1"},
        )

    assert [register(i).status_code for i in range(10)] == [201] * 10
    assert register(10).status_code == 429


def test_booking_creation_is_throttled_per_user(bob, eve, limits_on):
    # Each attempt counts, successful or not (a past slot fails validation with 422/400-class errors).
    for i in range(20):
        bob.post(
            "/api/v1/bookings", json=booking_payload(1, scheduled_at=slot(days=1 + i % 3, hour=9 + i % 8))
        )
    assert bob.post("/api/v1/bookings", json=booking_payload(1, scheduled_at=slot(days=9))).status_code == 429
    # Other customers have their own budget.
    assert eve.post("/api/v1/bookings", json=booking_payload(1, scheduled_at=slot(days=9))).status_code == 201


def test_disabled_limiter_never_blocks(client):
    assert all(_login(client, "bob@test.io").status_code == 401 for _ in range(30))


def test_booking_horizon_is_enforced(bob):
    r = bob.post("/api/v1/bookings", json=booking_payload(1, scheduled_at=slot(days=400)))
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_slot"


def test_ip_normalisation():
    from app.core.rate_limit import _normalize_ip

    assert _normalize_ip("203.0.113.7") == "203.0.113.7"
    assert _normalize_ip("::ffff:203.0.113.7") == "203.0.113.7"
    # Two addresses in one /64 are the same client; a different /64 is not.
    assert _normalize_ip("2001:db8:1:2::1") == _normalize_ip("2001:db8:1:2:ffff::9") == "2001:db8:1:2::/64"
    assert _normalize_ip("2001:db8:1:3::1") != _normalize_ip("2001:db8:1:2::1")
    assert _normalize_ip("not-an-ip" * 20) == ("not-an-ip" * 20)[:64]


def test_spaced_email_variants_share_the_login_limit(client, limits_on):
    codes = [
        client.post(
            "/api/v1/auth/login",
            data={"username": "bob" + " " * i + "@test.io", "password": "wrong-pass1"},
        ).status_code
        for i in range(9)
    ]
    assert codes == [401] * 8 + [429]
