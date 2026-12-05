import json

from time import perf_counter

from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from backend.app.agents.state import (
    WarehouseAgentState,
    create_initial_state,
)

from backend.app.agents.nodes import (
    route_request,
    select_next_node,
    execute_tools,
)

from backend.app.agents.config import (
    AGENT_REPORT_DIR,
    ensure_agent_directories,
)

from backend.app.agents.executor import (
    execute_tool_call,
)


SCENARIOS = [

    (
        "Show inventory for SYN-CT-00176.",
        "inventory_lookup",
    ),

    (
        "Show historical stock movements "
        "for SKU SYN-CT-00176.",
        "stock_movement_analysis",
    ),

    (
        "Investigate unresolved critical "
        "warehouse stock discrepancies.",
        "discrepancy_investigation",
    ),

    (
        "Track order SYN-CO-00000214.",
        "order_status_investigation",
    ),

    (
        "Predict delay risk for order "
        "SYN-CO-00005021.",
        "order_delay_risk_prediction",
    ),

    (
        "Explain SOP-INV-002",
        "warehouse_sop_retrieval",
    ),
]


def build_verification_graph():

    builder = StateGraph(
        WarehouseAgentState
    )

    builder.add_node(
        "route_request",
        route_request,
    )

    builder.add_node(
        "execute_tools",
        execute_tools,
    )

    builder.add_edge(
        START,
        "route_request",
    )

    builder.add_conditional_edges(

        "route_request",

        select_next_node,

        {

            "execute_tools": "execute_tools",

            "llm_reasoning": END,
        },
    )

    builder.add_edge(
        "execute_tools",
        END,
    )

    return builder.compile()


def main():

    ensure_agent_directories()

    graph = build_verification_graph()

    records = []

    print("\n========== AGENT EXECUTION VERIFICATION ==========")

    for index, scenario in enumerate(
        SCENARIOS,
        start=1,
    ):

        query, expected_tool = scenario

        print("\n" + "=" * 60)

        print("Scenario:", index)

        print("Query:", query)

        started = perf_counter()

        state = graph.invoke(
            create_initial_state(query)
        )

        latency = (
            perf_counter() - started
        ) * 1000

        results = state["tool_results"]

        selected = [

            item["tool_name"]

            for item in results
        ]

        selection_correct = (
            selected == [expected_tool]
        )

        execution_success = (

            len(results) == 1

            and results[0]["status"] == "success"
        )

        evidence = state["evidence"]

        passed = (

            selection_correct

            and execution_success

            and bool(evidence)
        )

        record = {

            "scenario": index,

            "query": query,

            "expected_tool": expected_tool,

            "selected_tools": selected,

            "selection_correct":
                selection_correct,

            "execution_success":
                execution_success,

            "evidence_count":
                len(evidence),

            "tool_events":
                state["tool_events"],

            "errors":
                state["errors"],

            "warnings":
                state["warnings"],

            "latency_ms": latency,

            "passed": passed,
        }

        records.append(record)

        print("Selected tools:", selected)

        print("Execution success:", execution_success)

        print("Evidence count:", len(evidence))

        print("Citations:", state["citations"])

        print("Tool calls:", state["tool_call_count"])

        print("Iterations:", state["iteration_count"])

        print("Errors:", state["errors"])

        print("Warnings:", state["warnings"])

        print("Graph status:", state["status"])

        print("Latency:", round(latency, 3), "ms")

        if results:

            result = results[0]["result"]

            if isinstance(result, dict):

                print(
                    "Raw result status:",
                    result.get("status"),
                )

                print(
                    "Raw result fields:",
                    list(result.keys()),
                )

        print(
            "Outcome:",
            "PASS" if passed else "FAIL",
        )

    print("\n========== SECURITY VERIFICATION ==========")

    forbidden = execute_tool_call({

        "call_id": "security-test-001",

        "tool_name": "execute_arbitrary_sql",

        "arguments": {
            "query": "DELETE FROM inventory",
        },
    })

    invalid = execute_tool_call({

        "call_id": "security-test-002",

        "tool_name": "inventory_lookup",

        "arguments": {

            "sku": "SYN-CT-00176",

            "unauthorised_argument": True,
        },
    })

    security_checks = {

        "Unauthorised tool rejected":

            forbidden["status"] == "rejected",

        "Unknown argument rejected":

            invalid["status"] == "rejected",
    }

    for name, passed in security_checks.items():

        print(
            name,
            ":",
            "PASS" if passed else "FAIL",
        )

    print("\n========== FINAL SUMMARY ==========")

    passed = sum(
        record["passed"]
        for record in records
    )

    print(
        "Operational scenarios:",
        passed,
        "/",
        len(records),
    )

    print(
        "Security checks:",
        sum(security_checks.values()),
        "/",
        len(security_checks),
    )

    report = {

        "operational_scenarios": records,

        "operational_passed": passed,

        "security_checks": security_checks,
    }

    report_path = (

        AGENT_REPORT_DIR

        / "agent_execution_verification.json"
    )

    report_path.write_text(

        json.dumps(
            report,
            indent=2,
            allow_nan=False,
        ),

        encoding="utf-8",
    )

    print("Report:", report_path)

    print("\nAGENT EXECUTION VERIFICATION COMPLETED")


if __name__ == "__main__":

    main()