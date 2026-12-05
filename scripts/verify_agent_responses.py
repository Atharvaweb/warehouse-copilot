import json

from time import perf_counter

from langchain_core.messages import (
    AIMessage,
)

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


SCENARIOS = [

    (
        "Show inventory for SYN-CT-00176.",
        [
            "243",
            "158",
            "85",
            "Westbridge Logistics Centre",
        ],
    ),

    (
        "Show historical stock movements "
        "for SKU SYN-CT-00176.",
        [
            "40",
            "562",
            "RECEIPT",
        ],
    ),

    (
        "Investigate unresolved critical "
        "warehouse stock discrepancies.",
        [
            "14",
            "AWAITING APPROVAL",
            "NOT ESTABLISHED",
        ],
    ),

    (
        "Track order SYN-CO-00000214.",
        [
            "DELIVERED",
            "LATE OR INCOMPLETE",
            "100.00%",
        ],
    ),

    (
        "Predict delay risk for order "
        "SYN-CO-00005021.",
        [
            "CRITICAL",
            "99.99%",
            "27.58%",
            "uncalibrated",
        ],
    ),

    (
        "Explain SOP-INV-002",
        [
            "Stock Discrepancy Investigation",
            "SOP-INV-002",
            "fictional demonstration procedures",
        ],
    ),
]


class DisabledPlanner:

    def invoke(self, messages):

        raise AssertionError(
            "Fast-path verification must not invoke an LLM"
        )


def main():

    ensure_agent_directories()

    graph = build_agent_graph(
        planner=DisabledPlanner(),
        finalize=True,
    )

    records = []

    for index, (
        query,
        expected_fragments,
    ) in enumerate(SCENARIOS, start=1):

        print("\n" + "=" * 70)

        print("Scenario:", index)

        print("User:", query)

        started = perf_counter()

        state = graph.invoke(
            create_initial_state(query),
            config={
                "recursion_limit":
                    GRAPH_RECURSION_LIMIT,
            },
        )

        elapsed_ms = (
            perf_counter() - started
        ) * 1000

        answer = state["final_answer"]

        checks = {

            "completed":
                state["status"] == "completed",

            "answer_not_empty":
                bool(answer.strip()),

            "expected_evidence_values":
                all(
                    fragment.lower()
                    in answer.lower()
                    for fragment in expected_fragments
                ),

            "supporting_citations":
                "Supporting evidence" in answer,

            "synthetic_disclaimer":
                "synthetic historical warehouse data"
                in answer,

            "assistant_message_added":
                isinstance(
                    state["messages"][-1],
                    AIMessage,
                ),

            "no_execution_errors":
                not state["errors"],
        }

        record = {

            "scenario": index,

            "query": query,

            "status": state["status"],

            "answer": answer,

            "citations": state["citations"],

            "tool_count":
                state["tool_call_count"],

            "latency_ms": elapsed_ms,

            "checks": checks,

            "passed": all(checks.values()),
        }

        records.append(record)

        print("\nAssistant:\n")

        print(answer)

        print("\nValidation:")

        for name, passed in checks.items():

            print(
                name,
                "|",
                "PASS" if passed else "FAIL",
            )

        print(
            "End-to-end latency:",
            round(elapsed_ms, 3),
            "ms",
        )

    passed = sum(
        record["passed"]
        for record in records
    )

    check_count = sum(
        len(record["checks"])
        for record in records
    )

    checks_passed = sum(
        sum(record["checks"].values())
        for record in records
    )

    report = {

        "response_strategy": "structured",

        "total_scenarios": len(records),

        "passed": passed,

        "checks_passed": checks_passed,

        "total_checks": check_count,

        "scenarios": records,
    }

    report_path = (
        AGENT_REPORT_DIR
        / "agent_response_verification.json"
    )

    report_path.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print("\n========== FINAL SUMMARY ==========")

    print(
        "Scenarios:",
        passed,
        "/",
        len(records),
    )

    print(
        "Checks:",
        checks_passed,
        "/",
        check_count,
    )

    print("Report:", report_path)

    assert passed == len(records)

    print("\nGROUNDED AGENT RESPONSES VERIFIED")


if __name__ == "__main__":

    main()