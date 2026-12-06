from uuid import uuid4
from langchain_core.messages import AIMessage

from backend.app.agents.router import (
    route_query,
)

from backend.app.agents.state import (
    WarehouseAgentState,
)
from backend.app.agents.config import (
    MAX_AGENT_ITERATIONS,
    MAX_TOOL_CALLS,
    MAX_TOOL_CALLS_PER_ITERATION,
)

from backend.app.agents.executor import (
    execute_tool_call,
    tool_call_fingerprint,
)

from backend.app.agents.evidence import (
    collect_evidence,
    collect_citations,
)

def route_request(
    state: WarehouseAgentState,
) -> dict:

    decision = route_query(
        state["user_query"]
    )
    if decision.route == "unsupported":

        return {

            "pending_tool_calls": [],

            "status": "insufficient_evidence",

            "final_answer": decision.reason,

            "messages": [
                AIMessage(
                    content=decision.reason
                )
            ],
        }
    if decision.route == "fast_path":

        if decision.tool_name is None:

            raise RuntimeError(
                "Fast-path routing requires a tool"
            )

        return {

            "pending_tool_calls": [

                {

                    "call_id":
                        str(uuid4()),

                    "tool_name":
                        decision.tool_name,

                    "arguments":
                        decision.arguments,
                },
            ],

            "status": "executing_tools",
        }

    return {

        "pending_tool_calls": [],

        "status": "reasoning",
    }


def select_next_node(
    state: WarehouseAgentState,
) -> str:

    if state["status"] == "executing_tools":

        return "execute_tools"

    if state["status"] == "reasoning":

        return "llm_reasoning"

    if (
        state["status"] == "insufficient_evidence"
        and state["final_answer"]
    ):

        return "finish_unsupported"

    raise RuntimeError(

        f"Unexpected routing status: "
        f"{state['status']}"
    )


def execute_tools(
    state: WarehouseAgentState,
) -> dict:

    pending = state["pending_tool_calls"]

    results = list(
        state["tool_results"]
    )

    events = list(
        state["tool_events"]
    )

    evidence = list(
        state["evidence"]
    )

    errors = list(
        state["errors"]
    )

    warnings = list(
        state["warnings"]
    )

    tool_count = state["tool_call_count"]

    iteration_count = (
        state["iteration_count"] + 1
    )

    remaining = max(
        0,
        MAX_TOOL_CALLS - tool_count,
    )

    budget = min(

        remaining,

        MAX_TOOL_CALLS_PER_ITERATION,
    )

    if (

        iteration_count > MAX_AGENT_ITERATIONS

        or budget == 0
    ):

        warnings.append(
            "Agent execution budget exhausted"
        )

        return {

            "status": "limit_reached",

            "pending_tool_calls": [],

            "warnings": warnings,
        }

    seen = {

        tool_call_fingerprint({

            "call_id": item["call_id"],

            "tool_name": item["tool_name"],

            "arguments": item["arguments"],
        })

        for item in results
    }

    if len(pending) > budget:

        warnings.append(

            "Requested tool calls exceeded "
            "the current execution budget"
        )

    limit_reached = len(pending) > budget

    for call in pending[:budget]:

        fingerprint = tool_call_fingerprint(
            call
        )

        if fingerprint in seen:

            warnings.append(

                "Duplicate tool call skipped: "

                f"{call['tool_name']}"
            )

            continue

        seen.add(fingerprint)

        execution = execute_tool_call(
            call
        )

        tool_count += 1

        results.append(execution)

        events.append(
            execution["event"]
        )

        if execution["error"]:

            errors.append(

                f"{call['tool_name']}: "

                f"{execution['error']}"
            )

        new_evidence = collect_evidence(

            execution,

            start_index=len(evidence) + 1,
        )

        evidence.extend(
            new_evidence
        )

    return {

        "pending_tool_calls": [],

        "tool_results": results,

        "tool_events": events,

        "tool_call_count": tool_count,

        "iteration_count": iteration_count,

        "evidence": evidence,

        "citations": collect_citations(
            evidence
        ),

        "errors": errors,

        "warnings": warnings,

        "status": (

            "limit_reached"

            if limit_reached

            else "generating_answer"
        ),
    }