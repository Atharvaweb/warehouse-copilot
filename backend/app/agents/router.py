import re

from dataclasses import dataclass, field
from typing import Any
from backend.app.agents.safety import (
    check_request_safety,
)

SKU_PATTERN = r"SYN-[A-Z0-9]+-\d{5}"

ORDER_PATTERN = r"SYN-CO-\d{8}"


@dataclass(frozen=True)
class RoutingDecision:

    route: str

    intent: str

    tool_name: str | None = None

    arguments: dict[str, Any] = field(
        default_factory=dict
    )

    reason: str = ""


def normalize_query(query: str) -> str:

    return re.sub(
        r"\s+",
        " ",
        query.strip(),
    )


def match_pattern(pattern, query):

    return re.fullmatch(
        pattern,
        query,
        flags=re.IGNORECASE,
    )


def route_query(query: str) -> RoutingDecision:

    query = normalize_query(query)

    if not query:

        raise ValueError(
            "User query cannot be empty"
        )
    safety = check_request_safety(query)

    if not safety.allowed:

        return RoutingDecision(

            route="unsupported",

            intent=safety.reason,

            reason=safety.response,
        )

    # --------------------------------------------------
    # Inventory availability
    # --------------------------------------------------

    inventory_patterns = [

        rf"how many units of ({SKU_PATTERN}) "
        r"are available to pick[?]?",

        rf"check available stock for ({SKU_PATTERN})[.?]?",

        rf"find available quantity for ({SKU_PATTERN})[.?]?",

        rf"show inventory for ({SKU_PATTERN})[.?]?",

        rf"what is the available stock for "
        rf"({SKU_PATTERN})[?]?",
    ]

    for pattern in inventory_patterns:

        match = match_pattern(pattern, query)

        if match:

            return RoutingDecision(

                route="fast_path",

                intent="inventory_availability",

                tool_name="inventory_lookup",

                arguments={
                    "sku": match.group(1).upper(),
                },

                reason="Explicit inventory request with SKU",
            )

    # --------------------------------------------------
    # Historical stock movements
    # --------------------------------------------------

    movement_patterns = [

        rf"show historical stock movements "
        rf"for (?:SKU )?({SKU_PATTERN})[.?]?",

        rf"show stock movements "
        rf"for (?:SKU )?({SKU_PATTERN})[.?]?",

        rf"trace stock movements "
        rf"for (?:SKU )?({SKU_PATTERN})[.?]?",
    ]

    for pattern in movement_patterns:

        match = match_pattern(pattern, query)

        if match:

            return RoutingDecision(

                route="fast_path",

                intent="stock_movement_history",

                tool_name="stock_movement_analysis",

                arguments={
                    "sku": match.group(1).upper(),
                },

                reason="Explicit stock movement request",
            )

    # --------------------------------------------------
    # Unresolved stock discrepancies
    # --------------------------------------------------

    discrepancy_pattern = (

        r"(?:show|list|investigate) unresolved "
        r"(?:(low|medium|high|critical) )?"
        r"(?:warehouse )?stock discrepancies[.?]?"
    )

    match = match_pattern(
        discrepancy_pattern,
        query,
    )

    if match:

        arguments = {
            "unresolved_only": True,
        }

        if match.group(1):

            arguments["severity"] = (
                match.group(1).upper()
            )

        return RoutingDecision(

            route="fast_path",

            intent="unresolved_discrepancies",

            tool_name="discrepancy_investigation",

            arguments=arguments,

            reason="Explicit unresolved discrepancy request",
        )

    # --------------------------------------------------
    # Actual order status
    # --------------------------------------------------

    order_patterns = [

        rf"what is the actual fulfilment "
        rf"status of order ({ORDER_PATTERN})[?]?",

        rf"what is the status of order "
        rf"({ORDER_PATTERN})[?]?",

        rf"show order status for ({ORDER_PATTERN})[.?]?",

        rf"investigate order ({ORDER_PATTERN})[.?]?",

        rf"track order ({ORDER_PATTERN})[.?]?",
    ]

    for pattern in order_patterns:

        match = match_pattern(pattern, query)

        if match:

            return RoutingDecision(

                route="fast_path",

                intent="order_status",

                tool_name="order_status_investigation",

                arguments={
                    "call_off_number":
                        match.group(1).upper(),
                },

                reason="Explicit order status request",
            )

    # --------------------------------------------------
    # Order delay risk
    # --------------------------------------------------

    risk_patterns = [

        rf"predict the delay risk for "
        rf"(?:customer )?order ({ORDER_PATTERN})[.?]?",

        rf"predict delay risk for "
        rf"(?:customer )?order ({ORDER_PATTERN})[.?]?",

        rf"what is the delay risk for "
        rf"(?:customer )?order ({ORDER_PATTERN})[?]?",
    ]

    for pattern in risk_patterns:

        match = match_pattern(pattern, query)

        if match:

            return RoutingDecision(

                route="fast_path",

                intent="order_delay_risk",

                tool_name="order_delay_risk_prediction",

                arguments={
                    "call_off_number":
                        match.group(1).upper(),
                },

                reason="Explicit historical risk request",
            )

    # --------------------------------------------------
    # Explicit SOP requests
    # --------------------------------------------------

    match = match_pattern(

        r"explain (SOP-[A-Z]{3}-\d{3})[.?]?",

        query,
    )

    if match:

        return RoutingDecision(

            route="fast_path",

            intent="sop_document_lookup",

            tool_name="warehouse_sop_retrieval",

            arguments={

                "query": query,

                "document_id":
                    match.group(1).upper(),
            },

            reason="Explicit SOP document identifier",
        )

    match = match_pattern(

        r"what does the warehouse SOP say about "
        r"([^?]+)[?]?",

        query,
    )

    if match and not re.search(

        r"\b(?:also|then|compare|and)\b|SYN-",

        match.group(1),

        flags=re.IGNORECASE,
    ):

        return RoutingDecision(

            route="fast_path",

            intent="sop_procedure",

            tool_name="warehouse_sop_retrieval",

            arguments={
                "query": query,
            },

            reason="Explicit operating procedure request",
        )

    # --------------------------------------------------
    # Requests requiring flexible reasoning
    # --------------------------------------------------

    return RoutingDecision(

        route="llm_path",

        intent="requires_reasoning",

        reason=(
            "No unambiguous fast-path pattern matched"
        ),
    )