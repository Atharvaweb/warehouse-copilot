from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from dataclasses import replace

import pytest

from scripts.synthetic.ledger import (
    StockLedger,
    InventoryPositionKey,
)


EVENT_TIME = datetime(
    2026, 1, 1,
    tzinfo=timezone.utc,
)

SKU = "TEST-ITEM-001"
WORKER = "TEST-WRK-001"


@pytest.fixture
def receiving():

    return InventoryPositionKey(
        sku=SKU,
        location_code="TEST-RCV",
        batch_number="TEST-BATCH",
        lpn="TEST-HU",
        stock_status="QUALITY_HOLD",
    )


@pytest.fixture
def storage(receiving):

    return replace(
        receiving,
        location_code="TEST-GEN",
        stock_status="AVAILABLE",
    )


def receive(ledger, receiving, quantity=D("100")):

    return ledger.move(
        movement_type="RECEIPT",
        sku=SKU,
        quantity=quantity,
        performed_by_worker_code=WORKER,
        performed_at=EVENT_TIME,
        destination=receiving,
        goods_receipt_line_key=("TEST-GRN", 1),
    )


def release(ledger, receiving, storage):

    return ledger.move(
        movement_type="QUALITY_RELEASE",
        sku=SKU,
        quantity=D("100"),
        performed_by_worker_code=WORKER,
        performed_at=EVENT_TIME + timedelta(hours=1),
        source=receiving,
        destination=storage,
        reason_code="INSPECTION_PASSED",
    )


def test_receipt_increases_stock(receiving):

    ledger = StockLedger()

    receive(ledger, receiving)

    assert ledger.get_balance(receiving) == 100
    assert ledger.validate_balances()


def test_internal_movement_conserves_stock(
    receiving,
    storage,
):

    ledger = StockLedger()

    receive(ledger, receiving)

    release(ledger, receiving, storage)

    assert ledger.get_balance(receiving) == 0
    assert ledger.get_balance(storage) == 100

    assert ledger.validate_balances()


def test_dispatch_reduces_stock(
    receiving,
    storage,
):

    ledger = StockLedger()

    receive(ledger, receiving)

    release(ledger, receiving, storage)

    staging = replace(
        storage,
        location_code="TEST-STG",
    )

    ledger.move(
        movement_type="PICK",
        sku=SKU,
        quantity=D("30"),
        performed_by_worker_code=WORKER,
        performed_at=EVENT_TIME + timedelta(hours=2),
        source=storage,
        destination=staging,
    )

    ledger.move(
        movement_type="DISPATCH",
        sku=SKU,
        quantity=D("30"),
        performed_by_worker_code=WORKER,
        performed_at=EVENT_TIME + timedelta(hours=3),
        source=staging,
    )

    assert ledger.get_balance(storage) == 70
    assert ledger.get_balance(staging) == 0

    assert ledger.validate_balances()


def test_insufficient_stock_rejected(
    receiving,
    storage,
):

    ledger = StockLedger()

    receive(ledger, receiving)

    with pytest.raises(
        ValueError,
        match="Insufficient source inventory",
    ):

        ledger.move(
            movement_type="TRANSFER",
            sku=SKU,
            quantity=D("101"),
            performed_by_worker_code=WORKER,
            performed_at=EVENT_TIME,
            source=receiving,
            destination=storage,
        )

    assert ledger.get_balance(receiving) == 100

    assert len(ledger.movements) == 1

    assert ledger.validate_balances()


def test_receipt_requires_grn(receiving):

    ledger = StockLedger()

    with pytest.raises(
        ValueError,
        match="goods receipt line",
    ):

        ledger.move(
            movement_type="RECEIPT",
            sku=SKU,
            quantity=D("100"),
            performed_by_worker_code=WORKER,
            performed_at=EVENT_TIME,
            destination=receiving,
        )


@pytest.mark.parametrize(
    "quantity",
    [D("0"), D("-1")],
)
def test_nonpositive_quantity_rejected(
    receiving,
    quantity,
):

    ledger = StockLedger()

    with pytest.raises(
        ValueError,
        match="must be positive",
    ):

        receive(ledger, receiving, quantity)


def test_invalid_movement_direction(receiving):

    ledger = StockLedger()

    with pytest.raises(
        ValueError,
        match="source and destination",
    ):

        ledger.move(
            movement_type="TRANSFER",
            sku=SKU,
            quantity=D("10"),
            performed_by_worker_code=WORKER,
            performed_at=EVENT_TIME,
            destination=receiving,
        )


def test_same_position_rejected(receiving):

    ledger = StockLedger()

    receive(ledger, receiving)

    with pytest.raises(
        ValueError,
        match="must differ",
    ):

        ledger.move(
            movement_type="TRANSFER",
            sku=SKU,
            quantity=D("10"),
            performed_by_worker_code=WORKER,
            performed_at=EVENT_TIME,
            source=receiving,
            destination=receiving,
        )


def test_item_mismatch(receiving):

    ledger = StockLedger()

    wrong_item = replace(
        receiving,
        sku="OTHER-ITEM",
    )

    with pytest.raises(
        ValueError,
        match="item mismatch",
    ):

        receive(ledger, wrong_item)


def test_batch_identity_preserved(
    receiving,
    storage,
):

    ledger = StockLedger()

    receive(ledger, receiving)

    wrong_batch = replace(
        storage,
        batch_number="OTHER-BATCH",
    )

    with pytest.raises(
        ValueError,
        match="batch identity",
    ):

        ledger.move(
            movement_type="TRANSFER",
            sku=SKU,
            quantity=D("10"),
            performed_by_worker_code=WORKER,
            performed_at=EVENT_TIME,
            source=receiving,
            destination=wrong_batch,
        )


def test_reason_required(receiving, storage):

    ledger = StockLedger()

    receive(ledger, receiving)

    with pytest.raises(
        ValueError,
        match="requires reason code",
    ):

        ledger.move(
            movement_type="QUALITY_RELEASE",
            sku=SKU,
            quantity=D("100"),
            performed_by_worker_code=WORKER,
            performed_at=EVENT_TIME,
            source=receiving,
            destination=storage,
        )


def test_out_of_order_event_rejected(
    receiving,
    storage,
):

    ledger = StockLedger()

    receive(ledger, receiving)

    with pytest.raises(
        ValueError,
        match="chronological",
    ):

        ledger.move(
            movement_type="TRANSFER",
            sku=SKU,
            quantity=D("10"),
            performed_by_worker_code=WORKER,
            performed_at=EVENT_TIME - timedelta(hours=1),
            source=receiving,
            destination=storage,
        )


def test_zero_balance_positions_retained(
    receiving,
    storage,
):

    ledger = StockLedger()

    receive(ledger, receiving)

    release(ledger, receiving, storage)

    records = ledger.inventory_records()

    assert len(records) == 2

    assert any(
        row["on_hand_quantity"] == 0
        for row in records
    )


def test_independent_balance_reconstruction(
    receiving,
):

    ledger = StockLedger()

    receive(ledger, receiving)

    assert ledger.validate_balances()

    # Deliberately corrupt the inventory balance.

    ledger.positions[
        receiving
    ].on_hand_quantity += D("1")

    assert not ledger.validate_balances()


def test_quantity_precision(receiving):

    ledger = StockLedger()

    with pytest.raises(
        ValueError,
        match="supported precision",
    ):

        receive(
            ledger,
            receiving,
            D("1.0001"),
        )


def test_incomplete_document_reference(receiving):

    ledger = StockLedger()

    with pytest.raises(
        ValueError,
        match="provided together",
    ):

        ledger.move(
            movement_type="RECEIPT",
            sku=SKU,
            quantity=D("100"),
            performed_by_worker_code=WORKER,
            performed_at=EVENT_TIME,
            destination=receiving,
            goods_receipt_line_key=("TEST-GRN", 1),
            reference_type="GRN",
        )