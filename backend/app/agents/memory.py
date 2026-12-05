import re

from dataclasses import dataclass

from backend.app.agents.state import (
    WarehouseAgentState,
)


@dataclass(frozen=True)
class ConversationContext:

    sku: str | None = None

    call_off_number: str | None = None


@dataclass(frozen=True)
class ContextResolution:

    original_query: str

    resolved_query: str

    context_used: bool = False

    clarification: str | None = None


def extract_conversation_context(
    state: WarehouseAgentState,
) -> ConversationContext:

    skus = set()

    orders = set()

    for execution in state["tool_results"]:

        if execution["status"] != "success":
            continue

        arguments = execution["arguments"]

        sku = arguments.get("sku")

        order = arguments.get("call_off_number")

        if (
            isinstance(sku, str)
            and sku.strip()
            and not arguments.get("warehouse")
        ):

            skus.add(sku.upper())

        if isinstance(order, str) and order.strip():

            orders.add(order.upper())
            # Do not carry an unscoped material reference
    # forward if any successful investigation used
    # an explicit warehouse restriction.

    if any(
        execution["status"] == "success"
        and execution["arguments"].get("warehouse")
        for execution in state["tool_results"]
    ):

        skus.clear()
    return ConversationContext(

        sku=(
            next(iter(skus))
            if len(skus) == 1
            else None
        ),

        call_off_number=(
            next(iter(orders))
            if len(orders) == 1
            else None
        ),
    )


def resolve_context(
    query: str,
    context: ConversationContext,
) -> ContextResolution:

    normalized = re.sub(
        r"\s+",
        " ",
        query.strip().lower(),
    ).rstrip("?.")

    # Material movement follow-ups

    movement_followups = {
        "show its movement history",
        "show its stock movements",
        "show movement history for this material",
        "where has this material moved",
        "show its historical stock movements",
    }

    if normalized in movement_followups:

        if not context.sku:

            return ContextResolution(
                original_query=query,
                resolved_query=query,
                clarification=(
                    "Which material should I investigate? "
                    "Please provide its SKU."
                ),
            )

        return ContextResolution(
            original_query=query,
            resolved_query=(
                f"Show historical stock movements "
                f"for SKU {context.sku}."
            ),
            context_used=True,
        )

    # Material availability follow-ups

    inventory_followups = {
        "how much of it is available",
        "how much is available to pick",
        "show its inventory",
        "check its available stock",
        "what about its availability",
    }

    if normalized in inventory_followups:

        if not context.sku:

            return ContextResolution(
                original_query=query,
                resolved_query=query,
                clarification=(
                    "Please provide the material SKU "
                    "so I can check its availability."
                ),
            )

        return ContextResolution(
            original_query=query,
            resolved_query=(
                f"Check available stock for "
                f"{context.sku}."
            ),
            context_used=True,
        )

    # Order delay risk follow-ups

    risk_followups = {
        "what is its delay risk",
        "predict its delay risk",
        "is this order at risk of delay",
        "what about its delay risk",
        "predict the delay risk for this order",
    }

    if normalized in risk_followups:

        if not context.call_off_number:

            return ContextResolution(
                original_query=query,
                resolved_query=query,
                clarification=(
                    "Which customer order should I assess? "
                    "Please provide its call-off number."
                ),
            )

        return ContextResolution(
            original_query=query,
            resolved_query=(
                f"Predict delay risk for order "
                f"{context.call_off_number}."
            ),
            context_used=True,
        )

    # Order status follow-ups

    order_followups = {
        "what is its status",
        "show its fulfilment status",
        "track this order",
        "what happened to this order",
        "show the status of this order",
    }

    if normalized in order_followups:

        if not context.call_off_number:

            return ContextResolution(
                original_query=query,
                resolved_query=query,
                clarification=(
                    "Please provide the customer "
                    "order reference."
                ),
            )

        return ContextResolution(
            original_query=query,
            resolved_query=(
                f"Track order "
                f"{context.call_off_number}."
            ),
            context_used=True,
        )

    # Explicit missing-reference requests

    missing_order_requests = {
        "where is my customer order",
        "where is my order",
        "track my order",
        "what is the status of my order",
        "predict delay risk for my order",
    }

    if normalized in missing_order_requests:

        return ContextResolution(
            original_query=query,
            resolved_query=query,
            clarification=(
                "Please provide the exact customer "
                "call-off number."
            ),
        )

    # No safe context resolution available.

    return ContextResolution(
        original_query=query,
        resolved_query=query,
    )