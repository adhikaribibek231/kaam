def test_admin_service_crud(admin, bob):
    created = admin.post(
        "/api/v1/services",
        json={
            "name": "Window Cleaning",
            "category": "Home",
            "price": 19.99,
            "duration_minutes": 45,
        },
    )
    assert created.status_code == 201
    sid = created.json()["id"]
    assert created.json()["price"] == 19.99

    patched = admin.patch(f"/api/v1/services/{sid}", json={"price": 25, "is_active": False})
    assert patched.json()["price"] == 25 and patched.json()["is_active"] is False

    # Inactive services are hidden from customers but visible to admins.
    assert bob.get(f"/api/v1/services/{sid}").status_code == 404
    assert admin.get(f"/api/v1/services/{sid}").status_code == 200

    assert admin.delete(f"/api/v1/services/{sid}").status_code == 204
    assert admin.get(f"/api/v1/services/{sid}").status_code == 404


def test_validation_errors(admin):
    r = admin.post("/api/v1/services", json={"name": "X", "category": "Y", "price": -5})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_search_filter_sort_paginate(bob):
    r = bob.get("/api/v1/services", params={"q": "gym"})
    assert [s["name"] for s in r.json()["items"]] == ["Gym Class"]
    r = bob.get("/api/v1/services", params={"category": "home"})
    assert r.json()["total"] == 1
    r = bob.get(
        "/api/v1/services",
        params={"sort": "price", "order": "asc", "size": 1, "page": 2},
    )
    body = r.json()
    assert body["total"] == 2 and body["pages"] == 2 and body["items"][0]["name"] == "Cleaning"
    r = bob.get("/api/v1/services", params={"min_price": 20})
    assert r.json()["total"] == 1


def test_cannot_delete_service_with_bookings(admin, bob):
    from tests.conftest import booking_payload

    assert bob.post("/api/v1/bookings", json=booking_payload()).status_code == 201
    r = admin.delete("/api/v1/services/1")
    assert r.status_code == 409 and r.json()["error"]["code"] == "service_has_bookings"
