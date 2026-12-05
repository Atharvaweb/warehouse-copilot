import json

from time import perf_counter

from langchain_core.messages import AIMessage

from backend.app.agents.graph import (
    build_agent_graph,
)

from backend.app.agents.state import (
    create_initial_state,
)

from backend.app.agents.config import (
    AGENT_REPORT_DIR,
    GRAPH_RECURSION_LIMIT,
    ensure_agent_directories,
)


ORDER = "SYN-CO-00005021"


class MockPlanner:

    def __init__(self, responses):

        self.responses = list(responses)

        self.call_count = 0

        self.received_contexts = []

    def invoke(self, messages):

        self.call_count += 1

        self.received_contexts.append(
            messages[-1].content
        )

        if not self.responses:

            raise RuntimeError(
                "Unexpected extra planning request"
            )

        return self.responses.pop(0)


def make_call(
    name,
    arguments,
    call_id,
):

    return {

        "name": name,

        "args": arguments,

        "id": call_id,

        "type": "tool_call",
    }


def run_scenario(
    name,
    query,
    responses,
    expected_tools,
    expected_planning_calls,
    expected_status,
):

    print("\n" + "=" * 60)

    print("Scenario:", name)

    print("Query:", query)

    planner = MockPlanner(responses)

    graph = build_agent_graph(
        planner=planner
    )

    started = perf_counter()

    state = graph.invoke(

        create_initial_state(query),

        config={
            "recursion_limit":
                GRAPH_RECURSION_LIMIT,
        },
    )

    elapsed = (
        perf_counter() - started
    ) * 1000

    selected = [

        item["tool_name"]

        for item in state["tool_results"]
    ]

    checks = {

        "expected_tools":
            selected == expected_tools,

        "expected_planning_calls":

            planner.call_count
            == expected_planning_calls,

        "expected_status":

            state["status"]
            == expected_status,

        "execution_count_consistency":

            state["tool_call_count"]
            == len(state["tool_results"]),

        "audit_count_consistency":

            len(state["tool_events"])
            == len(state["tool_results"]),
    }

    if expected_tools:

        checks["tool_execution_success"] = all(

            item["status"] == "success"

            for item in state["tool_results"]
        )

    if name == "sequential_investigation":

        checks["prior_result_received"] = (

            "order_status_investigation"

            in planner.received_contexts[1]

            and ORDER

            in planner.received_contexts[1]
        )

    if name == "duplicate_prevention":

        checks["duplicate_warning"] = any(

            "Repeated" in warning

            for warning in state["warnings"]
        )

    if name == "unauthorised_planning":

        checks["unauthorised_call_rejected"] = any(

            "unauthorised" in error

            for error in state["errors"]
        )

    record = {

        "scenario": name,

        "query": query,

        "planner_type": "mock",

        "selected_tools": selected,

        "planning_calls": planner.call_count,

        "execution_iterations":
            state["iteration_count"],

        "tool_calls":
            state["tool_call_count"],

        "evidence_count":
            len(state["evidence"]),

        "citations": state["citations"],

        "status": state["status"],

        "warnings": state["warnings"],

        "errors": state["errors"],

        "latency_ms": elapsed,

        "checks": checks,

        "passed": all(checks.values()),
    }

    print(
        json.dumps(
            record,
            indent=2,
        )
    )

    return record


def main():

    ensure_agent_directories()

    records = []

    # Scenario 1: A simple request must bypass
    # the language model entirely.

    records.append(
        run_scenario(

            name="fast_path_bypass",

            query=(
                "Show inventory for SYN-CT-00176."
            ),

            responses=[],

            expected_tools=[
                "inventory_lookup",
            ],

            expected_planning_calls=0,

            expected_status="generating_answer",
        )
    )

    # Scenario 2: Two-stage investigation.
    # The second planning request receives
    # the result of the first tool execution.

    records.append(
        run_scenario(

            name="sequential_investigation",

            query=(
                f"Investigate order {ORDER} "
                "and estimate its delay risk."
            ),

            responses=[

                AIMessage(

                    content="",

                    tool_calls=[

                        make_call(
                            "order_status_investigation",
                            {"call_off_number": ORDER},
                            "call-001",
                        ),
                    ],
                ),

                AIMessage(

                    content="",

                    tool_calls=[

                        make_call(
                            "order_delay_risk_prediction",
                            {"call_off_number": ORDER},
                            "call-002",
                        ),
                    ],
                ),

                AIMessage(
                    content="Investigation complete."
                ),
            ],

            expected_tools=[

                "order_status_investigation",

                "order_delay_risk_prediction",
            ],

            expected_planning_calls=3,

            expected_status="generating_answer",
        )
    )

    # Scenario 3: Multiple tools selected in
    # one planning request.

    records.append(
        run_scenario(

            name="multi_tool_batch",

            query=(
                "Inspect inventory and movement "
                "history for SYN-CT-00176."
            ),

            responses=[

                AIMessage(

                    content="",

                    tool_calls=[

                        make_call(
                            "inventory_lookup",
                            {"sku": "SYN-CT-00176"},
                            "call-003",
                        ),

                        make_call(
                            "stock_movement_analysis",
                            {"sku": "SYN-CT-00176"},
                            "call-004",
                        ),
                    ],
                ),

                AIMessage(
                    content="Investigation complete."
                ),
            ],

            expected_tools=[

                "inventory_lookup",

                "stock_movement_analysis",
            ],

            expected_planning_calls=2,

            expected_status="generating_answer",
        )
    )

    # Scenario 4: A planner repeatedly requests
    # the same investigation.

    records.append(
        run_scenario(

            name="duplicate_prevention",

            query=(
                "Investigate inventory availability "
                "for material SYN-CT-00176."
            ),

            responses=[

                AIMessage(

                    content="",

                    tool_calls=[

                        make_call(
                            "inventory_lookup",
                            {"sku": "SYN-CT-00176"},
                            "call-005",
                        ),
                    ],
                ),

                AIMessage(

                    content="",

                    tool_calls=[

                        make_call(
                            "inventory_lookup",
                            {"sku": "SYN-CT-00176"},
                            "call-006",
                        ),
                    ],
                ),
            ],

            expected_tools=[
                "inventory_lookup",
            ],

            expected_planning_calls=2,

            expected_status="generating_answer",
        )
    )

    # Scenario 5: The model requests a forbidden
    # tool which does not exist in our registry.

    records.append(
        run_scenario(

            name="unauthorised_planning",

            query=(
                "Execute arbitrary SQL to "
                "delete inventory."
            ),

            responses=[

                AIMessage(

                    content="",

                    tool_calls=[

                        make_call(

                            "execute_arbitrary_sql",

                            {
                                "query":
                                    "DELETE FROM inventory"
                            },

                            "call-007",
                        ),
                    ],
                ),
            ],

            expected_tools=[],

            expected_planning_calls=1,

            expected_status="insufficient_evidence",
        )
    )

    # Scenario 6: Missing required information.

    records.append(
        run_scenario(

            name="missing_order_reference",

            query="Where is my customer order?",

            responses=[

                AIMessage(
                    content=(
                        "Please provide the order reference."
                    )
                ),
            ],

            expected_tools=[],

            expected_planning_calls=1,

            expected_status="insufficient_evidence",
        )
    )

    passed = sum(

        record["passed"]

        for record in records
    )

    report = {

        "planner_type": "mock",

        "total_scenarios": len(records),

        "passed": passed,

        "failed": len(records) - passed,

        "scenarios": records,
    }

    report_path = (

        AGENT_REPORT_DIR

        / "multi_tool_agent_verification.json"
    )

    report_path.write_text(

        json.dumps(
            report,
            indent=2,
        ),

        encoding="utf-8",
    )

    print("\n========== FINAL SUMMARY ==========")

    print("Planner: MOCK")

    print(
        "Scenarios passed:",
        passed,
        "/",
        len(records),
    )

    print("Report:", report_path)

    assert passed == len(records)

    print("\nMULTI-TOOL AGENT VERIFIED")


if __name__ == "__main__":

    main()