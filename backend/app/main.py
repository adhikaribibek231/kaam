import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from app.api.routes import api_router
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.domains.auth.dependencies import csrf_protect
from app.middleware import register_exception_handlers, setup_cors, setup_request_id

settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.secret_key.startswith("dev-only"):
        logger.warning("Using the default SECRET_KEY: set SECRET_KEY to use your own")
    logger.info("Starting %s (%s)", settings.app_name, settings.environment)
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Service booking & order management API. Authentication uses httpOnly cookies: call "
        "**POST /api/v1/auth/login** below and the browser keeps the session for the other endpoints."
    ),
    lifespan=lifespan,
    dependencies=[Depends(csrf_protect)],
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

setup_request_id(app)
setup_cors(app)
register_exception_handlers(app)
app.include_router(api_router)
