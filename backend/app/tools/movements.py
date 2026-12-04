from backend.app.schemas.movements import (
    StockMovementInput,
    MovementType,
)

from backend.app.services.movements import (
    analyse_stock_movements,
)


def stock_movement_analysis(

    sku: str | None = None,

    warehouse: str | None = None,

    movement_reference: str | None = None,

    movement_type: MovementType | None = None,

    batch_number: str | None = None,

    lpn: str | None = None,

    reference_number: str | None = None,

    start_at: str | None = None,

    end_at: str | None = None,

    limit: int = 20,

    offset: int = 0,

) -> dict:

    """
    Investigate historical stock movements.

    Use this tool to trace material receipts,
    put-away, transfers, picking, dispatch,
    quality segregation and inventory adjustments.

    Supports filtering by SKU, warehouse, batch,
    handling unit, movement reference, movement
    type and timezone-aware date range.

    Returns movement summaries, transaction history,
    source and destination locations, quantities,
    timestamps and supporting database evidence.
    """

    request = StockMovementInput(

        sku=sku,

        warehouse=warehouse,

        movement_reference=movement_reference,

        movement_type=movement_type,

        batch_number=batch_number,

        lpn=lpn,

        reference_number=reference_number,

        start_at=start_at,

        end_at=end_at,

        limit=limit,

        offset=offset,
    )

    return analyse_stock_movements(request)