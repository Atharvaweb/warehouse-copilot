from fastapi import APIRouter, Query, Request

from pydantic import ValidationError

from backend.app.schemas.dashboard import (
    DashboardInput,
)

from backend.app.services.dashboard import (
    get_operational_dashboard,
)

from backend.app.api.conversations import (
    error_response,
)


router = APIRouter(
    tags=["Dashboard"],
)


@router.get("/dashboard")
def operational_dashboard(
    request: Request,
    warehouse: str | None = Query(
        default=None,
        min_length=1,
        max_length=100,
    ),
):

    try:

        filters = DashboardInput(
            warehouse=warehouse,
        )

    except ValidationError:

        return error_response(
            request,
            422,
            "INVALID_DASHBOARD_FILTER",
            "The supplied warehouse filter is invalid.",
        )

    return get_operational_dashboard(
        filters
    )