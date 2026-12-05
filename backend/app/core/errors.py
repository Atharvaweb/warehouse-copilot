from fastapi import Request

from fastapi.exceptions import (
    RequestValidationError,
)

from fastapi.responses import JSONResponse

from starlette.exceptions import (
    HTTPException as StarletteHTTPException,
)


def get_request_id(request: Request):

    return getattr(
        request.state,
        "request_id",
        None,
    )


async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
):

    details = []

    for error in exc.errors():

        details.append({

            "field": ".".join(
                str(part)
                for part in error.get("loc", [])
            ),

            "type": error.get(
                "type",
                "validation_error",
            ),
        })

    return JSONResponse(

        status_code=422,

        content={

            "error": {

                "code": "VALIDATION_ERROR",

                "message": (
                    "The request contains invalid "
                    "or missing fields."
                ),

                "request_id":
                    get_request_id(request),

                "details": details,
            },
        },
    )


async def http_error_handler(
    request: Request,
    exc: StarletteHTTPException,
):

    messages = {

        400: "Invalid request.",

        401: "Authentication required.",

        403: "Access denied.",

        404: "The requested resource was not found.",

        405: "HTTP method not allowed.",

        429: "Too many requests.",

        503: "Service temporarily unavailable.",
    }

    codes = {

        400: "BAD_REQUEST",

        401: "UNAUTHORISED",

        403: "FORBIDDEN",

        404: "NOT_FOUND",

        405: "METHOD_NOT_ALLOWED",

        429: "TOO_MANY_REQUESTS",

        503: "SERVICE_UNAVAILABLE",
    }

    return JSONResponse(

        status_code=exc.status_code,

        headers=exc.headers,

        content={

            "error": {

                "code": codes.get(
                    exc.status_code,
                    "HTTP_ERROR",
                ),

                "message": messages.get(
                    exc.status_code,
                    "The request could not be completed.",
                ),

                "request_id":
                    get_request_id(request),
            },
        },
    )