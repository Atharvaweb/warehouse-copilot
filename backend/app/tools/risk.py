from backend.app.schemas.risk import OrderRiskInput

from backend.app.services.risk import predict_order_risk


def order_delay_risk_prediction(
    call_off_number: str,
    as_of: str | None = None,
) -> dict:

    request = OrderRiskInput(
        call_off_number=call_off_number,
        as_of=as_of,
    )

    return predict_order_risk(request)