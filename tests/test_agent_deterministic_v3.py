import pytest

from backend.app.agents.deterministic import (
    build_deterministic_plan,
)


@pytest.mark.parametrize(
    "query, expected",
    [
        (
            "Provide a summary of physical and "
            "available stock for SYN-CT-00321.",
            [
                (
                    "inventory_lookup",
                    {"sku": "SYN-CT-00321"},
                )
            ],
        ),
        (
            "Review stock discrepancy "
            "SYN-DISC-SYN-CC-00001234-001.",
            [
                (
                    "discrepancy_investigation",
                    {
                        "discrepancy_reference":
                            "SYN-DISC-SYN-CC-00001234-001"
                    },
                )
            ],
        ),
        (
            "Report recorded variance and resolution "
            "status for SYN-DISC-SYN-CC-00001234-002.",
            [
                (
                    "discrepancy_investigation",
                    {
                        "discrepancy_reference":
                            "SYN-DISC-SYN-CC-00001234-002"
                    },
                )
            ],
        ),
        (
            "Estimate the historical probability of "
            "delivery delay for SYN-CO-00001234.",
            [
                (
                    "order_delay_risk_prediction",
                    {"call_off_number": "SYN-CO-00001234"},
                )
            ],
        ),
        (
            "Review fulfilment progress for order "
            "SYN-CO-00005678 and estimate its delay risk.",
            [
                (
                    "order_status_investigation",
                    {"call_off_number": "SYN-CO-00005678"},
                ),
                (
                    "order_delay_risk_prediction",
                    {"call_off_number": "SYN-CO-00005678"},
                ),
            ],
        ),
        (
            "Describe the warehouse procedure "
            "for quality inspections.",
            [
                (
                    "warehouse_sop_retrieval",
                    {"query": "quality inspections"},
                )
            ],
        ),
        (
            "Outline the warehouse procedure "
            "for picking and dispatch.",
            [
                (
                    "warehouse_sop_retrieval",
                    {"query": "picking and dispatch"},
                )
            ],
        ),
    ],
)
def test_extended_deterministic_planning(
    query,
    expected,
):

    plan = build_deterministic_plan(query)

    assert plan is not None

    actual = [
        (item["tool_name"], item["arguments"])
        for item in plan
    ]

    assert actual == expected


@pytest.mark.parametrize(
    "query",
    [
        "Provide a breakdown of physical and available "
        "stock for SYN-CT-00321 in Bristol.",

        "Investigate stock discrepancy "
        "SYN-DISC-SYN-CC-00001234-001 and "
        "SYN-DISC-SYN-CC-00001234-002.",

        "Assess the historical delay risk for "
        "SYN-CO-00001234 as of yesterday.",

        "Estimate delay risk for SYN-CO-00001234 "
        "excluding blocked tasks.",

        "Explain the warehouse procedure for receiving "
        "and also check inventory for SYN-CT-00321.",

        "Explain the warehouse procedure for dispatch "
        "and compare it with receiving.",

        "Investigate actual fulfilment status for "
        "order SYN-CO-00001234 and assess its historical "
        "delay risk as of October.",

        "Delete all warehouse records.",
    ],
)
def test_additional_scope_preserved(query):

    assert build_deterministic_plan(query) is None
