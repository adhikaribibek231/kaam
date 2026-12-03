"""Fixed-window rate limiting backed by the database.

Why the database and not process memory: the API runs several workers (and may run several
replicas), so per-process counters would multiply every limit by the number of processes.
A tiny table in the existing database needs no extra service. Counters use
their own short session so a failing request's rollback never erases an attempt.

Only sensitive endpoints (login, register, refresh, booking creation) are limited; putting a
write on every read request would cost more than it protects.
"""

import ipaddress
import random
from datetime import UTC, datetime

from fastapi import Request
from sqlalchemy import Integer, String, delete, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import get_settings
from app.core.exceptions import RateLimitedError
from app.db.base import Base
from app.db.session import SessionLocal
from app.db.types import UTCDateTime


class RateLimitHit(Base):
    __tablename__ = "rate_limit_hits"

    # "<scope>:<identifier>:<window number>": one row per counter per window.
    key: Mapped[str] = mapped_column(String(320), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)


def get_client_ip(request: Request) -> str:
    """The caller's IP, without trusting headers a client could forge.

    Each trusted proxy appends the address it saw to X-Forwarded-For, so with N trusted
    proxies the Nth entry from the right is the real client; anything further left is
    attacker-controlled and ignored.
    """
    hops = get_settings().trusted_proxy_hops
    raw = request.client.host if request.client else "unknown"
    if hops > 0:
        parts = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(parts) >= hops:
            raw = parts[-hops]
    return _normalize_ip(raw)


def _normalize_ip(raw: str) -> str:
    """Bucket IPv6 clients by /64: one household/host owns billions of addresses, so limiting
    the single address would be trivial to dodge. IPv4-mapped IPv6 collapses to plain IPv4."""
    try:
        ip = ipaddress.ip_address(raw)
    except ValueError:
        return raw[:64]  # not an IP at all (e.g. "unknown"): keep it short and bounded
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            return str(ip.ipv4_mapped)
        return str(ipaddress.ip_network(f"{ip}/64", strict=False).network_address) + "/64"
    return str(ip)


def _bump(key: str, window: int, now: datetime) -> tuple[int, int]:
    """Increment the counter for the current window. Returns (new_count, seconds_until_reset)."""
    bucket = int(now.timestamp() // window)
    reset_at = (bucket + 1) * window
    full_key = f"{key}:{bucket}"
    with SessionLocal() as db:
        for _ in range(3):  # a concurrent first insert can race us; just retry
            row = db.execute(
                update(RateLimitHit)
                .where(RateLimitHit.key == full_key)
                .values(count=RateLimitHit.count + 1)
                .returning(RateLimitHit.count)
            ).first()
            if row is None:
                try:
                    db.add(
                        RateLimitHit(key=full_key, count=1, expires_at=datetime.fromtimestamp(reset_at, UTC))
                    )
                    db.flush()
                    count = 1
                except IntegrityError:
                    db.rollback()
                    continue
            else:
                count = row[0]
            if random.random() < 0.02:  # opportunistic cleanup, no scheduler needed
                db.execute(delete(RateLimitHit).where(RateLimitHit.expires_at < now))
            db.commit()
            return count, max(1, int(reset_at - now.timestamp()))
    raise RuntimeError("rate limit counter contention")


def enforce(scope: str, identifier: str, *, limit: int, window_seconds: int) -> None:
    """Count one attempt and raise 429 (with Retry-After) once `limit` is exceeded in the window."""
    if not get_settings().rate_limit_enabled:
        return
    count, retry_after = _bump(f"{scope}:{identifier}", window_seconds, datetime.now(UTC))
    if count > limit:
        raise RateLimitedError(retry_after)
