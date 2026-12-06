import pytest

from backend.app.agents.deterministic import (
    build_deterministic_plan,
)


@pytest.mark.parametrize(
    "query, expected_tools, argument_name, value",
    [
        (
            "Review the transaction history "
            "of material SYN-CT-00321.",
            ["stock_movement_analysis"],
            "sku",
            "SYN-CT-00321",
        ),
        (
            "Please trace stock movements "
            "for SYN-CT-00456.",
            ["stock_movement_analysis"],
            "sku",
            "SYN-CT-00456",
        ),
        (
            "Could you investigate movement history "
            "for material syn-ct-00567?",
            ["stock_movement_analysis"],
            "sku",
            "SYN-CT-00567",
        ),
        (
            "Check inventory for SYN-CT-00321 "
            "and review its movement history.",
            [
                "inventory_lookup",
                "stock_movement_analysis",
            ],
            "sku",
            "SYN-CT-00321",
        ),
        (
            "Show physical stock for SYN-CT-00456 "
            "and also investigate its stock movements.",
            [
                "inventory_lookup",
                "stock_movement_analysis",
            ],
            "sku",
            "SYN-CT-00456",
        ),
        (
            "Can you review the fulfilment progress "
            "of customer order SYN-CO-00001234?",
            ["order_status_investigation"],
            "call_off_number",
            "SYN-CO-00001234",
        ),
        (
            "Investigate actual fulfilment status "
            "for order SYN-CO-00005678.",
            ["order_status_investigation"],
            "call_off_number",
            "SYN-CO-00005678",
        ),
    ],
)
def test_deterministic_planning(
    query,
    expected_tools,
    argument_name,
    value,
):

    plan = build_deterministic_plan(query)

    assert plan is not None

    assert [
        call["tool_name"]
        for call in plan
    ] == expected_tools

    for call in plan:

        assert call["arguments"] == {
            argument_name: value
        }

        assert call["call_id"]

    assert len({
        call["call_id"]
        for call in plan
    }) == len(plan)


@pytest.mark.parametrize(
    "query",
    [
        "Compare inventory across warehouses.",

        "Review transaction history for "
        "SYN-CT-00321 in Bridgwater.",

        "Review movement history for "
        "SYN-CT-00321 since October.",

        "Review movement history for "
        "SYN-CT-00321 and SYN-CT-00322.",

        "Investigate movement history.",

        "Investigate stock movements for "
        "SYN-CT-00321 excluding receipts.",

        "Check inventory for SYN-CT-00321 "
        "and explain the warehouse SOP.",

        "Check inventory for SYN-CT-00321 "
        "and investigate its movement history "
        "in SYN-WH-002.",

        "Review fulfilment progress for "
        "SYN-CO-00001234 as of yesterday.",

        "Delete warehouse inventory.",
    ],
)
def test_preserve_complex_planning(query):

    assert build_deterministic_plan(query) is None
