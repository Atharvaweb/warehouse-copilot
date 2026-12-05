import json
import logging

from datetime import datetime, timezone
from time import perf_counter

from pydantic import ValidationError

from backend.app.agents.tool_registry import (
    get_tool_registry,
)

from backend.app.agents.state import (
    AgentToolCall,
)


logger = logging.getLogger(__name__)


def utc_now():

    return datetime.now(
        timezone.utc
    ).isoformat()


def tool_call_fingerprint(
    call: AgentToolCall,
) -> str:

    return json.dumps(

        {
            "tool_name": call["tool_name"],
            "arguments": call["arguments"],
        },

        sort_keys=True,

        separators=(",", ":"),

        allow_nan=False,
    )


def classify_result(result: dict) -> str:

    status = result.get("status")

    if status in {
        "no_results",
        "not_found",
        "no_snapshot_available",
        "outside_dataset_period",
    }:

        return "no_results"

    if status == "insufficient_evidence":

        return "insufficient_evidence"

    if status in {
        "error",
        "failed",
    }:

        return "error"

    if status in {
        None,
        "success",
        "ok",
    }:

        return "success"

    return "error"


def execute_tool_call(
    call: AgentToolCall,
) -> dict:

    started = perf_counter()

    started_at = utc_now()

    name = call["tool_name"]

    arguments = call["arguments"]

    registry = get_tool_registry()

    result = None

    error = None

    status = "error"

    try:

        if name not in registry:

            status = "rejected"

            raise ValueError(
                "Tool is not registered or authorised"
            )

        if not isinstance(arguments, dict):

            status = "rejected"

            raise ValueError(
                "Tool arguments must be an object"
            )

        tool = registry[name]

        unknown_fields = (

            set(arguments)

            - set(
                tool.args_schema.model_fields
            )
        )

        if unknown_fields:

            status = "rejected"

            raise ValueError(
                "Unknown tool arguments: "
                f"{sorted(unknown_fields)}"
            )

        validated = tool.args_schema.model_validate(
            arguments
        )

        validated_arguments = validated.model_dump()

        result = tool.invoke(
            validated_arguments
        )

        if not isinstance(result, dict):

            raise TypeError(
                "Tool result must be a dictionary"
            )

        # Verify JSON compatibility before storing
        # results in agent state.

        json.dumps(
            result,
            allow_nan=False,
        )

        status = classify_result(result)

        if status == "error":

            error = (
                "Tool reported an unsuccessful "
                "or unrecognised execution status"
            )

    except ValidationError:

        status = "rejected"

        error = "Tool arguments failed validation"

        result = None

    except ValueError as exc:

        status = "rejected"

        error = str(exc)

        result = None

    except Exception:

        status = "error"

        error = "Operational tool execution failed"

        result = None

        logger.exception(
            "Tool execution failure | tool=%s",
            name,
        )

    execution_ms = round(

        (perf_counter() - started) * 1000,

        3,
    )

    event = {

        "call_id": call["call_id"],

        "tool_name": name,

        "arguments": arguments,

        "status": status,

        "started_at": started_at,

        "execution_ms": execution_ms,

        "error": error,
    }

    logger.info(

        "Agent tool event | tool=%s | "
        "status=%s | execution_ms=%.3f",

        name,

        status,

        execution_ms,
    )

    return {

        "call_id": call["call_id"],

        "tool_name": name,

        "arguments": arguments,

        "status": status,

        "result": result,

        "error": error,

        "event": event,
    }