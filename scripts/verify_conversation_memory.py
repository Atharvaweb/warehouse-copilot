import json

from backend.app.agents.session import (
    WarehouseConversation,
)

from backend.app.agents.config import (
    AGENT_REPORT_DIR,
    ensure_agent_directories,
)

from backend.app.agents.memory import (
    extract_conversation_context,
)


class DisabledPlanner:

    def invoke(self, messages):

        raise AssertionError(
            "These conversation scenarios "
            "must not invoke an LLM"
        )


def main():

    ensure_agent_directories()

    conversation = WarehouseConversation(
        planner=DisabledPlanner()
    )

    checks = {}

    records = []

    def ask(query):

        response = conversation.ask(query)

        state = response["state"]

        selected = [
            item["tool_name"]
            for item in state["tool_results"]
        ]

        record = {

            "query": query,

            "resolved_query":
                response["resolved_query"],

            "context_used":
                response["context_used"],

            "status": state["status"],

            "selected_tools": selected,

            "tool_calls":
                state["tool_call_count"],

            "evidence_count":
                len(state["evidence"]),

            "latency_ms":
                state["execution_ms"],
        }

        records.append(record)

        print("\n" + "=" * 60)

        print(
            json.dumps(
                record,
                indent=2,
            )
        )

        return response

    # Material conversation

    first = ask(
        "Show inventory for SYN-CT-00176."
    )

    checks["Initial inventory investigation"] = (
        first["state"]["status"] == "completed"
    )

    second = ask(
        "Show its movement history."
    )

    checks["Material reference resolution"] = (
        second["context_used"]
        and "SYN-CT-00176"
        in second["resolved_query"]
        and second["state"]["status"] == "completed"
        and [
            item["tool_name"]
            for item in second["state"]["tool_results"]
        ] == ["stock_movement_analysis"]
    )

    third = ask(
        "How much of it is available?"
    )

    checks["Second material follow-up"] = (
        third["context_used"]
        and third["state"]["status"] == "completed"
        and "158" in third["state"]["final_answer"]
    )

    checks["Fresh execution counters"] = all(

        response["state"]["tool_call_count"] == 1

        for response in [
            first,
            second,
            third,
        ]
    )

    checks["Fresh evidence per request"] = all(

        len(response["state"]["evidence"]) == 1

        for response in [
            first,
            second,
            third,
        ]
    )

    # Switch to order conversation

    fourth = ask(
        "Track order SYN-CO-00005021."
    )

    checks["Explicit order switches context"] = (
        fourth["state"]["status"] == "completed"
        and conversation.context.sku is None
        and conversation.context.call_off_number
        == "SYN-CO-00005021"
    )

    fifth = ask(
        "What is its delay risk?"
    )

    checks["Order reference resolution"] = (
        fifth["context_used"]
        and "SYN-CO-00005021"
        in fifth["resolved_query"]
        and fifth["state"]["status"] == "completed"
        and [
            item["tool_name"]
            for item in fifth["state"]["tool_results"]
        ] == ["order_delay_risk_prediction"]
    )

    checks["Historical risk answer"] = (
        "CRITICAL"
        in fifth["state"]["final_answer"]
    )

    # Missing context

    sixth = ask(
        "Show its movement history."
    )

    checks["Missing material context clarified"] = (
        sixth["state"]["status"]
        == "clarification_required"
        and sixth["state"]["tool_call_count"] == 0
    )

    # Session isolation

    other = WarehouseConversation(
        planner=DisabledPlanner()
    )

    isolated = other.ask(
        "What is its delay risk?"
    )

    checks["Independent conversation identifiers"] = (
        other.conversation_id
        != conversation.conversation_id
    )

    checks["Session isolation"] = (
        isolated["state"]["status"]
        == "clarification_required"
        and isolated["state"]["tool_call_count"] == 0
    )

    # History verification

    history = conversation.get_history()

    checks["Conversation history retained"] = (
        len(history) == 6
    )

    checks["Original follow-up preserved"] = (
        history[1]["user_query"]
        == "Show its movement history."
    )

    checks["Resolved follow-up retained"] = (
        "SYN-CT-00176"
        in history[1]["resolved_query"]
    )

    checks["Unique request identifiers"] = (
        len({
            turn["request_id"]
            for turn in history
        })
        == len(history)
    )

    # Explicit missing order

    seventh = ask(
        "Where is my customer order?"
    )

    checks["Missing order reference clarified"] = (
        seventh["state"]["status"]
        == "clarification_required"
        and seventh["state"]["tool_call_count"] == 0
    )

    checks["History limit enforced"] = (
        len(conversation.get_history()) == 6
    )

    # Ambiguous entity context

    ambiguous_state = {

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
    }

    ambiguous_context = (
        extract_conversation_context(
            ambiguous_state
        )
    )

    checks["Ambiguous material context not selected"] = (
        ambiguous_context.sku is None
    )

    # Clear conversation

    conversation.clear()

    checks["Conversation reset"] = (
        not conversation.get_history()
        and conversation.context.sku is None
        and conversation.context.call_off_number is None
    )

    print(
        "\n========== CONVERSATION CHECKS =========="
    )

    for name, passed in checks.items():

        print(
            name,
            "|",
            "PASS" if passed else "FAIL",
        )

    passed = sum(checks.values())

    report = {

        "checks_passed": passed,

        "total_checks": len(checks),

        "checks": checks,

        "scenarios": records,
    }

    report_path = (
        AGENT_REPORT_DIR
        / "conversation_memory_verification.json"
    )

    report_path.write_text(

        json.dumps(
            report,
            indent=2,
        ),

        encoding="utf-8",
    )

    print(
        "\nChecks passed:",
        passed,
        "/",
        len(checks),
    )

    print("Report:", report_path)

    assert all(checks.values())

    print(
        "\nCONVERSATION MEMORY VERIFIED"
    )


if __name__ == "__main__":

    main()