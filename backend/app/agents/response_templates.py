from backend.app.agents.response import (
    format_quantity as qty,
    format_probability as pct,
    format_label as label,
)


MAX_DISPLAY_ROWS = 10


def inventory_response(result: dict) -> str:

    rows = result.get("summary", [])

    lines = [
        "### Inventory availability",
    ]

    if not rows:
        return "No inventory summary was returned."

    for row in rows[:MAX_DISPLAY_ROWS]:

        unit = row.get("unit_of_measure", "")

        lines.extend([
            "",
            f"**{row.get('sku', 'Unknown SKU')}**",
            f"Material: {row.get('item_name', 'Unknown')}",
            f"Warehouse: {row.get('warehouse_name', 'Unknown')}",
            "",
            f"- Physical stock: {qty(row.get('on_hand_quantity'))} {unit}",
            f"- Reserved stock: {qty(row.get('reserved_quantity'))} {unit}",
            f"- Restricted stock: {qty(row.get('restricted_quantity'))} {unit}",
            f"- Available to pick: {qty(row.get('available_to_pick_quantity'))} {unit}",
            f"- Inventory positions: {qty(row.get('inventory_positions'))}",
        ])

    if (
        result.get("summary_truncated")
        or len(rows) > MAX_DISPLAY_ROWS
    ):
        lines.append(
            "\nOnly part of the inventory summary is displayed."
        )

    pagination = result.get("pagination", {})

    if pagination.get("has_more"):
        lines.append(
            "\nAdditional inventory position records are available."
        )

    return "\n".join(lines)


def movement_response(result: dict) -> str:

    statistics = result.get("statistics", {})
    rows = result.get("summary", [])
    movements = result.get("movements", [])
    pagination = result.get("pagination", {})

    lines = [
        "### Stock movement investigation",
        "",
        f"- Total movements: {qty(statistics.get('total_movements'))}",
        f"- First movement: {label(statistics.get('first_movement_at'))}",
        f"- Latest movement: {label(statistics.get('last_movement_at'))}",
        "",
        "**Movement breakdown**",
    ]

    for row in rows[:MAX_DISPLAY_ROWS]:

        unit = row.get("unit_of_measure", "")

        lines.append(
            f"- {row.get('sku', 'Unknown SKU')} | "
            f"{label(row.get('movement_type'))}: "
            f"{qty(row.get('movement_count'))} transactions, "
            f"{qty(row.get('moved_quantity'))} {unit} moved, "
            f"net change {qty(row.get('net_stock_change'))} {unit}"
        )

    if (
        result.get("summary_truncated")
        or len(rows) > MAX_DISPLAY_ROWS
    ):
        lines.append(
            "\nThe movement summary is incomplete."
        )

    if movements:

        lines.extend([
            "",
            "**Examples from the returned transactions**",
        ])

        for movement in movements[:3]:

            lines.append(
                f"- {movement.get('movement_reference')}: "
                f"{label(movement.get('movement_type'))}, "
                f"{qty(movement.get('quantity'))} "
                f"{movement.get('unit_of_measure', '')}, "
                f"{label(movement.get('performed_at'))}"
            )

    lines.append(
        f"\nReturned transaction records: "
        f"{qty(pagination.get('returned_movements'))} "
        f"of {qty(pagination.get('total_movements'))}."
    )

    if pagination.get("has_more"):
        lines.append(
            "Further transaction records are available."
        )

    return "\n".join(lines)


def discrepancy_response(result: dict) -> str:

    statistics = result.get("statistics", {})
    root_causes = result.get("root_causes", [])
    discrepancies = result.get("discrepancies", [])
    severity = result.get("severity_breakdown", [])

    lines = [
        "### Stock discrepancy investigation",
        "",
        f"- Total discrepancies: {qty(statistics.get('total_discrepancies'))}",
        f"- Unresolved: {qty(statistics.get('unresolved_discrepancies'))}",
        f"- Resolved: {qty(statistics.get('resolved_discrepancies'))}",
        f"- Critical: {qty(statistics.get('critical_discrepancies'))}",
        "",
        "**Recorded investigation statuses**",
    ]

    for row in severity[:MAX_DISPLAY_ROWS]:

        lines.append(
            f"- {label(row.get('severity'))}: "
            f"{label(row.get('status'))} — "
            f"{qty(row.get('discrepancy_count'))} cases"
        )

    lines.extend([
        "",
        "**Recorded root causes**",
    ])

    for row in root_causes[:MAX_DISPLAY_ROWS]:

        lines.append(
            f"- {label(row.get('root_cause_code'))}: "
            f"{qty(row.get('discrepancy_count'))} cases"
        )

    if discrepancies:

        lines.extend([
            "",
            "**Example discrepancy records**",
        ])

        for row in discrepancies[:3]:

            count = row.get("count_evidence") or {}

            lines.extend([
                "",
                f"Reference: {row.get('discrepancy_reference')}",
                f"- SKU: {row.get('sku')}",
                f"- System count: {qty(count.get('expected_quantity'))}",
                f"- Physical count: {qty(count.get('counted_quantity'))}",
                f"- Variance: {qty(row.get('variance_quantity'))}",
                f"- Status: {label(row.get('status'))}",
            ])

    lines.append(
        "\nRecorded root causes are not independently "
        "verified causal conclusions."
    )

    lines.append(
        "Displayed discrepancy records are examples, "
        "not necessarily the complete investigation history."
    )

    return "\n".join(lines)


def order_response(result: dict) -> str:

    order = result.get("order", {})
    statistics = result.get("statistics", {})
    progress = result.get("progress", {})
    findings = result.get("findings", [])
    order_lines = result.get("lines", [])

    lines = [
        "### Order fulfilment investigation",
        "",
        f"**Order: {order.get('call_off_number', 'Unknown')}**",
        "",
        f"- Recorded status: {label(order.get('status'))}",
        f"- Warehouse: {label(order.get('warehouse_name'))}",
        f"- Priority: {label(order.get('priority'))}",
        f"- Required delivery: {label(order.get('required_delivery_at'))}",
        f"- Deadline outcome: {label(statistics.get('deadline_outcome'))}",
        f"- Active material lines: {qty(statistics.get('active_lines'))}",
        "",
        "**Fulfilment progress**",
        "",
        f"- Allocation: {pct(progress.get('allocation_ratio'))}",
        f"- Picking: {pct(progress.get('picking_ratio'))}",
        f"- Dispatch: {pct(progress.get('dispatch_ratio'))}",
        f"- Acceptance: {pct(progress.get('acceptance_ratio'))}",
    ]

    if findings:

        lines.extend([
            "",
            "**Recorded operational findings**",
        ])

        for finding in findings[:MAX_DISPLAY_ROWS]:

            lines.append(
                f"- {finding}"
            )

    if order_lines:

        lines.extend([
            "",
            "**Material-line details**",
        ])

        for row in order_lines[:5]:

            unit = row.get("unit_of_measure", "")

            lines.extend([
                "",
                f"SKU: {row.get('sku')}",
                f"- Required: {qty(row.get('required_quantity'))} {unit}",
                f"- Allocated: {qty(row.get('allocated_quantity'))} {unit}",
                f"- Picked: {qty(row.get('picked_quantity'))} {unit}",
                f"- Dispatched: {qty(row.get('dispatched_quantity'))} {unit}",
                f"- Accepted: {qty(row.get('accepted_quantity'))} {unit}",
                f"- Accepted by deadline: {qty(row.get('accepted_by_deadline'))} {unit}",
            ])

        if len(order_lines) > 5:
            lines.append(
                "\nAdditional material lines are available."
            )

    lines.append(
        "\nProgress percentages represent averages "
        "of individual material-line ratios."
    )

    return "\n".join(lines)


def risk_response(result: dict) -> str:

    order = result.get("order", {})
    snapshot = result.get("snapshot", {})
    prediction = result.get("prediction", {})
    indicators = result.get("operational_indicators", [])

    lines = [
        "### Historical order delay risk assessment",
        "",
        f"**Order: {order.get('call_off_number', 'Unknown')}**",
        "",
        f"- Model-estimated delay score: {pct(prediction.get('delay_probability'))}",
        f"- Risk level: {label(prediction.get('risk_level'))}",
        f"- Classification: {label(prediction.get('prediction'))}",
        f"- Decision threshold: {pct(prediction.get('decision_threshold'))}",
        f"- Assessment timestamp: {label(snapshot.get('snapshot_at'))}",
        f"- Required delivery: {label(order.get('required_delivery_at'))}",
        f"- Hours until deadline at assessment: {qty(snapshot.get('hours_until_deadline'))}",
        "",
        "**Operational snapshot**",
        "",
        f"- Allocation progress: {pct(snapshot.get('allocation_ratio'))}",
        f"- Picking progress: {pct(snapshot.get('picking_ratio'))}",
        f"- Dispatch progress: {pct(snapshot.get('dispatch_ratio'))}",
        f"- Stock coverage: {pct(snapshot.get('stock_coverage_ratio'))}",
        f"- Quality-held material lines: {qty(snapshot.get('quality_hold_line_count'))}",
        f"- Blocked picking tasks: {qty(snapshot.get('blocked_picking_tasks'))}",
        f"- Warehouse task backlog: {qty(snapshot.get('warehouse_task_backlog'))}",
    ]

    if indicators:

        lines.extend([
            "",
            "**Observed risk indicators**",
        ])

        for indicator in indicators[:MAX_DISPLAY_ROWS]:

            lines.append(
                f"- {label(indicator.get('indicator'))}"
            )

    lines.extend([
        "",
        f"Model version: {label(prediction.get('model_version'))}.",
        f"Calibration: {label(prediction.get('calibration_method'))}.",
        "",
        "This is a retrospective estimate from a historical "
        "snapshot, not a live prediction or a confirmed "
        "delivery outcome.",
        "",
        "Risk indicators are not independently verified causes "
        "of delay. The model score is not a calibrated guarantee.",
    ])

    return "\n".join(lines)


def sop_response(result: dict) -> str:

    gate = result.get("relevance_gate") or {}

    if not gate.get("accepted"):

        return (
            "The retrieved procedure evidence "
            "did not meet the relevance requirement."
        )

    passages = result.get("evidence", [])

    lines = [
        "### Retrieved warehouse procedure evidence",
        "",
        "The following excerpts were retrieved from "
        "synthetic operating procedures. Their relevance "
        "does not guarantee that they fully answer your question.",
    ]

    for passage in passages[:5]:

        lines.extend([
            "",
            f"**{passage.get('title', 'Procedure')}**",
            "",
            f"Section: {passage.get('section_heading', 'Unknown')}",
            "",
            passage.get("text", ""),
            "",
            passage.get("citation", ""),
        ])

    if len(passages) > 5:
        lines.append(
            "\nAdditional retrieved passages are available."
        )

    lines.append(
        "\nThese are fictional demonstration procedures. "
        "Actual workplace activities require approved "
        "site procedures and appropriate authorisation."
    )

    return "\n".join(lines)


RESPONSE_TEMPLATES = {
    "inventory_lookup": inventory_response,
    "stock_movement_analysis": movement_response,
    "discrepancy_investigation": discrepancy_response,
    "order_status_investigation": order_response,
    "order_delay_risk_prediction": risk_response,
    "warehouse_sop_retrieval": sop_response,
}