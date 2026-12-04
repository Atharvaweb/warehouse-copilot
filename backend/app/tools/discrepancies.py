from backend.app.schemas.discrepancies import (
    DiscrepancyInput,
    DiscrepancySeverity,
)

from backend.app.services.discrepancies import (
    investigate_discrepancies,
)


def discrepancy_investigation(

    discrepancy_reference: str | None = None,

    sku: str | None = None,

    warehouse: str | None = None,

    severity: DiscrepancySeverity | None = None,

    status: str | None = None,

    root_cause_code: str | None = None,

    unresolved_only: bool = False,

    limit: int = 10,

    offset: int = 0,

) -> dict:

    """
    Investigate warehouse stock discrepancies.

    Use this tool to understand physical stock
    variances, cycle count evidence, recorded
    root causes, investigation outcomes and
    authorised inventory corrections.

    Supports investigation by discrepancy reference,
    SKU, warehouse, severity, status, root cause
    and unresolved cases.

    Returns investigation statistics, historical
    count evidence, current inventory, adjustment
    movements and supporting database references.
    """

    request = DiscrepancyInput(

        discrepancy_reference=discrepancy_reference,

        sku=sku,

        warehouse=warehouse,

        severity=severity,

        status=status,

        root_cause_code=root_cause_code,

        unresolved_only=unresolved_only,

        limit=limit,

        offset=offset,
    )

    return investigate_discrepancies(request)