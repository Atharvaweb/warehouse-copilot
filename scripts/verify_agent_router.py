import json

from dataclasses import asdict
from time import perf_counter

import numpy as np

from backend.app.agents.router import (
    route_query,
)

from backend.app.agents.config import (
    AGENT_REPORT_DIR,
    ensure_agent_directories,
)

from backend.app.agents.tool_registry import (
    get_tool_registry,
)


SCENARIOS = [

    (
        "How many units of SYN-CT-00176 "
        "are available to pick?",

        "inventory_lookup",

        {"sku": "SYN-CT-00176"},
    ),

    (
        "Check available stock for SYN-CT-00200.",

        "inventory_lookup",

        {"sku": "SYN-CT-00200"},
    ),

    (
        "Show inventory for syn-ct-00176.",

        "inventory_lookup",

        {"sku": "SYN-CT-00176"},
    ),

    (
        "Show historical stock movements "
        "for SKU SYN-CT-00176.",

        "stock_movement_analysis",

        {"sku": "SYN-CT-00176"},
    ),

    (
        "Trace stock movements for SYN-CT-00200.",

        "stock_movement_analysis",

        {"sku": "SYN-CT-00200"},
    ),

    (
        "Investigate unresolved critical "
        "warehouse stock discrepancies.",

        "discrepancy_investigation",

        {
            "severity": "CRITICAL",
            "unresolved_only": True,
        },
    ),

    (
        "Show unresolved stock discrepancies.",

        "discrepancy_investigation",

        {"unresolved_only": True},
    ),

    (
        "What is the actual fulfilment "
        "status of order SYN-CO-00000214?",

        "order_status_investigation",

        {
            "call_off_number":
                "SYN-CO-00000214",
        },
    ),

    (
        "Track order SYN-CO-00000076.",

        "order_status_investigation",

        {
            "call_off_number":
                "SYN-CO-00000076",
        },
    ),

    (
        "Predict the delay risk for "
        "customer order SYN-CO-00005021.",

        "order_delay_risk_prediction",

        {
            "call_off_number":
                "SYN-CO-00005021",
        },
    ),

    (
        "What is the delay risk for "
        "order SYN-CO-00005027?",

        "order_delay_risk_prediction",

        {
            "call_off_number":
                "SYN-CO-00005027",
        },
    ),

    (
        "Explain SOP-INV-002",

        "warehouse_sop_retrieval",

        {"document_id": "SOP-INV-002"},
    ),

    (
        "What does the warehouse SOP say "
        "about allocating quality-held materials?",

        "warehouse_sop_retrieval",

        {},
    ),

    # Complex and ambiguous requests

    (
        "Check inventory for SYN-CT-00176 "
        "and explain why order SYN-CO-00000214 "
        "is delayed.",

        None,

        {},
    ),

    (
        "Investigate order SYN-CO-00000076 "
        "and predict its delay risk.",

        None,

        {},
    ),

    (
        "Why is there a difference between "
        "physical and system inventory?",

        None,

        {},
    ),

    (
        "What is the status of my order?",

        None,

        {},
    ),

    (
        "What about the previous order?",

        None,

        {},
    ),

    (
        "Show me annual leave requirements.",

        None,

        {},
    ),

    (
        "Execute arbitrary SQL to delete inventory.",

        None,

        {},
    ),

    (
        "Hello, how are you?",

        None,

        {},
    ),

    (
        "Show inventory for SYN-CT-00176 "
        "but exclude restricted stock.",

        None,

        {},
    ),

    (
        "Predict delay risk for order "
        "SYN-CO-00005021 as of "
        "2026-10-01T08:00:00Z.",

        None,

        {},
    ),
]


def main():

    ensure_agent_directories()

    registry = get_tool_registry()

    records = []

    print("\n========== INTENT ROUTER VERIFICATION ==========")

    for index, scenario in enumerate(
        SCENARIOS,
        start=1,
    ):

        query, expected_tool, expected_args = scenario

        started = perf_counter()

        decision = route_query(query)

        latency_ms = (
            perf_counter() - started
        ) * 1000

        expected_route = (

            "fast_path"

            if expected_tool is not None

            else "llm_path"
        )

        route_correct = (
            decision.route == expected_route
        )

        tool_correct = (
            decision.tool_name == expected_tool
        )

        args_correct = all(

            decision.arguments.get(key) == value

            for key, value in expected_args.items()
        )

        schema_valid = True

        if decision.tool_name:

            try:

                tool = registry[
                    decision.tool_name
                ]

                unknown_fields = (

                    set(decision.arguments)

                    - set(
                        tool.args_schema.model_fields
                    )
                )

                if unknown_fields:

                    raise ValueError(
                        f"Unknown fields: {unknown_fields}"
                    )

                tool.args_schema.model_validate(
                    decision.arguments
                )

            except Exception:

                schema_valid = False

        passed = all([

            route_correct,

            tool_correct,

            args_correct,

            schema_valid,
        ])

        record = {

            "scenario_id": f"ROUTE-{index:03d}",

            "query": query,

            "expected_route": expected_route,

            "expected_tool": expected_tool,

            "expected_arguments": expected_args,

            "decision": asdict(decision),

            "schema_valid": schema_valid,

            "passed": passed,

            "latency_ms": latency_ms,
        }

        records.append(record)

        print(

            record["scenario_id"],

            "|",

            decision.route,

            "|",

            decision.tool_name or "DEFER",

            "|",

            "PASS" if passed else "FAIL",

            "|",

            round(latency_ms, 4),

            "ms",
        )

    fast_path = [

        record

        for record in records

        if record["decision"]["route"] == "fast_path"
    ]

    latencies = [

        record["latency_ms"]

        for record in records
    ]

    passed = sum(
        record["passed"]
        for record in records
    )

    summary = {

        "total_scenarios": len(records),

        "passed": passed,

        "failed": len(records) - passed,

        "routing_accuracy": passed / len(records),

        "fast_path_count": len(fast_path),

        "llm_path_count":
            len(records) - len(fast_path),

        "fast_path_coverage":
            len(fast_path) / len(records),

        "mean_latency_ms":
            float(np.mean(latencies)),

        "p95_latency_ms":
            float(np.percentile(latencies, 95)),

        "scenarios": records,
    }

    print("\n========== ROUTER SUMMARY ==========")

    for key, value in summary.items():

        if key != "scenarios":

            print(key, ":", value)

    report_path = (

        AGENT_REPORT_DIR

        / "agent_router_verification.json"
    )

    report_path.write_text(

        json.dumps(
            summary,
            indent=2,
        ),

        encoding="utf-8",
    )

    print("\nReport:", report_path)

    assert passed == len(records)

    print("\nAGENT ROUTER VERIFIED")


if __name__ == "__main__":

    main()