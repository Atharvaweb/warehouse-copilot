import logging

from time import perf_counter
from uuid import uuid4

from fastapi import Request

from starlette.middleware.base import (
    BaseHTTPMiddleware,
)

from starlette.responses import Response


logger = logging.getLogger(
    "warehouse.api"
)


class RequestTrackingMiddleware(
    BaseHTTPMiddleware
):

    async def dispatch(
        self,
        request: Request,
        call_next,
    ) -> Response:

        request_id = str(uuid4())

        request.state.request_id = request_id

        started = perf_counter()

        try:

            response = await call_next(
                request
            )

        except Exception:

            duration_ms = round(
                (perf_counter() - started)
                * 1000,
                3,
            )

            logger.exception(
                "Request processing failed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": 500,
                    "duration_ms": duration_ms,
                    "event": "request_failed",
                },
            )

            raise

        duration_ms = round(
            (perf_counter() - started)
            * 1000,
            3,
        )

        response.headers[
            "X-Request-ID"
        ] = request_id

        response.headers[
            "X-Response-Time-Ms"
        ] = str(duration_ms)

        logger.info(
            "Request completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "event": "request_completed",
            },
        )

        return response