from functools import lru_cache

from langchain_core.tools import StructuredTool

from backend.app.tools.inventory import (
    inventory_lookup,
)

from backend.app.tools.movements import (
    stock_movement_analysis,
)

from backend.app.tools.discrepancies import (
    discrepancy_investigation,
)

from backend.app.tools.orders import (
    order_status_investigation,
)

from backend.app.tools.risk import (
    order_delay_risk_prediction,
)

from backend.app.tools.sop import (
    warehouse_sop_retrieval,
)


# --------------------------------------------------
# Tool descriptions exposed to the language model
# --------------------------------------------------

TOOL_DESCRIPTIONS = {

    "inventory_lookup": (
        "Find physical stock, available quantities, "
        "reservations, restricted stock and locations. "
        "Provide SKU, material search, category or warehouse. "
        "For current inventory, not movement history."
    ),

    "stock_movement_analysis": (
        "Trace historical receipts, transfers, picking, "
        "dispatch and adjustments. Filter by SKU, warehouse, "
        "batch, movement type or reference. "
        "Use timezone-aware ISO dates."
    ),

    "discrepancy_investigation": (
        "Investigate recorded physical count variances, "
        "unresolved discrepancies, severity, root causes "
        "and authorised stock corrections. "
        "Read-only investigation."
    ),

    "order_status_investigation": (
        "Investigate actual order fulfilment, allocation, "
        "picking, dispatch, delivery and bottlenecks. "
        "Requires exact call_off_number. "
        "Not a risk prediction."
    ),

    "order_delay_risk_prediction": (
        "Predict historical order delay risk using ML. "
        "Requires exact call_off_number. "
        "Optional timezone-aware as_of timestamp. "
        "Not confirmation of actual delivery outcomes."
    ),

    "warehouse_sop_retrieval": (
        "Retrieve synthetic operating procedure passages "
        "and citations for approvals, quality, receiving, "
        "inventory, allocation, dispatch and escalation. "
        "Requires query. Not actual operational records."
    ),
}

TOOL_FUNCTIONS = (

    inventory_lookup,

    stock_movement_analysis,

    discrepancy_investigation,

    order_status_investigation,

    order_delay_risk_prediction,

    warehouse_sop_retrieval,
)


TOOL_SOURCE_TYPES = {

    "inventory_lookup": "database",

    "stock_movement_analysis": "database",

    "discrepancy_investigation": "database",

    "order_status_investigation": "database",

    "order_delay_risk_prediction":
        "machine_learning",

    "warehouse_sop_retrieval": "sop",
}


@lru_cache(maxsize=1)
def get_registered_tools():

    tools = []

    for function in TOOL_FUNCTIONS:

        name = function.__name__

        tool = StructuredTool.from_function(

            func=function,

            name=name,

            description=TOOL_DESCRIPTIONS[name],

            infer_schema=True,
        )

        tools.append(tool)

    names = [
        tool.name
        for tool in tools
    ]

    if len(names) != len(set(names)):

        raise RuntimeError(
            "Duplicate tool registration detected"
        )

    if set(names) != set(TOOL_DESCRIPTIONS):

        raise RuntimeError(
            "Tool registry configuration mismatch"
        )

    return tuple(tools)


def get_tool_registry():

    return {

        tool.name: tool

        for tool in get_registered_tools()
    }


def get_tool(name: str):

    registry = get_tool_registry()

    if name not in registry:

        raise ValueError(
            f"Unknown or unauthorised tool: {name}"
        )

    return registry[name]