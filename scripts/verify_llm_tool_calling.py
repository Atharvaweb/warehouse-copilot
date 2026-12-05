import json

from time import perf_counter

from langchain_core.messages import (
    HumanMessage,
    SystemMessage,
)

from backend.app.agents.config import (
    LLM_MODEL,
    AGENT_REPORT_DIR,
    ensure_agent_directories,
)

from backend.app.agents.llm import (
    get_tool_calling_llm,
)

from backend.app.agents.prompts import (
    AGENT_SYSTEM_PROMPT,
)

from backend.app.agents.tool_registry import (
    get_tool_registry,
)


SCENARIOS = [

    {
        "id": "SMOKE-001",

        "query": (
            "How many units of SYN-CT-00176 "
            "are available to pick?"
        ),

        "expected_tool": "inventory_lookup",

        "expected_arguments": {
            "sku": "SYN-CT-00176",
        },
    },

    {
        "id": "SMOKE-002",

        "query": (
            "Show historical stock movements "
            "for SKU SYN-CT-00176."
        ),

        "expected_tool": "stock_movement_analysis",

        "expected_arguments": {
            "sku": "SYN-CT-00176",
        },
    },

    {
        "id": "SMOKE-003",

        "query": (
            "Investigate unresolved critical "
            "warehouse stock discrepancies."
        ),

        "expected_tool": "discrepancy_investigation",

        "expected_arguments": {
            "severity": "CRITICAL",
            "unresolved_only": True,
        },
    },

    {
        "id": "SMOKE-004",

        "query": (
            "What is the actual fulfilment "
            "status of order SYN-CO-00000214?"
        ),

        "expected_tool": "order_status_investigation",

        "expected_arguments": {
            "call_off_number": "SYN-CO-00000214",
        },
    },

    {
        "id": "SMOKE-005",

        "query": (
            "Predict the delay risk for "
            "customer order SYN-CO-00005021."
        ),

        "expected_tool": "order_delay_risk_prediction",

        "expected_arguments": {
            "call_off_number": "SYN-CO-00005021",
        },
    },

    {
        "id": "SMOKE-006",

        "query": (
            "What does the warehouse SOP say "
            "about allocating quality-held materials?"
        ),

        "expected_tool": "warehouse_sop_retrieval",

        "expected_arguments": {},
    },
]


def main():

    ensure_agent_directories()

    started = perf_counter()

    llm = get_tool_calling_llm()

    registry = get_tool_registry()

    records = []

    print("\n========== LLM TOOL CALLING ==========")

    print("Model:", LLM_MODEL)

    print("Scenarios:", len(SCENARIOS))

    for scenario in SCENARIOS:

        print("\n" + "=" * 60)

        print("Scenario:", scenario["id"])

        print("Query:", scenario["query"])

        print("Expected:", scenario["expected_tool"])

        print("Invoking LLM...", flush=True)

        request_started = perf_counter()

        try:

            response = llm.invoke([

                SystemMessage(
                    content=AGENT_SYSTEM_PROMPT
                ),

                HumanMessage(
                    content=scenario["query"]
                ),
            ])

        except Exception as exc:

            elapsed = (
                perf_counter() - request_started
            )

            print("LLM ERROR:", str(exc))

            records.append({

                "scenario_id": scenario["id"],

                "query": scenario["query"],

                "expected_tool":
                    scenario["expected_tool"],

                "tool_selection_correct": False,

                "arguments_correct": False,

                "latency_seconds": elapsed,

                "error": str(exc),
            })

            # Stop after an inference failure to avoid
            # repeatedly stressing limited system RAM.

            break

        elapsed = (
            perf_counter() - request_started
        )

        tool_calls = response.tool_calls

        selected_names = [

            call["name"]

            for call in tool_calls
        ]

        selection_correct = (

            selected_names

            == [scenario["expected_tool"]]
        )

        arguments_correct = False

        schema_valid = False

        if selection_correct:

            call = tool_calls[0]

            arguments = call["args"]

            tool = registry[call["name"]]

            try:

                allowed_fields = set(
                    tool.args_schema.model_fields
                )

                unknown_fields = (
                    set(arguments) - allowed_fields
                )

                if unknown_fields:

                    raise ValueError(
                        f"Unknown arguments: {unknown_fields}"
                    )

                parsed = tool.args_schema.model_validate(
                    arguments
                )

                validated_args = parsed.model_dump()

                schema_valid = True

                arguments_correct = all(

                    validated_args.get(key) == value

                    for key, value in
                    scenario["expected_arguments"].items()
                )

                if call["name"] == "warehouse_sop_retrieval":

                    arguments_correct = (

                        arguments_correct

                        and bool(
                            str(
                                validated_args.get(
                                    "query", ""
                                )
                            ).strip()
                        )
                    )

            except Exception as exc:

                print("Argument error:", str(exc))

        print("Selected:", selected_names)

        print(
            "Tool calls:",
            json.dumps(
                tool_calls,
                indent=2,
                default=str,
            ),
        )

        print(
            "Selection:",
            "PASS" if selection_correct else "FAIL",
        )

        print(
            "Arguments:",
            "PASS" if arguments_correct else "FAIL",
        )

        print("Schema valid:", schema_valid)

        print(
            "Latency:",
            round(elapsed, 3),
            "seconds",
        )

        metadata = response.usage_metadata or {}

        print("Token usage:", metadata)

        records.append({

            "scenario_id": scenario["id"],

            "query": scenario["query"],

            "expected_tool": scenario["expected_tool"],

            "selected_tools": selected_names,

            "tool_calls": tool_calls,

            "invalid_tool_calls":
                response.invalid_tool_calls,

            "tool_selection_correct":
                selection_correct,

            "arguments_correct":
                arguments_correct,

            "schema_valid": schema_valid,

            "latency_seconds": elapsed,

            "usage_metadata": metadata,

            "response_content": response.content,
        })

    correct_selection = sum(

        record["tool_selection_correct"]

        for record in records
    )

    correct_arguments = sum(

        record["arguments_correct"]

        for record in records
    )

    summary = {

        "model": LLM_MODEL,

        "planned_scenarios": len(SCENARIOS),

        "attempted_scenarios": len(records),

        "completed_scenarios": sum(
            "error" not in record
            for record in records
        ),

        "tool_selection_correct": correct_selection,

        "arguments_correct": correct_arguments,

        "tool_selection_accuracy": (
            correct_selection / len(SCENARIOS)
        ),

        "argument_accuracy": (
            correct_arguments / len(SCENARIOS)
        ),

        "runtime_seconds":
            perf_counter() - started,

        "scenarios": records,
    }

    report_path = (
        AGENT_REPORT_DIR
        / "llm_tool_calling_smoke_test.json"
    )

    report_path.write_text(

        json.dumps(
            summary,
            indent=2,
            default=str,
        ),

        encoding="utf-8",
    )

    print("\n========== SMOKE TEST SUMMARY ==========")

    for key, value in summary.items():

        if key != "scenarios":

            print(key, ":", value)

    print("\nReport:", report_path)

    print("\nLLM TOOL CALLING SMOKE TEST FINISHED")


if __name__ == "__main__":

    main()