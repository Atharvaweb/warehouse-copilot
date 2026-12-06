import pytest

from backend.app.agents.intent import (
    ALL_TOOLS,
    analyze_intent,
    extract_entities,
)


@pytest.mark.parametrize(
    "query, expected_tools",
    [
        (
            "Report physical stock for "
            "SYN-CT-00321.",
            ("inventory_lookup",),
        ),
        (
            "Investigate the transaction history "
            "of SYN-CT-00321.",
            ("stock_movement_analysis",),
        ),
        (
            "Review the recorded stock variance.",
            ("discrepancy_investigation",),
        ),
        (
            "Investigate fulfilment progress "
            "for SYN-CO-00001234.",
            ("order_status_investigation",),
        ),
        (
            "Assess the probability of delivery "
            "delay for SYN-CO-00001234.",
            ("order_delay_risk_prediction",),
        ),
        (
            "Explain the warehouse procedure "
            "for stock discrepancies.",
            ("warehouse_sop_retrieval",),
        ),
        (
            "Describe the standard operating "
            "procedures for inventory counting.",
            ("warehouse_sop_retrieval",),
        ),
        (
            "Check inventory and movement history "
            "for SYN-CT-00321.",
            (
                "inventory_lookup",
                "stock_movement_analysis",
            ),
        ),
        (
            "Check fulfilment progress and "
            "delay risk for SYN-CO-00001234.",
            (
                "order_status_investigation",
                "order_delay_risk_prediction",
            ),
        ),
        (
            "Show inventory for SYN-CT-00321 "
            "in SYN-WH-002.",
            ("inventory_lookup",),
        ),
        (
            "Investigate "
            "SYN-DISC-SYN-CC-00001234-001.",
            ("discrepancy_investigation",),
        ),
        (
            "Explain SOP-INV-003.",
            ("warehouse_sop_retrieval",),
        ),
    ],
)
def test_operational_intent(
    query,
    expected_tools,
):

    result = analyze_intent(query)

    assert result.candidate_tools == expected_tools


@pytest.mark.parametrize(
    "query",
    [
        "Hello",

        "Help me understand what happened.",

        "Compare inventory levels across warehouses.",

        "Why are orders consistently delayed?",

        "Recommend a strategy to improve inventory.",

        "Show inventory for SYN-CT-00321 "
        "and also explain the relevant warehouse SOP.",
    ],
)
def test_uncertain_intent_retains_tools(query):

    result = analyze_intent(query)

    assert result.confidence == "low"

    assert result.candidate_tools == ALL_TOOLS


def test_extract_material_identifier():

    result = extract_entities(
        "Show stock for syn-ct-00321."
    )

    assert result.skus == (
        "SYN-CT-00321",
    )


def test_extract_order_identifier():

    result = extract_entities(
        "Investigate SYN-CO-00001234."
    )

    assert result.call_off_numbers == (
        "SYN-CO-00001234",
    )


def test_extract_discrepancy_identifier():

    result = extract_entities(
        "Investigate "
        "SYN-DISC-SYN-CC-00001234-001."
    )

    assert result.discrepancy_references == (
        "SYN-DISC-SYN-CC-00001234-001",
    )


def test_extract_warehouse_identifier():

    result = extract_entities(
        "Check inventory in SYN-WH-002."
    )

    assert result.warehouse_codes == (
        "SYN-WH-002",
    )


def test_extract_document_identifier():

    result = extract_entities(
        "Explain sop-inv-003."
    )

    assert result.document_ids == (
        "SOP-INV-003",
    )


def test_extract_movement_identifier():

    result = extract_entities(
        "Investigate SYN-MOV-000069190."
    )

    assert result.movement_references == (
        "SYN-MOV-000069190",
    )


def test_multiple_material_identifiers():

    result = extract_entities(
        "Compare SYN-CT-00321 and SYN-CT-00322."
    )

    assert result.skus == (
        "SYN-CT-00321",
        "SYN-CT-00322",
    )


def test_duplicate_entities_removed():

    result = extract_entities(
        "Check SYN-CT-00321 and "
        "check SYN-CT-00321 again."
    )

    assert result.skus == (
        "SYN-CT-00321",
    )


def test_order_not_classified_as_material():

    result = extract_entities(
        "SYN-CO-00001234"
    )

    assert result.skus == ()

    assert len(
        result.call_off_numbers
    ) == 1


def test_no_entities():

    result = extract_entities(
        "Explain warehouse operations."
    )

    assert result.skus == ()

    assert result.call_off_numbers == ()

    assert result.discrepancy_references == ()


@pytest.mark.parametrize(
    "query",
    ["", "   ", None],
)
def test_invalid_query(query):

    with pytest.raises(ValueError):

        analyze_intent(query)
