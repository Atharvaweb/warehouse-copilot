import json

from backend.app.agents.config import (
    LLM_PROVIDER,
    LLM_MODEL,
    LLM_CONTEXT_WINDOW,
    MAX_AGENT_ITERATIONS,
    MAX_TOOL_CALLS,
    ensure_agent_directories,
)

from backend.app.agents.state import (
    WarehouseAgentState,
)

from backend.app.agents.tool_registry import (
    get_registered_tools,
    get_tool_registry,
    get_tool,
    TOOL_SOURCE_TYPES,
)


def main():

    ensure_agent_directories()

    print("\n========== AGENT CONFIGURATION ==========")

    print("Provider:", LLM_PROVIDER)

    print("Model:", LLM_MODEL)

    print("Context window:", LLM_CONTEXT_WINDOW)

    print("Maximum iterations:", MAX_AGENT_ITERATIONS)

    print("Maximum tool calls:", MAX_TOOL_CALLS)

    print("\n========== AGENT STATE ==========")

    fields = WarehouseAgentState.__annotations__

    for name in fields:

        print("-", name)

    print("Total state fields:", len(fields))

    print("\n========== STRUCTURED TOOL REGISTRY ==========")

    tools = get_registered_tools()

    registry = get_tool_registry()

    for tool in tools:

        schema = tool.args_schema.model_json_schema()

        print("\n" + "=" * 60)

        print("Tool:", tool.name)

        print(
            "Source type:",
            TOOL_SOURCE_TYPES[tool.name],
        )

        print(
            "Required arguments:",
            schema.get("required", []),
        )

        print(
            "Available arguments:",
            list(
                schema.get(
                    "properties",
                    {},
                ).keys()
            ),
        )

        print(
            "Description length:",
            len(tool.description),
        )

        json.dumps(schema)

    print("\n========== VALIDATION CHECKS ==========")

    checks = {

        "Six tools registered":
            len(tools) == 6,

        "Unique tool names":
            len(registry) == 6,

        "All tools have descriptions":
            all(
                tool.description.strip()
                for tool in tools
            ),

        "All tools have input schemas":
            all(
                tool.args_schema is not None
                for tool in tools
            ),

        "All tools have source classifications":
            set(registry) == set(TOOL_SOURCE_TYPES),

        "Tool cache reused":
            get_registered_tools() is tools,

        "Order reference required":

            "call_off_number"

            in get_tool(
                "order_status_investigation"
            ).args_schema.model_json_schema().get(
                "required",
                [],
            ),

        "Risk order reference required":

            "call_off_number"

            in get_tool(
                "order_delay_risk_prediction"
            ).args_schema.model_json_schema().get(
                "required",
                [],
            ),

        "SOP query required":

            "query"

            in get_tool(
                "warehouse_sop_retrieval"
            ).args_schema.model_json_schema().get(
                "required",
                [],
            ),
    }

    try:

        get_tool("execute_arbitrary_sql")

    except ValueError:

        checks["Unauthorised tool rejected"] = True

    else:

        checks["Unauthorised tool rejected"] = False

    for name, passed in checks.items():

        print(
            name,
            ":",
            "PASSED" if passed else "FAILED",
        )

    print(
        "\nChecks passed:",
        sum(checks.values()),
        "/",
        len(checks),
    )

    assert all(checks.values())

    print("\nAGENT FOUNDATION VERIFIED")


if __name__ == "__main__":

    main()