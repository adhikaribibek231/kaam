"""Application settings, loaded from environment variables (or a `.env` file).

Switching databases is a one-line change: set ``DATABASE_URL`` in ``.env``.
"""

from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.text import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH, remove_spaces


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_name: str = "Service Booking API"
    environment: str = "development"
    log_level: str = "INFO"

    # PostgreSQL. The default matches the throwaway database in the README's local setup.
    database_url: str = "postgresql+psycopg://kaam:kaam@localhost:5432/kaam"

    secret_key: str = "dev-only-secret-change-me-please-0123456789"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # Auth cookies. COOKIE_SECURE=false allows plain HTTP; true restricts them to HTTPS.
    cookie_secure: bool = False
    cookie_samesite: str = "lax"

    # Comma separated list of allowed browser origins.
    cors_origins: str = "http://localhost:3000"

    # Bookings must start between this far ahead and the horizon below.
    min_booking_lead_minutes: int = 30
    max_booking_horizon_days: int = 180

    # Rate limiting (see app.core.rate_limit). Disable only in tests.
    rate_limit_enabled: bool = True
    # How many proxy hops to trust in X-Forwarded-For. 0 = none, the header is ignored
    # (docker compose sets 1).
    trusted_proxy_hops: int = 0

    # Used by `python -m app.seed`.
    seed_admin_email: str = "admin@example.com"
    seed_admin_password: str = Field(
        "Admin123!", min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH
    )
    # Also create the demo customer, sample services and bookings. Turn off for real data.
    seed_demo_data: bool = True

    # Same rule as sign-up and sign-in, or the seeded admin could not log in.
    @field_validator("seed_admin_email", "seed_admin_password", mode="before")
    @classmethod
    def no_spaces(cls, v):
        return remove_spaces(v)

    @model_validator(mode="after")
    def reject_placeholder_secret_in_production(self):
        # Fail fast: a guessable signing key would let anyone forge login cookies.
        if self.environment.lower() == "production" and (
            self.secret_key.startswith("dev-only") or len(self.secret_key) < 32
        ):
            raise ValueError(
                "SECRET_KEY must be a unique random value (32+ chars) when ENVIRONMENT=production"
            )
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
