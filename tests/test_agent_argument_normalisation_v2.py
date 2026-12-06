import pytest

from backend.app.agents.arguments import (
    normalize_tool_arguments,
)


@pytest.mark.parametrize(
    "tool_name, field, placeholder",
    [
        (
            "inventory_lookup",
            "warehouse",
            {},
        ),
        (
            "inventory_lookup",
            "category",
            "null",
        ),
        (
            "inventory_lookup",
            "search",
            "none",
        ),
        (
            "stock_movement_analysis",
            "movement_type",
            {},
        ),
        (
            "stock_movement_analysis",
            "start_at",
            "null",
        ),
        (
            "stock_movement_analysis",
            "end_at",
            "NONE",
        ),
        (
            "stock_movement_analysis",
            "batch_number",
            {},
        ),
        (
            "discrepancy_investigation",
            "warehouse",
            {},
        ),
        (
            "discrepancy_investigation",
            "severity",
            "null",
        ),
        (
            "discrepancy_investigation",
            "status",
            "none",
        ),
        (
            "discrepancy_investigation",
            "root_cause_code",
            {},
        ),
        (
            "order_delay_risk_prediction",
            "as_of",
            "null",
        ),
        (
            "order_delay_risk_prediction",
            "as_of",
            {},
        ),
        (
            "warehouse_sop_retrieval",
            "domain",
            "none",
        ),
        (
            "warehouse_sop_retrieval",
            "document_id",
            {},
        ),
    ],
)
def test_optional_placeholder_removed(
    tool_name,
    field,
    placeholder,
):

    arguments = {
        field: placeholder
    }

    normalized, corrections = (
        normalize_tool_arguments(
            tool_name,
            arguments,
        )
    )

    assert field not in normalized

    assert len(corrections) == 1

    # The input must not be mutated.
    assert arguments[field] == placeholder


@pytest.mark.parametrize(
    "tool_name, arguments",
    [
        (
            "inventory_lookup",
            {
                "sku": "SYN-CT-00001",
                "warehouse": "SYN-WH-001",
                "limit": 20,
                "offset": 0,
                "include_zero_stock": False,
            },
        ),
        (
            "stock_movement_analysis",
            {
                "sku": "SYN-CT-00001",
                "movement_type": "RECEIPT",
                "limit": 10,
            },
        ),
        (
            "discrepancy_investigation",
            {
                "severity": "CRITICAL",
                "unresolved_only": True,
            },
        ),
        (
            "order_status_investigation",
            {
                "call_off_number": "null",
            },
        ),
        (
            "order_delay_risk_prediction",
            {
                "call_off_number": "null",
            },
        ),
        (
            "warehouse_sop_retrieval",
            {
                "query": {},
            },
        ),
        (
            "order_delay_risk_prediction",
            {
                "call_off_number":
                    "SYN-CO-00005021",

                "as_of":
                    "2026-10-06T21:02:27Z",
            },
        ),
    ],
)
def test_valid_or_required_fields_preserved(
    tool_name,
    arguments,
):

    normalized, corrections = (
        normalize_tool_arguments(
            tool_name,
            arguments,
        )
    )

    assert normalized == arguments

    assert corrections == []


def test_multiple_placeholders():

    normalized, corrections = (
        normalize_tool_arguments(

            "stock_movement_analysis",

            {
                "sku": "SYN-CT-00001",
                "warehouse": {},
                "movement_type": "null",
                "start_at": "none",
                "limit": 20,
                "offset": 0,
            },
        )
    )

    assert normalized == {
        "sku": "SYN-CT-00001",
        "limit": 20,
        "offset": 0,
    }

    assert len(corrections) == 3


def test_normalisation_idempotency():

    arguments = {
        "warehouse": {},
        "sku": "SYN-CT-00001",
    }

    first, first_corrections = (
        normalize_tool_arguments(
            "inventory_lookup",
            arguments,
        )
    )

    second, second_corrections = (
        normalize_tool_arguments(
            "inventory_lookup",
            first,
        )
    )

    assert first == second

    assert len(first_corrections) == 1

    assert second_corrections == []


def test_unknown_tool_not_modified():

    arguments = {
        "warehouse": "null",
    }

    normalized, corrections = (
        normalize_tool_arguments(
            "unknown_tool",
            arguments,
        )
    )

    assert normalized == arguments

    assert corrections == []


def test_invalid_argument_container():

    with pytest.raises(ValueError):

        normalize_tool_arguments(
            "inventory_lookup",
            [],
        )


def test_live_baseline_prediction_failure_replay():

    # Actual malformed argument observed in DEV-011.

    original = {
        "call_off_number":
            "SYN-CO-00005945",

        "as_of": "null",
    }

    normalized, corrections = (
        normalize_tool_arguments(
            "order_delay_risk_prediction",
            original,
        )
    )

    assert normalized == {
        "call_off_number":
            "SYN-CO-00005945",
    }

    assert len(corrections) == 1
@pytest.mark.parametrize(
    "tool_name",
    [
        "inventory_lookup",
        "stock_movement_analysis",
        "discrepancy_investigation",
    ],
)
@pytest.mark.parametrize(
    "placeholder",
    ["null", "none", {}],
)
def test_pagination_placeholders(
    tool_name,
    placeholder,
):
    normalized, corrections = normalize_tool_arguments(
        tool_name,
        {
            "limit": placeholder,
            "offset": placeholder,
        },
    )

    assert normalized == {}
    assert len(corrections) == 2


def test_valid_pagination_preserved():
    arguments = {
        "limit": 20,
        "offset": 0,
    }

    normalized, corrections = normalize_tool_arguments(
        "stock_movement_analysis",
        arguments,
    )

    assert normalized == arguments
    assert corrections == []


def test_invalid_pagination_not_hidden():
    arguments = {
        "limit": -10,
        "offset": "invalid",
    }

    normalized, corrections = normalize_tool_arguments(
        "stock_movement_analysis",
        arguments,
    )

    assert normalized == arguments
    assert corrections == []


def test_sop_top_k_placeholder():
    normalized, corrections = normalize_tool_arguments(
        "warehouse_sop_retrieval",
        {
            "query": "Cycle counting",
            "top_k": "null",
        },
    )

    assert normalized == {
        "query": "Cycle counting"
    }

    assert len(corrections) == 1