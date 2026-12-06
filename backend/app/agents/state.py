from typing import (
    Annotated,
    Any,
    Literal,
    TypedDict,
)

from langchain_core.messages import AnyMessage

from langgraph.graph.message import add_messages


AgentStatus = Literal[
    "pending",
    "reasoning",
    "executing_tools",
    "generating_answer",
    "completed",
    "partial",
    "clarification_required",
    "insufficient_evidence",
    "limit_reached",
    "failed",
]


AgentExecutionRoute = Literal[
    "unknown",
    "fast_path",
    "deterministic_plan",
    "llm_path",
    "clarification",
    "unsupported",
]


class AgentToolCall(TypedDict):

    call_id: str

    tool_name: str

    arguments: dict[str, Any]


class AgentToolEvent(TypedDict):

    call_id: str

    tool_name: str

    arguments: dict[str, Any]

    status: Literal[
        "success",
        "no_results",
        "insufficient_evidence",
        "error",
        "rejected",
    ]

    started_at: str

    execution_ms: float

    error: str | None


class AgentEvidence(TypedDict):

    evidence_id: str

    source_type: Literal[
        "database",
        "machine_learning",
        "sop",
    ]

    tool_name: str

    reference: str

    content: dict[str, Any]

    synthetic: bool


class WarehouseAgentState(TypedDict):

    # Conversation

    messages: Annotated[
        list[AnyMessage],
        add_messages,
    ]

    request_id: str

    user_query: str

    # Investigation

    pending_tool_calls: list[AgentToolCall]

    tool_results: list[dict[str, Any]]

    iteration_count: int

    tool_call_count: int

    execution_route: AgentExecutionRoute

    planner_invocation_count: int

    llm_invocation_count: int

    # Evidence

    evidence: list[AgentEvidence]

    citations: list[str]

    # Execution metadata

    tool_events: list[AgentToolEvent]

    errors: list[str]

    warnings: list[str]

    started_at: str

    status: AgentStatus

    # Final response

    final_answer: str

    execution_ms: float

from uuid import uuid4
from datetime import datetime, timezone

from langchain_core.messages import HumanMessage

from backend.app.agents.config import (
    MAX_USER_QUERY_LENGTH,
)


def create_initial_state(
    query: str,
) -> WarehouseAgentState:

    if not isinstance(query, str):

        raise TypeError(
            "User query must be a string"
        )

    query = query.strip()

    if not query:

        raise ValueError(
            "User query cannot be empty"
        )

    if len(query) > MAX_USER_QUERY_LENGTH:

        raise ValueError(
            "User query exceeds the maximum length"
        )

    return {

        "messages": [
            HumanMessage(content=query)
        ],

        "request_id": str(uuid4()),

        "user_query": query,

        "pending_tool_calls": [],

        "tool_results": [],

        "iteration_count": 0,

        "tool_call_count": 0,

        "execution_route": "unknown",

        "planner_invocation_count": 0,

        "llm_invocation_count": 0,

        "evidence": [],

        "citations": [],

        "tool_events": [],

        "errors": [],

        "warnings": [],

        "started_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "status": "pending",

        "final_answer": "",

        "execution_ms": 0.0,
    }