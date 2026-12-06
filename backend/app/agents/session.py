from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
)

from backend.app.agents.config import (
    GRAPH_RECURSION_LIMIT,
    MAX_CONVERSATION_MESSAGES,
)

from backend.app.agents.graph import (
    build_agent_graph,
)

from backend.app.agents.state import (
    create_initial_state,
)

from backend.app.agents.memory import (
    ConversationContext,
    extract_conversation_context,
    resolve_context,
)


class WarehouseConversation:

    def __init__(
        self,
        planner=None,
        conversation_id=None,
    ):

        self.conversation_id = (
            conversation_id or str(uuid4())
        )

        self.context = ConversationContext()

        self.history = []

        self.graph = build_agent_graph(
            planner=planner,
            finalize=True,
        )

    def _record_turn(
        self,
        query,
        resolution,
        state,
    ):

        self.history.append({

            "request_id": state["request_id"],

            "user_query": query,

            "resolved_query":
                resolution.resolved_query,

            "context_used":
                resolution.context_used,

            "assistant_response":
                state["final_answer"],

            "status": state["status"],

            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),

            "execution_ms":
                state["execution_ms"],
        })

        max_turns = max(
            1,
            MAX_CONVERSATION_MESSAGES // 2,
        )

        self.history = self.history[-max_turns:]

    def ask(self, query: str) -> dict:

        started = perf_counter()

        # Validate the original user input.

        initial_state = create_initial_state(
            query
        )

        resolution = resolve_context(
            initial_state["user_query"],
            self.context,
        )

        if resolution.clarification:

            state = initial_state

            state["status"] = (
                "clarification_required"
            )

            state["final_answer"] = (
                resolution.clarification
            )

            state["execution_route"] = "clarification"

        else:

            state = initial_state

            state["user_query"] = (
                resolution.resolved_query
            )

            state = self.graph.invoke(

                state,

                config={
                    "recursion_limit":
                        GRAPH_RECURSION_LIMIT,
                },
            )

        state["execution_ms"] = round(
            (perf_counter() - started) * 1000,
            3,
        )

        # Keep the original user message in
        # conversation history.

        state["messages"] = [

            HumanMessage(
                content=query
            ),

            AIMessage(
                content=state["final_answer"]
            ),
        ]

        # Do not retain ambiguous or failed
        # investigations as verified context.

        if (
            state["status"] == "completed"
            and not state["errors"]
            and state["tool_results"]
            and all(
                item["status"] == "success"
                for item in state["tool_results"]
            )
        ):

            self.context = (
                extract_conversation_context(
                    state
                )
            )

        elif state["status"] != "clarification_required":

            self.context = ConversationContext()

        self._record_turn(
            query,
            resolution,
            state,
        )

        return {

            "conversation_id":
                self.conversation_id,

            "original_query":
                query,

            "resolved_query":
                resolution.resolved_query,

            "context_used":
                resolution.context_used,

            "state":
                state,
        }

    def get_history(self):

        return [
            dict(turn)
            for turn in self.history
        ]

    def clear(self):

        self.history.clear()

        self.context = ConversationContext()