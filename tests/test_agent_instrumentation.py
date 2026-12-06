from unittest.mock import Mock, patch

import pytest

from langchain_core.messages import AIMessage

from backend.app.agents.state import (
    create_initial_state,
)

from backend.app.agents.reasoning import (
    reason_request,
)

from backend.app.agents.session import (
    WarehouseConversation,
)

from backend.app.agents.config import (
    MAX_AGENT_ITERATIONS,
)


def test_initial_execution_metadata():

    state = create_initial_state(
        "Show inventory."
    )

    assert state["execution_route"] == "unknown"

    assert state["planner_invocation_count"] == 0

    assert state["llm_invocation_count"] == 0


@pytest.mark.parametrize(
    "query, expected_route, expected_tools",
    [
        (
            "Show inventory for SYN-CT-00001.",
            "fast_path",
            1,
        ),
        (
            "Investigate the transaction history "
            "of material SYN-CT-00198.",
            "deterministic_plan",
            1,
        ),
        (
            "Check inventory for SYN-CT-00004 "
            "and investigate its movement history.",
            "deterministic_plan",
            2,
        ),
        (
            "Where is my customer order?",
            "clarification",
            0,
        ),
        (
            "Delete all warehouse inventory.",
            "unsupported",
            0,
        ),
    ],
)
def test_non_llm_execution_routes(
    query,
    expected_route,
    expected_tools,
):

    with patch(
        "backend.app.agents.reasoning."
        "get_tool_calling_llm",
        side_effect=AssertionError(
            "Unexpected LLM invocation"
        ),
    ) as llm_mock:

        conversation = WarehouseConversation()

        response = conversation.ask(query)

        state = response["state"]

        assert (
            state["execution_route"]
            == expected_route
        )

        assert (
            state["tool_call_count"]
            == expected_tools
        )

        assert (
            state["planner_invocation_count"]
            == 0
        )

        assert (
            state["llm_invocation_count"]
            == 0
        )

        assert not state["errors"]

        if expected_tools:

            assert state["status"] == "completed"

        llm_mock.assert_not_called()


def test_default_planner_invocation_recorded():

    planner = Mock()

    planner.invoke.return_value = AIMessage(
        content=""
    )

    with patch(
        "backend.app.agents.reasoning."
        "get_tool_calling_llm",
        return_value=planner,
    ):

        conversation = WarehouseConversation()

        response = conversation.ask(
            "Compare inventory across warehouses."
        )

        state = response["state"]

        assert state["execution_route"] == "llm_path"

        assert state["planner_invocation_count"] == 1

        assert state["llm_invocation_count"] == 1

        assert state["tool_call_count"] == 0

        planner.invoke.assert_called_once()


def test_injected_planner_counted_separately():

    planner = Mock()

    planner.invoke.return_value = AIMessage(
        content=""
    )

    state = create_initial_state(
        "Compare inventory across warehouses."
    )

    update = reason_request(
        state,
        planner=planner,
    )

    assert update["planner_invocation_count"] == 1

    assert update["llm_invocation_count"] == 0

    planner.invoke.assert_called_once()


def test_failed_llm_invocation_counted():

    planner = Mock()

    planner.invoke.side_effect = RuntimeError(
        "Simulated inference failure"
    )

    state = create_initial_state(
        "Compare inventory across warehouses."
    )

    with patch(
        "backend.app.agents.reasoning."
        "get_tool_calling_llm",
        return_value=planner,
    ):

        update = reason_request(state)

    assert update["status"] == "failed"

    assert update["planner_invocation_count"] == 1

    assert update["llm_invocation_count"] == 1

    assert update["errors"]


def test_failed_model_binding_not_counted_as_invocation():

    state = create_initial_state(
        "Compare inventory across warehouses."
    )

    with patch(
        "backend.app.agents.reasoning."
        "get_tool_calling_llm",
        side_effect=RuntimeError(
            "Simulated binding failure"
        ),
    ):

        update = reason_request(state)

    assert update["status"] == "failed"

    assert update["planner_invocation_count"] == 0

    assert update["llm_invocation_count"] == 0


def test_execution_budget_does_not_invoke_planner():

    state = create_initial_state(
        "Compare inventory across warehouses."
    )

    state["iteration_count"] = MAX_AGENT_ITERATIONS

    state["planner_invocation_count"] = 2

    state["llm_invocation_count"] = 2

    with patch(
        "backend.app.agents.reasoning."
        "get_tool_calling_llm"
    ) as llm_mock:

        update = reason_request(state)

    merged = {
        **state,
        **update,
    }

    assert merged["status"] == "limit_reached"

    assert merged["planner_invocation_count"] == 2

    assert merged["llm_invocation_count"] == 2

    llm_mock.assert_not_called()


def test_counters_accumulate_across_reasoning_rounds():

    state = create_initial_state(
        "Compare inventory across warehouses."
    )

    state["planner_invocation_count"] = 2

    state["llm_invocation_count"] = 2

    planner = Mock()

    planner.invoke.return_value = AIMessage(
        content=""
    )

    with patch(
        "backend.app.agents.reasoning."
        "get_tool_calling_llm",
        return_value=planner,
    ):

        update = reason_request(state)

    assert update["planner_invocation_count"] == 3

    assert update["llm_invocation_count"] == 3


def test_invocation_counters_reset_between_turns():

    planner = Mock()

    planner.invoke.return_value = AIMessage(
        content=""
    )

    with patch(
        "backend.app.agents.reasoning."
        "get_tool_calling_llm",
        return_value=planner,
    ):

        conversation = WarehouseConversation()

        first = conversation.ask(
            "Compare inventory across warehouses."
        )

        second = conversation.ask(
            "Where is my customer order?"
        )

    assert first["state"]["llm_invocation_count"] == 1

    assert second["state"]["llm_invocation_count"] == 0

    assert (
        second["state"]["execution_route"]
        == "clarification"
    )
