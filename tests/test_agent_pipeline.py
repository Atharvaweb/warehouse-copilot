import pytest

from langchain_core.messages import AIMessage

from backend.app.agents.arguments import (
    normalize_tool_arguments,
    validate_warehouse_scope,
)

from backend.app.agents.router import route_query

from backend.app.agents.state import (
    create_initial_state,
)

from backend.app.agents.tool_registry import (
    get_tool_registry,
)

from backend.app.agents.executor import (
    execute_tool_call,
    tool_call_fingerprint,
)

from backend.app.agents.evidence import (
    collect_evidence,
)

from backend.app.agents.memory import (
    ConversationContext,
    extract_conversation_context,
    resolve_context,
)

from backend.app.agents.response import (
    format_quantity,
    format_probability,
    generate_response,
)

from backend.app.agents.graph import (
    build_agent_graph,
)


# --------------------------------------------------
# Router tests
# --------------------------------------------------


@pytest.mark.parametrize(
    "query, expected_tool",
    [
        (
            "Show inventory for SYN-CT-00176.",
            "inventory_lookup",
        ),
        (
            "Show stock movements for SYN-CT-00176.",
            "stock_movement_analysis",
        ),
        (
            "Show unresolved critical stock discrepancies.",
            "discrepancy_investigation",
        ),
        (
            "Track order SYN-CO-00000214.",
            "order_status_investigation",
        ),
        (
            "Predict delay risk for order SYN-CO-00005021.",
            "order_delay_risk_prediction",
        ),
        (
            "Explain SOP-INV-002",
            "warehouse_sop_retrieval",
        ),
    ],
)
def test_fast_path_selection(query, expected_tool):

    decision = route_query(query)

    assert decision.route == "fast_path"
    assert decision.tool_name == expected_tool


@pytest.mark.parametrize(
    "query, expected_route",
    [
        (
            "Hello",
            "llm_path",
        ),
        (
            "What is the status of my order?",
            "llm_path",
        ),
        (
            "Show inventory and movement history.",
            "llm_path",
        ),
        (
            "Delete warehouse inventory.",
            "unsupported",
        ),
        (
            "Show inventory for SYN-CT-00176 in Bridgwater.",
            "llm_path",
        ),
    ],
)
def test_complex_requests_deferred(
    query,
    expected_route,
):

    decision = route_query(query)

    assert decision.route == expected_route

    assert decision.tool_name is None


# --------------------------------------------------
# Argument normalization tests
# --------------------------------------------------


@pytest.mark.parametrize(
    "placeholder",
    [{}, "null", "NULL", "None", " null "],
)
@pytest.mark.parametrize(
    "tool_name",
    [
        "inventory_lookup",
        "stock_movement_analysis",
    ],
)
def test_optional_placeholder_removed(
    placeholder,
    tool_name,
):

    arguments = {
        "sku": "SYN-CT-00176",
        "warehouse": placeholder,
    }

    normalized, corrections = normalize_tool_arguments(
        tool_name,
        arguments,
    )

    assert normalized == {
        "sku": "SYN-CT-00176",
    }

    assert len(corrections) == 1
    assert "warehouse" in arguments


@pytest.mark.parametrize(
    "warehouse",
    [
        "Bridgwater",
        "SYN-WH-001",
        None,
    ],
)
def test_valid_warehouse_preserved(warehouse):

    arguments = {
        "sku": "SYN-CT-00176",
        "warehouse": warehouse,
    }

    normalized, corrections = normalize_tool_arguments(
        "inventory_lookup",
        arguments,
    )

    assert normalized == arguments
    assert not corrections


def test_required_identifier_not_repaired():

    arguments = {
        "call_off_number": {},
    }

    normalized, corrections = normalize_tool_arguments(
        "order_status_investigation",
        arguments,
    )

    assert normalized == arguments
    assert not corrections


# --------------------------------------------------
# Warehouse scope validation
# --------------------------------------------------


@pytest.mark.parametrize(
    "warehouse",
    [
        None,
        {},
        "null",
        "Bristol",
        "SYN-WH-002",
    ],
)
def test_explicit_warehouse_scope_rejected(warehouse):

    with pytest.raises(ValueError):

        validate_warehouse_scope(
            "inventory_lookup",
            {"warehouse": warehouse},
            "Show inventory in Bridgwater.",
        )


@pytest.mark.parametrize(
    "warehouse",
    [
        "Bridgwater",
        "SYN-WH-001",
        "Westbridge Logistics Centre",
    ],
)
def test_matching_warehouse_scope_accepted(warehouse):

    validate_warehouse_scope(
        "inventory_lookup",
        {"warehouse": warehouse},
        "Show inventory in Bridgwater.",
    )


def test_multiple_warehouse_scope_rejected():

    with pytest.raises(ValueError):

        validate_warehouse_scope(
            "inventory_lookup",
            {"warehouse": "Bridgwater"},
            "Compare Bridgwater and Bristol inventory.",
        )


# --------------------------------------------------
# State and tool registry
# --------------------------------------------------


def test_six_registered_tools():

    registry = get_tool_registry()

    assert len(registry) == 6

    assert all(
        tool.description
        for tool in registry.values()
    )


@pytest.mark.parametrize(
    "query",
    ["", "   ", "x" * 2001],
)
def test_invalid_user_query_rejected(query):

    with pytest.raises(ValueError):
        create_initial_state(query)


def test_independent_initial_states():

    first = create_initial_state("First request")
    second = create_initial_state("Second request")

    first["warnings"].append("Example warning")

    assert not second["warnings"]

    assert first["request_id"] != second["request_id"]


def test_initial_execution_counters():

    state = create_initial_state("Show inventory")

    assert state["tool_call_count"] == 0
    assert state["iteration_count"] == 0
    assert not state["evidence"]
    assert not state["errors"]


# --------------------------------------------------
# Executor security tests
# --------------------------------------------------


def test_unauthorised_tool_rejected():

    result = execute_tool_call({
        "call_id": "security-001",
        "tool_name": "execute_arbitrary_sql",
        "arguments": {},
    })

    assert result["status"] == "rejected"
    assert result["result"] is None


def test_unknown_argument_rejected():

    result = execute_tool_call({
        "call_id": "security-002",
        "tool_name": "inventory_lookup",
        "arguments": {
            "sku": "SYN-CT-00176",
            "unauthorised_argument": True,
        },
    })

    assert result["status"] == "rejected"


def test_missing_required_order_reference():

    result = execute_tool_call({
        "call_id": "security-003",
        "tool_name": "order_status_investigation",
        "arguments": {},
    })

    assert result["status"] == "rejected"


def test_duplicate_fingerprint():

    first = {
        "call_id": "one",
        "tool_name": "inventory_lookup",
        "arguments": {
            "sku": "SYN-CT-00176",
            "limit": 20,
        },
    }

    second = {
        "call_id": "two",
        "tool_name": "inventory_lookup",
        "arguments": {
            "limit": 20,
            "sku": "SYN-CT-00176",
        },
    }

    assert (
        tool_call_fingerprint(first)
        == tool_call_fingerprint(second)
    )


# --------------------------------------------------
# Evidence handling
# --------------------------------------------------


@pytest.mark.parametrize(
    "status",
    [
        "error",
        "rejected",
        "no_results",
        "insufficient_evidence",
    ],
)
def test_unsuccessful_results_not_evidence(status):

    evidence = collect_evidence({
        "status": status,
        "tool_name": "inventory_lookup",
        "result": {},
    })

    assert evidence == []


def test_database_evidence_provenance():

    evidence = collect_evidence({
        "status": "success",
        "tool_name": "inventory_lookup",
        "arguments": {
            "sku": "SYN-CT-00176",
        },
        "result": {
            "status": "success",
        },
    })

    assert evidence[0]["evidence_id"] == "E001"

    assert evidence[0]["source_type"] == "database"

    assert evidence[0]["reference"] == "SYN-CT-00176"

    assert evidence[0]["synthetic"] is True


def test_rejected_sop_evidence_not_collected():

    evidence = collect_evidence({
        "status": "success",
        "tool_name": "warehouse_sop_retrieval",
        "result": {
            "relevance_gate": {
                "accepted": False,
            },
            "evidence": [
                {"citation": "Example citation"},
            ],
        },
    })

    assert evidence == []


# --------------------------------------------------
# Conversation memory
# --------------------------------------------------


def test_material_followup():

    resolution = resolve_context(
        "Show its movement history.",
        ConversationContext(
            sku="SYN-CT-00176",
        ),
    )

    assert resolution.context_used

    assert (
        "SYN-CT-00176"
        in resolution.resolved_query
    )


def test_order_followup():

    resolution = resolve_context(
        "What is its delay risk?",
        ConversationContext(
            call_off_number="SYN-CO-00005021",
        ),
    )

    assert resolution.context_used

    assert (
        "SYN-CO-00005021"
        in resolution.resolved_query
    )


def test_missing_context_requires_clarification():

    resolution = resolve_context(
        "Show its movement history.",
        ConversationContext(),
    )

    assert resolution.clarification
    assert not resolution.context_used


def test_ambiguous_material_context():

    context = extract_conversation_context({
        "tool_results": [
            {
                "status": "success",
                "arguments": {
                    "sku": "SYN-CT-00176",
                },
            },
            {
                "status": "success",
                "arguments": {
                    "sku": "SYN-CT-00200",
                },
            },
        ],
    })

    assert context.sku is None


def test_warehouse_scoped_context_not_broadened():

    context = extract_conversation_context({
        "tool_results": [
            {
                "status": "success",
                "arguments": {
                    "sku": "SYN-CT-00176",
                    "warehouse": "Bridgwater",
                },
            },
        ],
    })

    assert context.sku is None


# --------------------------------------------------
# Response formatting
# --------------------------------------------------


@pytest.mark.parametrize(
    "value, expected",
    [
        (0, "0"),
        (None, "Not available"),
        ("15.50", "15.5"),
        (12500, "12,500"),
        (-12, "-12"),
        ("invalid", "Not available"),
        (True, "Not available"),
    ],
)
def test_quantity_formatting(value, expected):

    assert format_quantity(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (0.95, "95.00%"),
        (0, "0.00%"),
        (None, "Not available"),
        (1.5, "Not available"),
        (-0.1, "Not available"),
        (float("nan"), "Not available"),
    ],
)
def test_probability_formatting(value, expected):

    assert format_probability(value) == expected


def test_insufficient_evidence_response():

    state = create_initial_state("Unknown order")

    state["status"] = "insufficient_evidence"

    response = generate_response(state)

    assert response["status"] == "insufficient_evidence"

    assert "could not establish" in response["final_answer"]


def test_partial_investigation_response():

    state = create_initial_state(
        "Check inventory and movements"
    )

    state["status"] = "generating_answer"

    state["tool_results"] = [
        {
            "tool_name": "inventory_lookup",
            "status": "success",
            "result": {
                "summary": [
                    {
                        "sku": "SYN-CT-00176",
                        "available_to_pick_quantity": "158",
                        "unit_of_measure": "EA",
                    },
                ],
            },
        },
        {
            "tool_name": "stock_movement_analysis",
            "status": "error",
            "result": None,
        },
    ]

    state["errors"] = [
        "Movement investigation failed",
    ]

    response = generate_response(state)

    assert response["status"] == "partial"

    assert "158" in response["final_answer"]

    assert "partially completed" in response["final_answer"]


# --------------------------------------------------
# LangGraph reasoning safeguards
# --------------------------------------------------


class MockPlanner:

    def __init__(self, responses):

        self.responses = list(responses)
        self.calls = 0

    def invoke(self, messages):

        self.calls += 1

        return self.responses.pop(0)


def test_planner_cannot_execute_arbitrary_sql():

    planner = MockPlanner([
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "execute_arbitrary_sql",
                    "args": {},
                    "id": "forbidden-001",
                },
            ],
        ),
    ])

    graph = build_agent_graph(
        planner=planner,
        finalize=True,
    )

    state = graph.invoke(
        create_initial_state(
            "Investigate historical warehouse inventory trends."
        )
    )

    assert state["tool_call_count"] == 0

    assert not state["evidence"]

    assert not state["tool_results"]

    assert state["errors"]

    assert any(
        "unauthorised tool" in error.lower()
        for error in state["errors"]
    )

    assert state["status"] == "insufficient_evidence"


def test_planner_cannot_remove_explicit_warehouse():

    planner = MockPlanner([
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "inventory_lookup",
                    "args": {
                        "sku": "SYN-CT-00176",
                        "warehouse": "null",
                    },
                    "id": "scope-001",
                },
            ],
        ),
    ])

    graph = build_agent_graph(
        planner=planner,
        finalize=True,
    )

    state = graph.invoke(
        create_initial_state(
            "Show inventory for SYN-CT-00176 in Bridgwater."
        )
    )

    assert state["tool_call_count"] == 0

    assert not state["evidence"]

    assert state["errors"]