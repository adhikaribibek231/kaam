from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from tests.conftest import login, new_client


def test_register_sets_httponly_cookies_and_hides_tokens(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "New@Test.io", "full_name": "New User", "password": "Secret123"},
    )
    assert r.status_code == 201
    assert r.json()["email"] == "new@test.io" and r.json()["role"] == "CUSTOMER"
    assert "access_token" not in r.text and "refresh_token" not in r.text  # never exposed to JS
    set_cookie = r.headers.get_list("set-cookie")
    assert len(set_cookie) == 2 and all("HttpOnly" in c and "SameSite=lax" in c for c in set_cookie)
    assert any(c.startswith("refresh_token=") and "Path=/api/v1/auth" in c for c in set_cookie)
    assert client.get("/api/v1/auth/me").json()["full_name"] == "New User"


def test_register_rejects_duplicate_and_weak_password(client):
    dup = client.post(
        "/api/v1/auth/register", json={"email": "bob@test.io", "full_name": "Bob 2", "password": "Secret123"}
    )
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "email_taken"
    weak = client.post(
        "/api/v1/auth/register", json={"email": "w@test.io", "full_name": "Weak", "password": "onlyletters"}
    )
    assert weak.status_code == 422
    assert weak.json()["error"]["details"][0]["field"] == "password"


def test_bad_credentials(client):
    r = client.post("/api/v1/auth/login", data={"username": "bob@test.io", "password": "nope"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"


def test_protected_endpoints_require_cookie(client):
    assert client.get("/api/v1/services").json()["error"]["code"] == "not_authenticated"
    client.cookies.set("access_token", "garbage")
    assert client.get("/api/v1/auth/me").json()["error"]["code"] == "invalid_token"


def test_expired_access_token(client):
    s = get_settings()
    token = jwt.encode(
        {"sub": "2", "exp": datetime.now(UTC) - timedelta(seconds=5)}, s.secret_key, algorithm=s.jwt_algorithm
    )
    client.cookies.set("access_token", token)
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401 and r.json()["error"]["code"] == "token_expired"


LOGIN_FORM = {"username": "bob@test.io", "password": "Password1"}


def test_cross_site_writes_are_blocked():
    for headers in (
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},  # a sibling subdomain is still not us
        {"Origin": "https://evil.example"},  # older browsers without Sec-Fetch-Site
    ):
        r = new_client().post("/api/v1/auth/login", data=LOGIN_FORM, headers=headers)
        assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed", headers


def test_same_origin_and_non_browser_writes_are_allowed():
    ok = (
        {"Sec-Fetch-Site": "same-origin"},
        {"Origin": "http://testserver"},  # matches the Host header
        {"Origin": "http://203.0.113.5:3000", "X-Forwarded-Host": "203.0.113.5:3000"},  # via the web proxy
        {},  # curl / scripts / Swagger-less API clients
    )
    for headers in ok:
        r = new_client().post("/api/v1/auth/login", data=LOGIN_FORM, headers=headers)
        assert r.status_code == 200, headers


def test_safe_methods_ignore_origin(client):
    assert client.get("/api/v1/health", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200


def test_refresh_rotates_token_and_old_one_is_dead(bob):
    old = bob.cookies.get("refresh_token", path="/api/v1/auth")
    r = bob.post("/api/v1/auth/refresh")
    assert r.status_code == 200 and r.json()["email"] == "bob@test.io"
    new = bob.cookies.get("refresh_token", path="/api/v1/auth")
    assert new and new != old
    assert bob.get("/api/v1/auth/me").status_code == 200

    replay = new_client()
    replay.cookies.set("refresh_token", old, path="/api/v1/auth")
    assert replay.post("/api/v1/auth/refresh").json()["error"]["code"] == "invalid_refresh"


def test_refresh_reuse_after_grace_revokes_whole_family(bob, monkeypatch):
    from app.domains.auth import service as token_crud

    stolen = bob.cookies.get("refresh_token", path="/api/v1/auth")
    bob.post("/api/v1/auth/refresh")  # legit rotation; `stolen` is now spent
    current = bob.cookies.get("refresh_token", path="/api/v1/auth")

    monkeypatch.setattr(token_crud, "REUSE_GRACE", timedelta(seconds=-1))  # pretend time has passed
    attacker = new_client()
    attacker.cookies.set("refresh_token", stolen, path="/api/v1/auth")
    assert attacker.post("/api/v1/auth/refresh").status_code == 401

    # The legitimate user's newest token was revoked too.
    victim = new_client()
    victim.cookies.set("refresh_token", current, path="/api/v1/auth")
    assert victim.post("/api/v1/auth/refresh").status_code == 401


def test_logout_revokes_refresh_token_and_clears_cookies(bob):
    refresh = bob.cookies.get("refresh_token", path="/api/v1/auth")
    r = bob.post("/api/v1/auth/logout")
    assert r.status_code == 204
    assert not bob.cookies.get("access_token")
    again = new_client()
    again.cookies.set("refresh_token", refresh, path="/api/v1/auth")
    assert again.post("/api/v1/auth/refresh").status_code == 401


def test_customer_cannot_use_admin_endpoints(bob):
    assert bob.get("/api/v1/users").status_code == 403
    assert bob.get("/api/v1/admin/bookings").status_code == 403
    assert bob.post("/api/v1/services", json={"name": "X", "category": "Y", "price": 1}).status_code == 403


def test_login_helper_gives_independent_sessions():
    a, b = login("bob@test.io", "Password1"), login("eve@test.io", "Password1")
    assert a.get("/api/v1/auth/me").json()["email"] == "bob@test.io"
    assert b.get("/api/v1/auth/me").json()["email"] == "eve@test.io"


def test_request_id_header_is_sanitised(client):
    ok = client.get("/api/v1/health", headers={"X-Request-ID": "trace-abc_123"})
    assert ok.headers["X-Request-ID"] == "trace-abc_123"
    for bad in ("x" * 200, "has space", "semi;colon", "<script>"):
        r = client.get("/api/v1/health", headers={"X-Request-ID": bad})
        assert r.headers["X-Request-ID"] != bad and len(r.headers["X-Request-ID"]) == 12


def test_api_responses_are_not_cacheable_and_nosniff(client):
    r = client.get("/api/v1/health")
    assert r.headers["Cache-Control"] == "no-store" and r.headers["X-Content-Type-Options"] == "nosniff"


def test_oversized_login_password_is_rejected_cheaply(client):
    r = client.post("/api/v1/auth/login", data={"username": "bob@test.io", "password": "a1" * 5000})
    assert r.status_code == 401


def test_spaces_are_removed_from_email_and_password(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": " sp ace@test .io ", "full_name": "Spacey Name", "password": " Secret 123 "},
    )
    assert r.status_code == 201
    assert r.json()["email"] == "space@test.io"
    assert r.json()["full_name"] == "Spacey Name"  # names keep their spaces
    for email, password in [("space@test.io", "Secret123"), (" Space @test.io", "Sec ret123\t")]:
        r = client.post("/api/v1/auth/login", data={"username": email, "password": password})
        assert r.status_code == 200, (email, password)


@pytest.mark.parametrize(
    ("password", "status"),
    [
        ("abc1234", 422),  # 7
        ("abc 12 34", 422),  # 9 typed, 7 once spaces are gone
        ("abcd1234", 201),  # 8
        ("a1" * 32, 201),  # 64
        ("a1" * 32 + "x", 422),  # 65
    ],
)
def test_password_length_limits(client, password, status):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "len@test.io", "full_name": "Length", "password": password},
    )
    assert r.status_code == status
