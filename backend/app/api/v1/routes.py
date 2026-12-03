from fastapi import APIRouter

from app.api.v1 import admin, auth, bookings, health, services, users

router = APIRouter()
for module in (health, auth, services, bookings, admin, users):
    router.include_router(module.router)
