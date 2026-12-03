from collections import defaultdict
from copy import deepcopy
from decimal import Decimal

import pytest

from scripts.synthetic.config import get_config
from scripts.synthetic.randomness import RandomContext
from scripts.synthetic.master_data import (
    generate_master_data,
)

from scripts.synthetic.inbound import (
    generate_inbound_operations,
    reconcile_purchase_order_statuses,
)


@pytest.fixture(scope="module")
def inbound_data():

    config = get_config("full")

    rng = RandomContext(config.seed)

    master = generate_master_data(
        config,
        rng,
    )

    return generate_inbound_operations(
        config,
        master,
        rng,
    )


# TEST 01 - Purchase order line reconciliation

def test_purchase_order_line_statuses(
    inbound_data,
):

    asn_lookup = {
        (
            row["asn_number"],
            row["line_number"],
        ): row
        for row in inbound_data[
            "inbound_shipment_lines"
        ]
    }

    receipts = {
        row["grn_number"]: row
        for row in inbound_data[
            "goods_receipts"
        ]
    }

    totals = defaultdict(Decimal)

    for receipt_line in inbound_data[
        "goods_receipt_lines"
    ]:

        if receipts[
            receipt_line["grn_number"]
        ]["status"] in ("DRAFT", "CANCELLED"):

            continue

        asn_line = asn_lookup[
            (
                receipt_line["asn_number"],
                receipt_line["asn_line_number"],
            )
        ]

        key = (
            asn_line["po_number"],
            asn_line["po_line_number"],
        )

        totals[key] += (
            receipt_line["received_quantity"]
        )

    for line in inbound_data[
        "purchase_order_lines"
    ]:

        key = (
            line["po_number"],
            line["line_number"],
        )

        required = (
            line["ordered_quantity"]
            - line["cancelled_quantity"]
        )

        received = totals[key]

        status = line["status"]

        if status == "CANCELLED":

            assert required == 0

        elif status == "OPEN":

            assert required > 0

            assert received == 0

        elif status == "PARTIALLY_RECEIVED":

            assert 0 < received < required

        elif status == "RECEIVED":

            assert received >= required > 0

        else:

            pytest.fail(
                f"Unexpected status: {status}"
            )


# TEST 02 - Purchase order header reconciliation

def test_purchase_order_header_statuses(
    inbound_data,
):

    lines_by_order = defaultdict(list)

    for line in inbound_data[
        "purchase_order_lines"
    ]:

        lines_by_order[
            line["po_number"]
        ].append(line)

    for order in inbound_data[
        "purchase_orders"
    ]:

        statuses = {
            line["status"]
            for line in lines_by_order[
                order["po_number"]
            ]
        }

        status = order["status"]

        if status == "RECEIVED":

            assert statuses.issubset(
                {"RECEIVED", "CANCELLED"}
            )

            assert "RECEIVED" in statuses

        elif status == "OPEN":

            assert statuses.issubset(
                {"OPEN", "CANCELLED"}
            )

            assert "OPEN" in statuses

        elif status == "PARTIALLY_RECEIVED":

            assert statuses.intersection(
                {"RECEIVED", "PARTIALLY_RECEIVED"}
            )

            assert statuses.intersection(
                {"OPEN", "PARTIALLY_RECEIVED"}
            )

        elif status == "CANCELLED":

            assert statuses == {"CANCELLED"}

        else:

            pytest.fail(
                f"Unexpected status: {status}"
            )


# TEST 03 - Reconciliation idempotency

def test_reconciliation_idempotency(
    inbound_data,
):

    repeated = (
        reconcile_purchase_order_statuses(
            inbound_data
        )
    )

    assert repeated == inbound_data


# TEST 04 - Original data preservation

def test_reconciliation_does_not_mutate_input(
    inbound_data,
):

    original = deepcopy(inbound_data)

    reconcile_purchase_order_statuses(
        inbound_data
    )

    assert inbound_data == original


# TEST 05 - Historical audit timestamps

def test_reconciliation_audit_timestamps(
    inbound_data,
):

    config = get_config("full")

    for entity in (
        "purchase_orders",
        "purchase_order_lines",
    ):

        for row in inbound_data[entity]:

            assert (
                row["created_at"]
                <= row["updated_at"]
                < config.simulation_end
            )


# TEST 06 - Record counts remain unchanged

def test_inbound_record_counts(
    inbound_data,
):

    config = get_config("full")

    assert len(
        inbound_data["purchase_orders"]
    ) == config.purchase_orders

    reconciled = (
        reconcile_purchase_order_statuses(
            inbound_data
        )
    )

    assert {
        key: len(rows)
        for key, rows in reconciled.items()
    } == {
        key: len(rows)
        for key, rows in inbound_data.items()
    }