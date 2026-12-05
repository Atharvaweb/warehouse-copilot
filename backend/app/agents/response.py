from decimal import Decimal, InvalidOperation
from langchain_core.messages import AIMessage
from backend.app.agents.state import (
    WarehouseAgentState,
)


SYNTHETIC_DISCLAIMER = (
    "Based on synthetic historical warehouse data. "
    "Not live operational information."
)


def format_quantity(value) -> str:

    if value is None:

        return "Not available"

    if isinstance(value, bool):

        return "Not available"

    try:

        number = Decimal(str(value))

        if not number.is_finite():

            return "Not available"

        if number == number.to_integral_value():

            return f"{number:,.0f}"

        return (
            f"{number:,.4f}"
            .rstrip("0")
            .rstrip(".")
        )

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):

        return "Not available"


def format_probability(value) -> str:

    if value is None:

        return "Not available"

    if isinstance(value, bool):

        return "Not available"

    try:

        probability = Decimal(str(value))

        if not probability.is_finite():

            return "Not available"

        if not Decimal("0") <= probability <= Decimal("1"):

            return "Not available"

        return f"{probability * 100:.2f}%"

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):

        return "Not available"


def format_label(value) -> str:

    if value is None:

        return "Not available"

    return str(value).replace("_", " ")


def format_evidence_references(
    state: WarehouseAgentState,
) -> str:

    if not state["citations"]:

        return ""

    lines = [

        "### Supporting evidence",

        *[
            f"- {citation}"
            for citation in state["citations"]
        ],
    ]

    return "\n".join(lines)


def format_investigation_limitations(
    state: WarehouseAgentState,
) -> str:

    limitations = []

    if state["status"] == "limit_reached":

        limitations.append(
            "The investigation reached its execution limit."
        )

    if state["errors"]:

        limitations.append(
            "One or more investigation steps failed."
        )

    if state["warnings"]:

        limitations.append(
            "Review the investigation activity for "
            "warnings and argument corrections."
        )

    if any(

        item["status"] == "no_results"

        for item in state["tool_results"]

    ):

        limitations.append(
            "Some requested records or historical "
            "snapshots were unavailable."
        )

    if any(

        item["status"] == "insufficient_evidence"

        for item in state["tool_results"]

    ):

        limitations.append(
            "Some requested conclusions could not "
            "be supported by the retrieved evidence."
        )

    if not limitations:

        return ""

    return "\n".join([

        "### Investigation limitations",

        *[
            f"- {item}"
            for item in limitations
        ],
    ])

from langchain_core.messages import AIMessage


def generate_response(
    state: WarehouseAgentState,
) -> dict:

    from backend.app.agents.response_templates import (
        RESPONSE_TEMPLATES,
    )

    sections = []
    successful_results = 0
    formatting_failures = 0

    previous_status = state["status"]
    errors = list(state["errors"])

    for execution in state["tool_results"]:

        name = execution["tool_name"]
        result = execution.get("result")

        if execution["status"] != "success":
            continue

        if not isinstance(result, dict):
            formatting_failures += 1
            errors.append(
                f"Invalid response result for {name}"
            )
            continue

        template = RESPONSE_TEMPLATES.get(name)

        if template is None:
            formatting_failures += 1
            errors.append(
                f"No response template for {name}"
            )
            continue

        try:
            section = template(result)

        except Exception:
            formatting_failures += 1
            errors.append(
                f"Response formatting failed for {name}"
            )
            continue

        sections.append(section)
        successful_results += 1

    incomplete_results = any(
        item["status"] != "success"
        for item in state["tool_results"]
    )

    if successful_results:

        if previous_status == "limit_reached":

            final_status = "limit_reached"

        elif previous_status == "failed":

            final_status = "failed"

        elif (
            formatting_failures
            or errors
            or incomplete_results
        ):

            final_status = "partial"

        else:

            final_status = "completed"

        if final_status == "completed":

            introduction = (
                "Here are the findings from the "
                "warehouse investigation."
            )

        else:

            introduction = (
                "Here are the available findings from "
                "the partially completed investigation."
            )

        sections.insert(0, introduction)

    elif previous_status == "failed" or formatting_failures:

        sections.append(
            "I could not complete this investigation "
            "because an internal processing step failed. "
            "No unsupported operational conclusions "
            "have been generated."
        )

        final_status = "failed"

    elif previous_status == "limit_reached":

        sections.append(
            "The investigation reached its execution "
            "limit before sufficient evidence was collected."
        )

        final_status = "limit_reached"

    elif previous_status == "clarification_required":

        sections.append(
            "Please provide the missing operational "
            "identifier or additional investigation details."
        )

        final_status = "clarification_required"

    else:

        sections.append(
            "I could not establish a supported answer "
            "from the available warehouse evidence. "
            "Please check the material or order reference, "
            "or provide more specific investigation details."
        )

        final_status = "insufficient_evidence"

    response_state = {
        **state,
        "errors": errors,
    }

    if successful_results:

        references = format_evidence_references(
            response_state
        )

        if references:
            sections.append(references)

    limitations = format_investigation_limitations(
        response_state
    )

    if limitations:
        sections.append(limitations)

    sections.append(SYNTHETIC_DISCLAIMER)

    answer = "\n\n".join(sections)

    return {
        "final_answer": answer,
        "status": final_status,
        "errors": errors,
        "messages": [
            AIMessage(content=answer)
        ],
    }