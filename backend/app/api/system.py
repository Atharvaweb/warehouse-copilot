from fastapi import APIRouter, Request

from backend.app.core.api_config import (
    get_api_settings,
)

from backend.app.core.dataset import (
    DATASET_START,
    DATASET_END,
    DATASET_IS_SYNTHETIC,
)

from backend.app.agents.config import (
    LLM_MODEL,
    MAX_AGENT_ITERATIONS,
    MAX_TOOL_CALLS,
    MAX_TOOL_CALLS_PER_ITERATION,
    MAX_USER_QUERY_LENGTH,
    MAX_CONVERSATION_MESSAGES,
)

from backend.app.agents.tool_registry import (
    get_tool_registry,
)


router = APIRouter(
    tags=["System"],
)


@router.get("/tools")
def list_intelligence_tools():

    registry = get_tool_registry()

    tools = []

    for name, tool in registry.items():

        tools.append({

            "name": name,

            "description":
                tool.description,

            "input_schema":
                tool.args_schema.model_json_schema(),

            "read_only": True,
        })

    return {

        "tools": tools,

        "total": len(tools),
    }


@router.get("/system/info")
def system_information(request: Request):

    settings = get_api_settings()

    manager = request.app.state.conversation_manager

    return {

        "application": {

            "name": settings.app_name,

            "version": settings.app_version,

            "environment": settings.environment,

            "api_prefix": settings.api_prefix,
        },

        "dataset": {

            "synthetic": DATASET_IS_SYNTHETIC,

            "start_at": DATASET_START,

            "end_at": DATASET_END,

            "read_only_operations": True,
        },

        "agent": {

            "llm_model": LLM_MODEL,

            "routing_strategy": "hybrid",

            "response_strategy": "structured",

            "registered_tools": len(
                get_tool_registry()
            ),

            "max_iterations":
                MAX_AGENT_ITERATIONS,

            "max_tool_calls":
                MAX_TOOL_CALLS,

            "max_tool_calls_per_iteration":
                MAX_TOOL_CALLS_PER_ITERATION,

            "max_query_length":
                MAX_USER_QUERY_LENGTH,
        },

        "conversations": {

            "storage": "in_memory",

            "active_conversations":
                manager.count(),

            "max_conversations":
                settings.max_conversations,

            "max_history_messages":
                MAX_CONVERSATION_MESSAGES,

            "ttl_minutes":
                settings.conversation_ttl_minutes,

            "max_concurrent_investigations":
                settings.max_concurrent_investigations,
        },

        "capabilities": {

            "inventory_investigation": True,

            "movement_analysis": True,

            "discrepancy_investigation": True,

            "order_tracking": True,

            "historical_delay_prediction": True,

            "sop_retrieval": True,

            "conversation_memory": True,

            "persistent_conversations": False,

            "streaming_responses": False,
        },
    }