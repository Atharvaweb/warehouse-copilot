import logging

from contextlib import asynccontextmanager

from fastapi.exceptions import RequestValidationError

from starlette.exceptions import (
    HTTPException as StarletteHTTPException,
)

from backend.app.core.errors import (
    validation_error_handler,
    http_error_handler,
)

from fastapi import FastAPI, Request

from fastapi.middleware.cors import (
    CORSMiddleware,
)

from fastapi.responses import JSONResponse

from backend.app.core.api_config import (
    get_api_settings,
)

from backend.app.api.conversations import (
    router as conversation_router,
)

from backend.app.services.readiness import (
    get_readiness,
)

from backend.app.services.conversations import (
    ConversationManager,
)

from backend.app.core.logging import (
    configure_logging,
)

from backend.app.core.middleware import (
    RequestTrackingMiddleware,
)

from backend.app.api.dashboard import (
    router as dashboard_router,
)

from backend.app.api.system import (
    router as system_router,
)


settings = get_api_settings()

logger = logging.getLogger(
    "warehouse.api"
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    configure_logging(
        settings.log_level
    )

    logger.info(
        "Warehouse Copilot API starting",
        extra={
            "event": "application_startup",
        },
    )

    app.state.conversation_manager = (
        ConversationManager(
            settings=settings,
        )
    )

    yield

    logger.info(
        "Warehouse Copilot API stopping",
        extra={
            "event": "application_shutdown",
        },
    )


def create_app() -> FastAPI:

    app = FastAPI(

        title=settings.app_name,

        version=settings.app_version,

        description=(
            "Read-only agentic warehouse intelligence "
            "API integrating operational databases, "
            "historical delay risk predictions and "
            "synthetic procedure retrieval."
        ),

        debug=settings.debug,

        lifespan=lifespan,
    )

    app.add_middleware(
        RequestTrackingMiddleware
    )

    app.add_middleware(

        CORSMiddleware,

        allow_origins=settings.cors_origins,

        allow_credentials=False,

        allow_methods=[
            "GET",
            "POST",
            "DELETE",
            "OPTIONS",
        ],

        allow_headers=[
            "Content-Type",
        ],

        expose_headers=[
            "X-Request-ID",
            "X-Response-Time-Ms",
        ],
    )
    app.add_exception_handler(
        RequestValidationError,
        validation_error_handler,
    )

    app.add_exception_handler(
        StarletteHTTPException,
        http_error_handler,
    )
    @app.exception_handler(Exception)
    async def internal_error_handler(
        request: Request,
        exc: Exception,
    ):

        request_id = getattr(
            request.state,
            "request_id",
            None,
        )

        headers = {}

        if request_id:

            headers["X-Request-ID"] = (
                request_id
            )

        return JSONResponse(

            status_code=500,

            headers=headers,

            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": (
                        "An internal processing "
                        "error occurred."
                    ),
                    "request_id": request_id,
                },
            },
        )

    @app.get(
        "/",
        tags=["System"],
    )
    def root():

        return {

            "application": settings.app_name,

            "version": settings.app_version,

            "status": "running",

            "documentation": "/docs",

            "api_prefix": settings.api_prefix,

            "synthetic_data": True,

            "read_only_operations": True,
        }

    @app.get(
        "/health",
        tags=["System"],
    )
    def health():

        return {

            "status": "healthy",

            "service": "warehouse-copilot-api",

            "version": settings.app_version,
        }

    @app.get(
        "/ready",
        tags=["System"],
    )
    def readiness():

        result = get_readiness()

        status_code = (
            503
            if result["status"] == "not_ready"
            else 200
        )

        return JSONResponse(
            status_code=status_code,
            content=result,
        )

    app.include_router(
        conversation_router,
        prefix=settings.api_prefix,
    )

    app.include_router(
        dashboard_router,
        prefix=settings.api_prefix,
    )

    app.include_router(
        system_router,
        prefix=settings.api_prefix,
    )

    return app


app = create_app()