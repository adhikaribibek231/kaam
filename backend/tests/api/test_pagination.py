from tests.conftest import booking_payload, slot


def _names(r):
    return [u["full_name"] for u in r.json()["items"]]


def test_users_sorting(admin):
    assert _names(admin.get("/api/v1/users", params={"sort": "full_name", "order": "asc"})) == [
        "Admin",
        "Bob",
        "Eve",
    ]
    assert _names(admin.get("/api/v1/users", params={"sort": "full_name", "order": "desc"})) == [
        "Eve",
        "Bob",
        "Admin",
    ]
    assert _names(admin.get("/api/v1/users", params={"sort": "email", "order": "asc"}))[0] == "Admin"
    # Role sort groups admins together; ties fall back to id so the order is deterministic.
    by_role = admin.get("/api/v1/users", params={"sort": "role", "order": "asc"}).json()["items"]
    assert [u["role"] for u in by_role] == ["ADMIN", "CUSTOMER", "CUSTOMER"]
    assert [u["id"] for u in by_role[1:]] == sorted(u["id"] for u in by_role[1:])


def test_users_sort_rejects_unknown_column(admin):
    r = admin.get("/api/v1/users", params={"sort": "hashed_password"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_page_metadata_and_out_of_range(admin):
    r = admin.get("/api/v1/users", params={"size": 2, "page": 2, "sort": "full_name", "order": "asc"}).json()
    assert (r["total"], r["pages"], r["page"], r["size"]) == (3, 2, 2, 2)
    assert [u["full_name"] for u in r["items"]] == ["Eve"]
    # Past the last page: empty items but honest totals, not an error.
    beyond = admin.get("/api/v1/users", params={"size": 2, "page": 9}).json()
    assert beyond["items"] == [] and beyond["total"] == 3 and beyond["pages"] == 2


def test_invalid_paging_params_rejected(admin):
    assert admin.get("/api/v1/users", params={"page": 0}).status_code == 422
    assert admin.get("/api/v1/users", params={"size": 0}).status_code == 422
    assert admin.get("/api/v1/users", params={"size": 101}).status_code == 422


def test_booking_pages_do_not_overlap_or_skip(bob):
    for hour in (9, 11, 13, 15, 17):
        assert (
            bob.post("/api/v1/bookings", json=booking_payload(1, scheduled_at=slot(hour=hour))).status_code
            == 201
        )
    seen: list[int] = []
    for page in (1, 2, 3):
        body = bob.get(
            "/api/v1/bookings", params={"size": 2, "page": page, "sort": "scheduled_at", "order": "asc"}
        ).json()
        assert body["total"] == 5 and body["pages"] == 3
        seen += [b["id"] for b in body["items"]]
    assert len(seen) == 5 and len(set(seen)) == 5  # every booking exactly once


def test_customer_summary_counts_and_next(bob, admin):
    assert bob.get("/api/v1/bookings/summary").json()["next"] is None
    later = bob.post("/api/v1/bookings", json=booking_payload(1, scheduled_at=slot(days=5))).json()["id"]
    sooner = bob.post("/api/v1/bookings", json=booking_payload(1, scheduled_at=slot(days=2))).json()["id"]
    cancelled = bob.post("/api/v1/bookings", json=booking_payload(1, scheduled_at=slot(days=3))).json()["id"]
    bob.post(f"/api/v1/bookings/{cancelled}/cancel")
    admin.patch(f"/api/v1/admin/bookings/{later}/status", json={"status": "CONFIRMED"})

    s = bob.get("/api/v1/bookings/summary").json()
    assert (
        s["by_status"]["PENDING"] == 1
        and s["by_status"]["CONFIRMED"] == 1
        and s["by_status"]["CANCELLED"] == 1
    )
    assert s["upcoming"] == 2
    assert s["next"]["id"] == sooner  # earliest active booking, ignoring the cancelled one


def test_search_treats_percent_and_underscore_literally(admin):
    admin.post(
        "/api/v1/services",
        json={"name": "50% Off Clean", "category": "Cleaning", "price": 10, "duration_minutes": 30},
    )
    admin.post(
        "/api/v1/services",
        json={"name": "Plain Clean", "category": "Cleaning", "price": 10, "duration_minutes": 30},
    )
    hits = admin.get("/api/v1/services", params={"q": "50%"}).json()
    assert [s["name"] for s in hits["items"]] == ["50% Off Clean"]
    assert admin.get("/api/v1/services", params={"q": "%"}).json()["total"] == 1  # not "match everything"
    assert admin.get("/api/v1/users", params={"q": "_"}).json()["total"] == 0  # not "any single character"


def test_search_terms_are_length_limited(admin):
    too_long = "x" * 101
    for url in ("/api/v1/services", "/api/v1/users", "/api/v1/admin/bookings"):
        assert admin.get(url, params={"q": too_long}).status_code == 422
