from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from backend.app.agents.state import (
    WarehouseAgentState,
)

from backend.app.agents.deterministic import (
    build_deterministic_plan,
)

from backend.app.agents.completeness import (
    investigation_is_complete,
)

from backend.app.agents.nodes import (
    route_request,
    select_next_node,
    execute_tools,
)

from backend.app.agents.reasoning import (
    reason_request,
)

from backend.app.agents.response import (
    generate_response,
)


def after_reasoning(
    state: WarehouseAgentState,
) -> str:

    if (
        state["status"] == "executing_tools"
        and state["pending_tool_calls"]
    ):

        return "execute"

    return "finish"


def after_reasoned_execution(
    state: WarehouseAgentState,
) -> str:

    if state["status"] == "limit_reached":

        return "finish"

    return "reason_again"


def build_agent_graph(
    planner=None,
    checkpointer=None,
    finalize=False,
):

    builder = StateGraph(
        WarehouseAgentState
    )

    def initial_routing_node(state):

        update = route_request(state)

        if (
            planner is None
            and update.get("status") == "reasoning"
        ):

            plan = build_deterministic_plan(
                state["user_query"]
            )

            if plan:

                return {
                    **update,
                    "pending_tool_calls": plan,
                    "status": "executing_tools",
                    "execution_route": "deterministic_plan",
                }

        status = update.get("status")

        if status == "executing_tools":

            route = "fast_path"

        elif status == "reasoning":

            route = "llm_path"

        elif (
            status == "insufficient_evidence"
            and update.get("final_answer")
        ):

            route = "unsupported"

        else:

            route = "unknown"

        return {
            **update,
            "execution_route": route,
        }
    def reasoning_node(state):

        return reason_request(
            state,
            planner=planner,
        )

    def execution_router(state):

        if state["status"] == "limit_reached":

            return "finish"

        if (
            planner is None
            and investigation_is_complete(state)
        ):

            return "finish"

        return after_reasoned_execution(
            state
        )

    builder.add_node(
        "route_request",
        initial_routing_node,
    )

    builder.add_node(
        "fast_path_execution",
        execute_tools,
    )

    builder.add_node(
        "llm_reasoning",
        reasoning_node,
    )

    builder.add_node(
        "reasoned_tool_execution",
        execute_tools,
    )

    if finalize:

        builder.add_node(
            "generate_response",
            generate_response,
        )

        builder.add_edge(
            "generate_response",
            END,
        )

        finish_node = "generate_response"

    else:

        finish_node = END

    builder.add_edge(
        START,
        "route_request",
    )

    builder.add_conditional_edges(
        "route_request",
        select_next_node,
        {
            "execute_tools":
                "fast_path_execution",

            "llm_reasoning":
                "llm_reasoning",

            "finish_unsupported":
                END,
        },
    )

    builder.add_edge(
        "fast_path_execution",
        finish_node,
    )

    builder.add_conditional_edges(
        "llm_reasoning",
        after_reasoning,
        {
            "execute":
                "reasoned_tool_execution",

            "finish":
                finish_node,
        },
    )

    builder.add_conditional_edges(
        "reasoned_tool_execution",
        execution_router,
        {
            "reason_again":
                "llm_reasoning",

            "finish":
                finish_node,
        },
    )

    return builder.compile(
        checkpointer=checkpointer
    )
