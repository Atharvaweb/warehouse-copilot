from backend.app.schemas.orders import (
    OrderInvestigationInput,
)

from backend.app.services.orders import (
    investigate_order,
)


def order_status_investigation(
    call_off_number: str,
) -> dict:

    """
    Investigate a customer call-off using its exact
    order reference.

    Returns order requirements, allocation progress,
    picking tasks, dispatch records, delivery outcomes,
    observed fulfilment bottlenecks and database evidence.

    Use this tool when investigating incomplete orders,
    missed delivery deadlines, blocked picking tasks,
    shipment progress or delivery rejections.
    """

    request = OrderInvestigationInput(
        call_off_number=call_off_number,
    )

    return investigate_order(request)