import json

from backend.app.agents.executor import (
    execute_tool_call,
)


SCENARIOS = [

    (
        "inventory_lookup",
        {
            "sku": "SYN-CT-00176",
        },
        [
            "filters",
            "summary",
            "summary_truncated",
            "positions",
            "pagination",
            "evidence",
        ],
    ),

    (
        "stock_movement_analysis",
        {
            "sku": "SYN-CT-00176",
        },
        [
            "statistics",
            "summary",
            "summary_truncated",
            "movements",
            "pagination",
            "evidence",
        ],
    ),

    (
        "discrepancy_investigation",
        {
            "severity": "CRITICAL",
            "unresolved_only": True,
        },
        [
            "statistics",
            "severity_breakdown",
            "root_causes",
            "discrepancies",
            "evidence",
            "interpretation_notes",
        ],
    ),

    (
        "order_status_investigation",
        {
            "call_off_number": "SYN-CO-00000214",
        },
        [
            "order",
            "statistics",
            "progress",
            "findings",
            "lines",
            "evidence",
            "interpretation_notes",
        ],
    ),

    (
        "order_delay_risk_prediction",
        {
            "call_off_number": "SYN-CO-00005021",
        },
        [
            "assessment_type",
            "order",
            "snapshot",
            "prediction",
            "operational_indicators",
            "evidence",
            "interpretation_notes",
        ],
    ),

    (
        "warehouse_sop_retrieval",
        {
            "query": "Explain SOP-INV-002",
            "document_id": "SOP-INV-002",
            "top_k": 3,
        },
        [
            "result_count",
            "relevance_gate",
            "evidence",
            "interpretation_notes",
        ],
    ),
]


def compact_preview(value, depth=0):

    if depth >= 5:

        return "[Nested content omitted]"

    if isinstance(value, list):

        return {
            "total_items": len(value),

            "first_items": [

                compact_preview(
                    item,
                    depth + 1,
                )

                for item in value[:2]
            ],
        }

    if isinstance(value, dict):

        return {

            key: compact_preview(
                item,
                depth + 1,
            )

            for key, item in value.items()
        }

    if isinstance(value, str):

        if len(value) > 1000:

            return (
                value[:1000]
                + " [Preview truncated]"
            )

    return value


def main():

    print(
        "\n========== AGENT EVIDENCE INSPECTION =========="
    )

    for index, (
        name,
        arguments,
        fields,
    ) in enumerate(SCENARIOS, start=1):

        print("\n" + "=" * 70)

        print("Tool:", name)

        execution = execute_tool_call({

            "call_id":
                f"evidence-inspection-{index:03d}",

            "tool_name": name,

            "arguments": arguments,
        })

        print("Status:", execution["status"])

        print("Error:", execution["error"])

        result = execution.get("result") or {}

        selected = {

            key: compact_preview(result[key])

            for key in fields

            if key in result
        }

        print(
            json.dumps(
                selected,
                indent=2,
                default=str,
            )
        )

    print("\nEVIDENCE INSPECTION COMPLETED")


if __name__ == "__main__":

    main()