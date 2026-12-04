from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from random import Random

import pytest

from scripts.synthetic.ledger import (
    InventoryPositionKey,
)

from scripts.synthetic.discrepancies import (
    simulate_physical_count,
)

from scripts.synthetic.discrepancy_state import (
    DiscrepancyState,
)


START = datetime(
    2026, 6, 1,
    tzinfo=timezone.utc,
)

REFERENCE = "TEST-DISC-001"


@pytest.fixture
def environment():

    state = DiscrepancyState()

    key = InventoryPositionKey(
        sku="TEST-SKU",
        location_code="TEST-LOCATION",
        batch_number="TEST-BATCH",
        lpn="TEST-HU",
        stock_status="AVAILABLE",
    )

    observation = simulate_physical_count(
        D("100"),
        Random(42),
        actual_physical_quantity=D("94"),
    )

    row = {

        "discrepancy_reference": REFERENCE,

        "cycle_count_line_key": ("TEST-CC", 1),

        "variance_quantity": D("-6"),

        "status": "OPEN",

        "detected_at": START,

        "created_at": START,

        "updated_at": START,

        "resolved_at": None,

        "resolved_by_worker_code": None,

        "root_cause_code": None,

        "resolution_notes": None,
    }

    state.register(
        key,
        row,
        observation,
    )

    return state, key, row, observation


def advance_to_approval(state):

    row = state.get_record(REFERENCE)

    row["status"] = "UNDER_INVESTIGATION"

    row["updated_at"] = (
        START + timedelta(hours=2)
    )

    state.update(row, D("100"))

    row["status"] = "AWAITING_APPROVAL"

    row["updated_at"] = (
        START + timedelta(hours=4)
    )

    state.update(row, D("100"))

    return row


def make_resolved_record(state):

    row = advance_to_approval(state)

    row.update({

        "status": "RESOLVED",

        "root_cause_code": "UNKNOWN",

        "resolved_at": (
            START + timedelta(hours=8)
        ),

        "updated_at": (
            START + timedelta(hours=8)
        ),

        "resolved_by_worker_code": (
            "TEST-MANAGER"
        ),

        "resolution_notes": (
            "Confirmed variance adjusted."
        ),
    })

    return row


# TEST 01

def test_registration(environment):

    state, key, _, _ = environment

    assert state.has_active_discrepancy(key)

    assert len(state.records) == 1

    assert state.validate_state()


# TEST 02

def test_physical_quantity_retained(environment):

    state, key, _, _ = environment

    advance_to_approval(state)

    assert state.physical_quantities[key] == 94


# TEST 03

def test_duplicate_reference(environment):

    state, key, row, observation = environment

    with pytest.raises(
        ValueError,
        match="Duplicate discrepancy reference",
    ):

        state.register(
            key,
            row,
            observation,
        )


# TEST 04

def test_duplicate_active_position(environment):

    state, key, row, observation = environment

    row = row.copy()

    row["discrepancy_reference"] = (
        "TEST-DISC-002"
    )

    with pytest.raises(
        ValueError,
        match="active discrepancy",
    ):

        state.register(
            key,
            row,
            observation,
        )


# TEST 05

def test_valid_transitions(environment):

    state, _, _, _ = environment

    advance_to_approval(state)

    assert state.get_record(
        REFERENCE
    )["status"] == "AWAITING_APPROVAL"

    assert state.validate_state()


# TEST 06

def test_invalid_transition(environment):

    state, _, _, _ = environment

    row = state.get_record(REFERENCE)

    row["status"] = "AWAITING_APPROVAL"

    with pytest.raises(
        ValueError,
        match="Invalid discrepancy status",
    ):

        state.update(row, D("100"))


# TEST 07

def test_reconciled_resolution(environment):

    state, key, _, _ = environment

    row = make_resolved_record(state)

    state.update(row, D("94"))

    assert not state.has_active_discrepancy(key)

    assert key not in state.physical_quantities

    assert state.get_record(
        REFERENCE
    )["status"] == "RESOLVED"

    assert state.validate_state()


# TEST 08

def test_unreconciled_resolution_rejected(environment):

    state, key, _, _ = environment

    row = make_resolved_record(state)

    with pytest.raises(
        ValueError,
        match="physical and system stock differ",
    ):

        state.update(row, D("100"))

    assert state.has_active_discrepancy(key)

    assert state.validate_state()


# TEST 09

def test_incomplete_resolution_audit(environment):

    state, _, _, _ = environment

    row = make_resolved_record(state)

    row["resolved_by_worker_code"] = None

    with pytest.raises(
        ValueError,
        match="audit is incomplete",
    ):

        state.update(row, D("94"))


# TEST 10

def test_duplicate_resolution(environment):

    state, _, _, _ = environment

    row = make_resolved_record(state)

    state.update(row, D("94"))

    with pytest.raises(
        ValueError,
        match="Closed discrepancy",
    ):

        state.update(row, D("94"))


# TEST 11

def test_historical_observation_preserved(environment):

    state, _, _, observation = environment

    row = make_resolved_record(state)

    state.update(row, D("94"))

    assert state.observations[
        REFERENCE
    ] == observation


# TEST 12

def test_record_copy_isolation(environment):

    state, _, _, _ = environment

    row = state.get_record(REFERENCE)

    row["status"] = "RESOLVED"

    assert state.get_record(
        REFERENCE
    )["status"] == "OPEN"


# TEST 13

def test_out_of_order_update(environment):

    state, _, _, _ = environment

    row = state.get_record(REFERENCE)

    row["updated_at"] = (
        START - timedelta(hours=1)
    )

    with pytest.raises(
        ValueError,
        match="out of order",
    ):

        state.update(row, D("100"))


# TEST 14

def test_original_variance_preserved(environment):

    state, _, _, _ = environment

    row = state.get_record(REFERENCE)

    row["variance_quantity"] = D("-10")

    with pytest.raises(
        ValueError,
        match="identity changed",
    ):

        state.update(row, D("100"))


# TEST 15

def test_deferred_adjustment_retains_physical_state(
    environment,
):

    state, key, _, _ = environment

    row = advance_to_approval(state)

    row["updated_at"] += timedelta(hours=4)

    state.update(row, D("100"))

    assert state.has_active_discrepancy(key)

    assert state.physical_quantities[key] == 94

    assert state.validate_state()


# TEST 16

def test_active_record_reporting(environment):

    state, _, _, _ = environment

    assert len(state.active_records()) == 1

    row = make_resolved_record(state)

    state.update(row, D("94"))

    assert state.active_records() == []

    assert len(state.records) == 1