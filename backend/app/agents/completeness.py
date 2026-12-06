from backend.app.agents.intent import (
    analyze_intent,
)


def investigation_is_complete(state):

    analysis = analyze_intent(
        state["user_query"]
    )

    if analysis.confidence == "low":
        return False

    if state.get("errors"):
        return False

    if state.get("pending_tool_calls"):
        return False

    if not state.get("evidence"):
        return False

    entities = analysis.entities

    # Multiple references may require further
    # investigations using the same tool.

    if any(

        len(values) > 1

        for values in [

            entities.skus,

            entities.call_off_numbers,

            entities.discrepancy_references,

            entities.warehouse_codes,

            entities.document_ids,

            entities.movement_references,
        ]
    ):

        return False

    required_tools = set(
        analysis.candidate_tools
    )

    executions = state.get(
        "tool_results",
        [],
    )

    if not executions:

        return False

    if any(

        item.get("status") != "success"

        for item in executions
    ):

        return False

    successful_tools = {

        item["tool_name"]

        for item in executions
    }

    if successful_tools != required_tools:

        return False

    if len(executions) != len(required_tools):

        return False

    evidence_tools = {

        item["tool_name"]

        for item in state["evidence"]
    }

    if not required_tools.issubset(
        evidence_tools
    ):

        return False

    for execution in executions:

        name = execution["tool_name"]

        arguments = execution.get(
            "arguments",
            {},
        )

        result = execution.get(
            "result",
            {},
        )

        if not isinstance(result, dict):

            return False

        if name in {

            "inventory_lookup",

            "stock_movement_analysis",
        }:

            if entities.skus:

                if arguments.get("sku") != (
                    entities.skus[0]
                ):

                    return False

        if name == "stock_movement_analysis":

            if entities.movement_references:

                if arguments.get(
                    "movement_reference"
                ) != entities.movement_references[0]:

                    return False

        if name == "discrepancy_investigation":

            if entities.discrepancy_references:

                if arguments.get(
                    "discrepancy_reference"
                ) != entities.discrepancy_references[0]:

                    return False

            if entities.skus:

                if arguments.get("sku") != (
                    entities.skus[0]
                ):

                    return False

        if name in {

            "order_status_investigation",

            "order_delay_risk_prediction",
        }:

            if entities.call_off_numbers:

                if arguments.get(
                    "call_off_number"
                ) != entities.call_off_numbers[0]:

                    return False

        if name == "warehouse_sop_retrieval":

            gate = result.get(
                "relevance_gate",
                {},
            ) or {}

            if not gate.get("accepted"):

                return False

            if not result.get("evidence"):

                return False

            if entities.document_ids:

                if arguments.get(
                    "document_id"
                ) != entities.document_ids[0]:

                    return False

        if result.get("summary_truncated"):

            return False

    return True
