from backend.app.schemas.inventory import (
    InventoryLookupInput,
)

from backend.app.services.inventory import (
    lookup_inventory,
)


def inventory_lookup(
    sku: str | None = None,
    search: str | None = None,
    category: str | None = None,
    warehouse: str | None = None,
    include_zero_stock: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> dict:

    """
    Find warehouse inventory by material SKU,
    material name, category or warehouse.

    Returns physical stock, outstanding reservations,
    restricted stock, available-to-pick quantities,
    storage locations, batches and handling units.

    Use this tool when investigating material
    availability or locating warehouse stock.
    """

    request = InventoryLookupInput(

        sku=sku,

        search=search,

        category=category,

        warehouse=warehouse,

        include_zero_stock=include_zero_stock,

        limit=limit,

        offset=offset,
    )

    return lookup_inventory(request)