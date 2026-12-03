import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_placeholder_secret():
    with pytest.raises(ValidationError):
        Settings(environment="production", secret_key="dev-only-secret-change-me-please-0123456789")
    with pytest.raises(ValidationError):
        Settings(environment="production", secret_key="too-short")


def test_production_accepts_real_secret_and_dev_is_lenient():
    assert Settings(environment="production", secret_key="x" * 48).environment == "production"
    # Development stays lenient so local setup needs no configuration.
    assert Settings(environment="development", secret_key="dev-only-anything").environment == "development"


def test_cors_origin_list_parsing():
    assert Settings(cors_origins="http://a.com, http://b.com").cors_origin_list == [
        "http://a.com",
        "http://b.com",
    ]
