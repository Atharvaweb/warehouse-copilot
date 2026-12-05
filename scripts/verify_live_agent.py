import json

from time import perf_counter

from backend.app.agents.graph import (
    build_agent_graph,
)

from backend.app.agents.state import (
    create_initial_state,
)

from backend.app.agents.llm import (
    get_tool_calling_llm,
)

from backend.app.agents.config import (
    LLM_MODEL,
    AGENT_REPORT_DIR,
    GRAPH_RECURSION_LIMIT,
    ensure_agent_directories,
)


class MeasuredPlanner:

    def __init__(self):

        self.llm = get_tool_calling_llm()

        self.events = []

    def invoke(self, messages):

        started = perf_counter()

        print(
            "\nLLM planning request:",
            len(self.events) + 1,
            flush=True,
        )

        try:

            response = self.llm.invoke(
                messages
            )

        except BaseException as exc:

            event = {

                "status": "error",

                "error_type":
                    type(exc).__name__,

                "error": str(exc),

                "latency_seconds":
                    perf_counter() - started,
            }

            self.events.append(event)

            raise

        event = {

            "status": "success",

            "latency_seconds":
                perf_counter() - started,

            "tool_calls":
                response.tool_calls,

            "invalid_tool_calls":
                response.invalid_tool_calls,

            "content":
                response.content,

            "usage_metadata":
                response.usage_metadata,

            "response_metadata":
                response.response_metadata,
        }

        self.events.append(event)

        print(
            json.dumps(
                event,
                indent=2,
                default=str,
            ),
            flush=True,
        )

        return response


def main():

    ensure_agent_directories()

    planner = MeasuredPlanner()

    graph = build_agent_graph(
        planner=planner
    )

    scenarios = [

        {
            "id": "LIVE-001",

            "query": (
                "Show inventory for SYN-CT-00176."
            ),

            "expected_tools": [
                "inventory_lookup",
            ],
        },

        {
            "id": "LIVE-002",

            "query": (
                "I need to understand both the "
                "inventory availability and historical "
                "stock movements for SYN-CT-00176."
            ),

            "expected_tools": [

                "inventory_lookup",

                "stock_movement_analysis",
            ],
        },
    ]

    records = []

    try:

        for scenario in scenarios:

            print("\n" + "=" * 60)

            print("Scenario:", scenario["id"])

            print("Query:", scenario["query"])

            print(
                "Expected tools:",
                scenario["expected_tools"],
            )

            started = perf_counter()

            previous_event_count = len(
                planner.events
            )

            state = graph.invoke(

                create_initial_state(
                    scenario["query"]
                ),

                config={

                    "recursion_limit":
                        GRAPH_RECURSION_LIMIT,
                },
            )

            elapsed = (
                perf_counter() - started
            )

            selected = [

                item["tool_name"]

                for item in state["tool_results"]
            ]

            planning_events = planner.events[
                previous_event_count:
            ]

            selection_correct = (

                sorted(selected)

                == sorted(
                    scenario["expected_tools"]
                )
            )

            successful_execution = (

                bool(state["tool_results"])

                and all(

                    item["status"] == "success"

                    for item in state["tool_results"]
                )
            )

            arguments_correct = (

                bool(state["tool_results"])

                and all(

                    item["arguments"].get("sku")
                    == "SYN-CT-00176"

                    for item in state["tool_results"]
                )
            )

            record = {

                "scenario_id": scenario["id"],

                "query": scenario["query"],

                "expected_tools":
                    scenario["expected_tools"],

                "selected_tools": selected,

                "selection_correct":
                    selection_correct,

                "arguments_correct":
                    arguments_correct,

                "execution_success":
                    successful_execution,

                "planning_calls":
                    len(planning_events),

                "execution_iterations":
                    state["iteration_count"],

                "tool_call_count":
                    state["tool_call_count"],

                "evidence_count":
                    len(state["evidence"]),

                "citations":
                    state["citations"],

                "status":
                    state["status"],

                "errors":
                    state["errors"],

                "warnings":
                    state["warnings"],

                "latency_seconds": elapsed,

                "planning_events":
                    planning_events,

                "passed": (

                    selection_correct

                    and successful_execution

                    and arguments_correct

                    and bool(state["evidence"])

                    and state["status"]
                    == "generating_answer"
                ),
            }

            records.append(record)

            printable = {

                key: value

                for key, value in record.items()

                if key != "planning_events"
            }

            print(
                json.dumps(
                    printable,
                    indent=2,
                )
            )

    except KeyboardInterrupt:

        print(
            "\nLive experiment interrupted.",
            flush=True,
        )

    finally:

        report = {

            "model": LLM_MODEL,

            "planner_type": "real_llm",

            "planned_scenarios":
                len(scenarios),

            "completed_scenarios":
                len(records),

            "passed": sum(

                record["passed"]

                for record in records
            ),

            "total_planning_requests":
                len(planner.events),

            "scenarios": records,

            "all_planning_events":
                planner.events,
        }

        report_path = (

            AGENT_REPORT_DIR

            / "live_agent_verification.json"
        )

        report_path.write_text(

            json.dumps(
                report,
                indent=2,
                default=str,
            ),

            encoding="utf-8",
        )

        print("\n========== FINAL SUMMARY ==========")

        print(
            "Completed:",
            report["completed_scenarios"],
            "/",
            report["planned_scenarios"],
        )

        print(
            "Passed:",
            report["passed"],
            "/",
            report["planned_scenarios"],
        )

        print(
            "Actual LLM planning requests:",
            report["total_planning_requests"],
        )

        print("Report:", report_path)


if __name__ == "__main__":

    main()