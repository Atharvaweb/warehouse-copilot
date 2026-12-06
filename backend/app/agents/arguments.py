from typing import Any


NORMALISABLE_OPTIONAL_FIELDS = {

    "inventory_lookup": {
        "sku",
        "search",
        "category",
        "warehouse",
        "limit",
        "offset",
    },

    "stock_movement_analysis": {
        "sku",
        "warehouse",
        "movement_reference",
        "movement_type",
        "batch_number",
        "lpn",
        "reference_number",
        "start_at",
        "end_at",
        "limit",
        "offset",
    },

    "discrepancy_investigation": {
        "discrepancy_reference",
        "sku",
        "warehouse",
        "severity",
        "status",
        "root_cause_code",
        "limit",
        "offset",
    },

    "order_status_investigation": set(),

    "order_delay_risk_prediction": {
        "as_of",
    },

    "warehouse_sop_retrieval": {
        "domain",
        "document_id",
        "top_k",
    },
}


NULL_STRING_PLACEHOLDERS = {
    "null",
    "none",
}


def normalize_tool_arguments(
    tool_name: str,
    arguments: dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:

    if not isinstance(arguments, dict):
        raise ValueError(
            "Tool arguments must be a dictionary"
        )

    normalized = dict(arguments)
    corrections = []

    allowed_fields = (
        NORMALISABLE_OPTIONAL_FIELDS.get(
            tool_name,
            set(),
        )
    )

    for field in allowed_fields:

        if field not in normalized:
            continue

        value = normalized[field]

        is_empty_object = (
            isinstance(value, dict)
            and not value
        )

        is_null_string = (
            isinstance(value, str)
            and value.strip().lower()
            in NULL_STRING_PLACEHOLDERS
        )

        if is_empty_object or is_null_string:

            normalized.pop(field)

            reason = (
                "empty optional placeholder"
                if is_empty_object
                else "string null placeholder"
            )

            corrections.append(
                f"{tool_name}.{field}: removed {reason}"
            )

    return normalized, corrections

import re


WAREHOUSE_SCOPED_TOOLS = {
    "inventory_lookup",
    "stock_movement_analysis",
    "discrepancy_investigation",
}


WAREHOUSE_ALIASES = (
    {
        "syn-wh-001",
        "westbridge",
        "westbridge logistics centre",
        "bridgwater",
    },
    {
        "syn-wh-002",
        "northfield",
        "northfield engineering warehouse",
        "bristol",
    },
    {
        "syn-wh-003",
        "severn",
        "severn materials distribution centre",
    },
)


def validate_warehouse_scope(
    tool_name: str,
    arguments: dict,
    user_query: str,
) -> None:

    if tool_name not in WAREHOUSE_SCOPED_TOOLS:
        return

    query = user_query.lower()

    matched_groups = []

    for aliases in WAREHOUSE_ALIASES:

        if any(
            re.search(
                rf"(?<!\w){re.escape(alias)}(?!\w)",
                query,
            )
            for alias in aliases
        ):

            matched_groups.append(aliases)

    if len(matched_groups) > 1:

        raise ValueError(
            "Multiple warehouse restrictions require clarification"
        )

    if not matched_groups:
        return

    warehouse = arguments.get("warehouse")

    if not isinstance(warehouse, str):

        raise ValueError(
            "Explicit warehouse restriction is missing"
        )

    if warehouse.strip().lower() not in matched_groups[0]:

        raise ValueError(
            "Warehouse argument conflicts with the request"
        )