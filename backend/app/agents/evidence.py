from backend.app.agents.tool_registry import (
    TOOL_SOURCE_TYPES,
)


def collect_evidence(
    execution: dict,
    start_index: int = 1,
) -> list[dict]:

    if execution["status"] != "success":

        return []

    result = execution["result"]

    if not isinstance(result, dict):

        return []

    tool_name = execution["tool_name"]

    source_type = TOOL_SOURCE_TYPES[
        tool_name
    ]

    evidence = []

    if source_type == "sop":

        if not result.get(
            "relevance_gate",
            {},
        ).get("accepted", False):

            return []

        for index, passage in enumerate(

            result.get("evidence", []),

            start=start_index,
        ):

            citation = passage.get(
                "citation"
            )

            if not citation:

                continue

            evidence.append({

                "evidence_id":
                    f"E{index:03d}",

                "source_type": "sop",

                "tool_name": tool_name,

                "reference": citation,

                "content": passage,

                "synthetic": True,
            })

        return evidence

    # Preserve database and ML results.
    # Evidence IDs reference the actual tool result,
    # not a fabricated database citation.

    arguments = execution["arguments"]

    reference = (

        arguments.get("call_off_number")

        or arguments.get("sku")

        or arguments.get("discrepancy_reference")

        or arguments.get("movement_reference")

        or arguments.get("warehouse")

        or tool_name
    )

    evidence.append({

        "evidence_id":
            f"E{start_index:03d}",

        "source_type": source_type,

        "tool_name": tool_name,

        "reference": str(reference),

        "content": result,

        "synthetic": True,
    })

    return evidence


def collect_citations(
    evidence: list[dict],
) -> list[str]:

    citations = []

    for item in evidence:

        citation = (

            f"[{item['evidence_id']}] "

            f"{item['reference']}"
        )

        if citation not in citations:

            citations.append(citation)

    return citations