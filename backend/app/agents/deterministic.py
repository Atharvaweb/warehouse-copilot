import re

from uuid import uuid4

from backend.app.agents.intent import (
    analyze_intent,
)


SKU = r"(?P<sku>SYN-[A-Z0-9]+-\d{5})"

ORDER = r"(?P<order>SYN-CO-\d{8})"

DISCREPANCY = (
    r"(?P<discrepancy>"
    r"SYN-DISC-SYN-CC-\d{8}-\d{3})"
)

PREFIX = (
    r"(?:(?:please|kindly)\s+)?"
    r"(?:(?:can|could|would)\s+you\s+)?"
)

INVENTORY = (
    r"(?:inventory|physical stock|"
    r"available stock|stock availability)"
)

MOVEMENT = (
    r"(?:stock movement history|"
    r"stock movements|movement history|"
    r"transaction history)"
)

ORDER_STATUS = (
    r"(?:actual fulfilment status|"
    r"fulfilment status|fulfilment progress|"
    r"fulfillment status|fulfillment progress|"
    r"order status)"
)


def make_tool_call(name, arguments):

    return {
        "call_id": str(uuid4()),
        "tool_name": name,
        "arguments": arguments,
    }


def build_deterministic_plan(query):

    normalized = re.sub(
        r"\s+",
        " ",
        query.strip(),
    ).rstrip(".?!").strip()

    analysis = analyze_intent(query)

    if analysis.confidence == "low":
        return None

    flags = re.IGNORECASE

    # --------------------------------------------------
    # 1. Single-material movement investigation
    # --------------------------------------------------

    match = re.fullmatch(
        PREFIX
        + r"(?:investigate|review|show|"
          r"trace|analyse|analyze)\s+"
          r"(?:the\s+)?"
        + MOVEMENT
        + r"\s+(?:of|for)\s+"
          r"(?:(?:material|sku)\s+)?"
        + SKU,
        normalized,
        flags=flags,
    )

    if match and analysis.candidate_tools == (
        "stock_movement_analysis",
    ):

        return [
            make_tool_call(
                "stock_movement_analysis",
                {
                    "sku": match.group("sku").upper()
                },
            )
        ]

    # --------------------------------------------------
    # 2. Combined inventory and movement investigation
    # --------------------------------------------------

    match = re.fullmatch(
        PREFIX
        + r"(?:check|show|review|investigate)\s+"
          r"(?:the\s+)?"
        + INVENTORY
        + r"\s+(?:for|of)\s+"
          r"(?:(?:material|sku)\s+)?"
        + SKU
        + r"\s+and\s+(?:also\s+)?"
          r"(?:investigate|review|show|check|trace)\s+"
          r"(?:its|the)\s+"
        + MOVEMENT,
        normalized,
        flags=flags,
    )

    if match and set(
        analysis.candidate_tools
    ) == {
        "inventory_lookup",
        "stock_movement_analysis",
    }:

        sku = match.group("sku").upper()

        return [
            make_tool_call(
                "inventory_lookup",
                {"sku": sku},
            ),
            make_tool_call(
                "stock_movement_analysis",
                {"sku": sku},
            ),
        ]

    # --------------------------------------------------
    # 3. Single-order fulfilment investigation
    # --------------------------------------------------

    match = re.fullmatch(
        PREFIX
        + r"(?:investigate|check|review|show|"
          r"report)\s+(?:the\s+)?"
        + ORDER_STATUS
        + r"\s+(?:of|for)\s+"
          r"(?:(?:customer\s+)?order\s+)?"
        + ORDER,
        normalized,
        flags=flags,
    )

    if match and analysis.candidate_tools == (
        "order_status_investigation",
    ):

        return [
            make_tool_call(
                "order_status_investigation",
                {
                    "call_off_number":
                        match.group("order").upper()
                },
            )
        ]

    # --------------------------------------------------
    # 4. Physical and available stock breakdown
    # --------------------------------------------------

    match = re.fullmatch(
        PREFIX
        + r"(?:i need|i want|give me|provide|show|report)"
          r"\s+(?:a\s+)?(?:breakdown|summary)"
          r"\s+of\s+(?:the\s+)?"
          r"physical(?:\s+stock)?\s+and\s+"
          r"available stock\s+(?:for|of)\s+"
          r"(?:(?:material|sku)\s+)?"
        + SKU,
        normalized,
        flags=flags,
    )

    if match and analysis.candidate_tools == (
        "inventory_lookup",
    ):

        return [
            make_tool_call(
                "inventory_lookup",
                {
                    "sku": match.group("sku").upper()
                },
            )
        ]

    # --------------------------------------------------
    # 5. Explicit stock discrepancy investigation
    # --------------------------------------------------

    match = re.fullmatch(
        PREFIX
        + r"(?:investigate|review|check|show)"
          r"\s+(?:the\s+)?"
          r"(?:stock\s+)?discrepancy\s+"
        + DISCREPANCY,
        normalized,
        flags=flags,
    )

    if match and analysis.candidate_tools == (
        "discrepancy_investigation",
    ):

        return [
            make_tool_call(
                "discrepancy_investigation",
                {
                    "discrepancy_reference":
                        match.group("discrepancy").upper()
                },
            )
        ]

    # --------------------------------------------------
    # 6. Recorded variance and resolution status
    # --------------------------------------------------

    match = re.fullmatch(
        PREFIX
        + r"(?:what was|what is|show|report)"
          r"\s+(?:the\s+)?"
          r"(?:recorded\s+)?variance\s+and\s+"
          r"resolution status\s+(?:of|for)\s+"
        + DISCREPANCY,
        normalized,
        flags=flags,
    )

    if match and analysis.candidate_tools == (
        "discrepancy_investigation",
    ):

        return [
            make_tool_call(
                "discrepancy_investigation",
                {
                    "discrepancy_reference":
                        match.group("discrepancy").upper()
                },
            )
        ]

    # --------------------------------------------------
    # 7. Historical order delay risk
    # --------------------------------------------------

    match = re.fullmatch(
        PREFIX
        + r"(?:assess|estimate|evaluate|predict)"
          r"\s+(?:the\s+)?"
          r"(?:historical\s+)?"
          r"(?:likelihood of delivery delay|"
          r"likelihood of delay|"
          r"probability of delivery delay|"
          r"delay risk|risk of delay)"
          r"\s+(?:of|for)\s+"
          r"(?:(?:customer\s+)?order\s+)?"
        + ORDER,
        normalized,
        flags=flags,
    )

    if match and analysis.candidate_tools == (
        "order_delay_risk_prediction",
    ):

        return [
            make_tool_call(
                "order_delay_risk_prediction",
                {
                    "call_off_number":
                        match.group("order").upper()
                },
            )
        ]

    # --------------------------------------------------
    # 8. Combined fulfilment and delay risk
    # --------------------------------------------------

    match = re.fullmatch(
        PREFIX
        + r"(?:investigate|check|review|show)"
          r"\s+(?:the\s+)?"
        + ORDER_STATUS
        + r"\s+(?:of|for)\s+"
          r"(?:(?:customer\s+)?order\s+)?"
        + ORDER
        + r"\s+and\s+(?:also\s+)?"
          r"(?:assess|predict|evaluate|estimate)"
          r"\s+its\s+(?:historical\s+)?"
          r"delay risk",
        normalized,
        flags=flags,
    )

    if match and set(
        analysis.candidate_tools
    ) == {
        "order_status_investigation",
        "order_delay_risk_prediction",
    }:

        order = match.group("order").upper()

        return [
            make_tool_call(
                "order_status_investigation",
                {"call_off_number": order},
            ),
            make_tool_call(
                "order_delay_risk_prediction",
                {"call_off_number": order},
            ),
        ]

    # --------------------------------------------------
    # 9. Direct warehouse SOP retrieval
    # --------------------------------------------------

    match = re.fullmatch(
        PREFIX
        + r"(?:explain|describe|outline)"
          r"\s+(?:the\s+)?"
          r"warehouse\s+(?:sop|procedure)"
          r"\s+(?:for|about)\s+"
          r"(?P<topic>.+)",
        normalized,
        flags=flags,
    )

    if match and analysis.candidate_tools == (
        "warehouse_sop_retrieval",
    ):

        topic = match.group("topic").strip()

        if re.search(
            r"\b(?:also|then|compare|predict|"
            r"as of|excluding|except|since|"
            r"before|after)\b|SYN-",
            topic,
            flags=flags,
        ):

            return None

        return [
            make_tool_call(
                "warehouse_sop_retrieval",
                {"query": topic},
            )
        ]

    # --------------------------------------------------
    # 10. Preserve focused LLM fallback
    # --------------------------------------------------

    return None
