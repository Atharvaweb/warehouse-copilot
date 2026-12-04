import json

from decimal import Decimal

import pytest

from pydantic import ValidationError

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from backend.app.db.readonly import readonly_connection

from backend.app.tools.inventory import inventory_lookup

from backend.app.tools.movements import stock_movement_analysis

from backend.app.tools.discrepancies import discrepancy_investigation

from backend.app.tools.orders import order_status_investigation

from backend.app.schemas.dashboard import DashboardInput

from backend.app.services.dashboard import get_operational_dashboard


# --------------------------------------------------
# Read-only database protection
# --------------------------------------------------

class TestReadOnlyDatabase:

    def test_database_connection(self):

        with readonly_connection() as conn:

            result = conn.execute(
                text("SELECT current_database()")
            ).scalar_one()

        assert result == "warehouse_copilot"

    def test_readonly_enforced(self):

        with readonly_connection() as conn:

            result = conn.execute(
                text("SHOW transaction_read_only")
            ).scalar_one()

        assert result == "on"

    def test_write_rejected(self):

        with pytest.raises(DBAPIError) as error:

            with readonly_connection() as conn:

                conn.execute(text("""
                    UPDATE inventory
                    SET on_hand_quantity = on_hand_quantity
                    WHERE 1 = 0
                """))

        assert error.value.orig.sqlstate == "25006"

    def test_connection_recovery(self):

        with readonly_connection() as conn:

            assert conn.execute(
                text("SELECT 1")
            ).scalar_one() == 1

    @pytest.mark.parametrize(
        "timeout",
        [0, -1, 10001, True, 1.5],
    )
    def test_invalid_timeout(self, timeout):

        with pytest.raises(ValueError):

            with readonly_connection(timeout):
                pass


# --------------------------------------------------
# Inventory lookup
# --------------------------------------------------

class TestInventoryLookup:

    def test_exact_sku(self):

        result = inventory_lookup(
            sku="SYN-CT-00176",
            warehouse="Bridgwater",
        )

        assert result["status"] == "success"

        assert len(result["summary"]) == 1

        row = result["summary"][0]

        assert Decimal(
            row["on_hand_quantity"]
        ) == Decimal("243")

        assert Decimal(
            row["available_to_pick_quantity"]
        ) == Decimal("158")

        assert Decimal(
            row["restricted_quantity"]
        ) == Decimal("85")

    def test_nonexistent_sku(self):

        result = inventory_lookup(
            sku="INVALID-SKU-999"
        )

        assert result["status"] == "no_results"

        assert result["positions"] == []

    def test_empty_filters_rejected(self):

        with pytest.raises(ValidationError):

            inventory_lookup()

    def test_invalid_limit(self):

        with pytest.raises(ValidationError):

            inventory_lookup(
                search="cable",
                limit=500,
            )

    def test_pagination(self):

        first = inventory_lookup(
            search="cable tray",
            warehouse="Bridgwater",
            limit=3,
        )

        second = inventory_lookup(
            search="cable tray",
            warehouse="Bridgwater",
            limit=3,
            offset=3,
        )

        first_ids = {
            row["inventory_id"]
            for row in first["positions"]
        }

        second_ids = {
            row["inventory_id"]
            for row in second["positions"]
        }

        assert len(first_ids) == 3

        assert len(second_ids) == 3

        assert first_ids.isdisjoint(second_ids)

        assert (
            first["pagination"]["total_positions"]
            == second["pagination"]["total_positions"]
        )

    def test_stock_quantity_constraints(self):

        result = inventory_lookup(
            search="cable tray",
            warehouse="Bridgwater",
            limit=100,
        )

        for row in result["positions"]:

            physical = Decimal(
                row["on_hand_quantity"]
            )

            available = Decimal(
                row["available_to_pick_quantity"]
            )

            reserved = Decimal(
                row["reserved_quantity"]
            )

            assert physical >= 0

            assert reserved >= 0

            assert 0 <= available <= physical

            if not row["is_eligible_for_picking"]:

                assert available == 0

    def test_sql_injection_input(self):

        result = inventory_lookup(
            sku="' OR 1=1 --"
        )

        assert result["status"] == "no_results"

    def test_json_serialisation(self):

        result = inventory_lookup(
            sku="SYN-CT-00176",
            limit=2,
        )

        json.dumps(result)


# --------------------------------------------------
# Stock movement analysis
# --------------------------------------------------

class TestMovementAnalysis:

    def test_known_material_history(self):

        result = stock_movement_analysis(
            sku="SYN-CT-00176",
            warehouse="Bridgwater",
        )

        assert result["status"] == "success"

        assert (
            result["statistics"]["total_movements"]
            == 35
        )

    def test_inventory_reconciliation(self):

        movements = stock_movement_analysis(
            sku="SYN-CT-00176",
            warehouse="Bridgwater",
        )

        inventory = inventory_lookup(
            sku="SYN-CT-00176",
            warehouse="Bridgwater",
        )

        assert not movements["summary_truncated"]

        net = sum(
            Decimal(row["net_stock_change"])
            for row in movements["summary"]
        )

        physical = Decimal(
            inventory["summary"][0]["on_hand_quantity"]
        )

        assert net == physical

        assert net == Decimal("243")

    def test_adjustment_direction(self):

        result = stock_movement_analysis(
            movement_type="ADJUSTMENT_OUT",
            limit=10,
        )

        assert (
            result["statistics"]["total_movements"]
            == 445
        )

        for row in result["movements"]:

            assert Decimal(
                row["net_warehouse_stock_change"]
            ) < 0

    def test_invalid_movement_type(self):

        with pytest.raises(ValidationError):

            stock_movement_analysis(
                movement_type="INVALID"
            )

    def test_invalid_date_range(self):

        with pytest.raises(ValidationError):

            stock_movement_analysis(
                start_at="2026-11-01T00:00:00Z",
                end_at="2026-10-01T00:00:00Z",
            )

    def test_timezone_required(self):

        with pytest.raises(ValidationError):

            stock_movement_analysis(
                start_at="2026-11-01T00:00:00"
            )

    def test_nonexistent_movement(self):

        result = stock_movement_analysis(
            movement_reference="INVALID-MOVEMENT"
        )

        assert result["status"] == "no_results"

    def test_json_serialisation(self):

        json.dumps(
            stock_movement_analysis(
                sku="SYN-CT-00176",
                limit=2,
            )
        )


# --------------------------------------------------
# Discrepancy investigations
# --------------------------------------------------

class TestDiscrepancyInvestigation:

    def test_known_discrepancy(self):

        result = discrepancy_investigation(
            discrepancy_reference=(
                "SYN-DISC-SYN-CC-00001574-003"
            ),
        )

        assert result["status"] == "success"

        row = result["discrepancies"][0]

        assert row["status"] == "RESOLVED"

        assert row["root_cause_code"] == "UNKNOWN"

        assert Decimal(
            row["variance_quantity"]
        ) == Decimal("-1")

        assert Decimal(
            row["resolution_hours"]
        ) == Decimal("8")

    def test_adjustment_traceability(self):

        result = discrepancy_investigation(
            discrepancy_reference=(
                "SYN-DISC-SYN-CC-00001574-003"
            ),
        )

        row = result["discrepancies"][0]

        movement = stock_movement_analysis(
            movement_reference=row[
                "adjustment_reference"
            ]
        )

        assert movement["status"] == "success"

        assert (
            movement["movements"][0]["movement_id"]
            == row["adjustment_movement_id"]
        )

    def test_unresolved_warehouse_cases(self):

        result = discrepancy_investigation(
            warehouse="Bridgwater",
            unresolved_only=True,
        )

        assert (
            result["statistics"]["total_discrepancies"]
            == 66
        )

        assert (
            result["statistics"]["critical_discrepancies"]
            == 7
        )

        for row in result["discrepancies"]:

            assert row["resolved_at"] is None

    def test_critical_statistics(self):

        result = discrepancy_investigation(
            severity="CRITICAL"
        )

        stats = result["statistics"]

        assert stats["total_discrepancies"] == 91

        assert stats["resolved_discrepancies"] == 77

        assert stats["unresolved_discrepancies"] == 14

    def test_invalid_severity(self):

        with pytest.raises(ValidationError):

            discrepancy_investigation(
                severity="INVALID"
            )

    def test_nonexistent_reference(self):

        result = discrepancy_investigation(
            discrepancy_reference="INVALID-DISC"
        )

        assert result["status"] == "no_results"

    def test_json_serialisation(self):

        json.dumps(
            discrepancy_investigation(
                severity="CRITICAL",
                limit=2,
            )
        )


# --------------------------------------------------
# Order status investigations
# --------------------------------------------------

class TestOrderInvestigation:

    @pytest.mark.parametrize(
        "reference,expected_status",
        [
            ("SYN-CO-00000214", "DELIVERED"),
            ("SYN-CO-00000652", "DISPATCHED"),
            ("SYN-CO-00000001", "OPEN"),
            (
                "SYN-CO-00000076",
                "PARTIALLY_DISPATCHED",
            ),
        ],
    )
    def test_order_status(
        self,
        reference,
        expected_status,
    ):

        result = order_status_investigation(
            reference
        )

        assert result["status"] == "success"

        assert (
            result["order"]["status"]
            == expected_status
        )

    def test_delivered_order(self):

        result = order_status_investigation(
            "SYN-CO-00000214"
        )

        assert result["statistics"]["fully_delivered"]

        assert Decimal(
            result["progress"]["acceptance_ratio"]
        ) == Decimal("1")

    def test_open_order_bottlenecks(self):

        result = order_status_investigation(
            "SYN-CO-00000001"
        )

        assert (
            result["statistics"]["deadline_outcome"]
            == "LATE_OR_INCOMPLETE"
        )

        assert len(result["findings"]) == 5

        for finding in result["findings"]:

            assert (
                "INCOMPLETE_ALLOCATION"
                in finding["observed_bottlenecks"]
            )

    def test_fulfilment_progress_constraints(self):

        result = order_status_investigation(
            "SYN-CO-00000076"
        )

        progress = result["progress"]

        assert (
            Decimal("0")
            <= Decimal(progress["acceptance_ratio"])
            <= Decimal(progress["dispatch_ratio"])
            <= Decimal(progress["picking_ratio"])
            <= Decimal(progress["allocation_ratio"])
            <= Decimal("1")
        )

    def test_nonexistent_order(self):

        result = order_status_investigation(
            "INVALID-ORDER"
        )

        assert result["status"] == "no_results"

    def test_blank_reference(self):

        with pytest.raises(ValidationError):

            order_status_investigation("   ")

    def test_json_serialisation(self):

        json.dumps(
            order_status_investigation(
                "SYN-CO-00000214"
            )
        )


# --------------------------------------------------
# Dashboard services
# --------------------------------------------------

class TestDashboard:

    @pytest.fixture(scope="class")
    @classmethod
    def network(cls):

        return get_operational_dashboard(
            DashboardInput()
        )

    @pytest.fixture(scope="class")
    @classmethod
    def bridgwater(cls):

        return get_operational_dashboard(
            DashboardInput(
                warehouse="Bridgwater"
            )
        )

    def test_network_overview(self, network):

        overview = network["overview"]

        assert overview["warehouses"] == 3

        assert overview["customer_orders"] == 6000

        assert overview["inventory_positions"] == 57180

        assert overview["stock_movements"] == 69238

        assert overview["stock_discrepancies"] == 916

    def test_warehouse_filter(self, bridgwater):

        overview = bridgwater["overview"]

        assert overview["warehouses"] == 1

        assert overview["customer_orders"] == 2077

        assert overview["inventory_positions"] == 17799

        assert overview["stock_discrepancies"] == 301

    def test_order_status_reconciliation(self, network):

        total = sum(
            row["order_count"]
            for row in network["order_statuses"]
        )

        assert total == 6000

    def test_delivery_outcomes(self, network):

        delivery = network["delivery_performance"]

        assert delivery["matured_orders"] == 5951

        assert delivery["on_time_orders"] == 451

        assert (
            delivery["late_or_incomplete_orders"]
            == 5500
        )

        assert delivery["censored_orders"] == 49

    def test_discrepancy_reconciliation(self, network):

        total = sum(
            row["unresolved"]
            for row in network["discrepancies"]
        )

        assert total == 191

        assert (
            total
            == network["overview"]["unresolved_discrepancies"]
        )

    def test_inventory_status_reconciliation(self, network):

        total = sum(
            row["inventory_positions"]
            for row in network["inventory_statuses"]
        )

        assert (
            total
            == network["overview"]["positive_stock_positions"]
        )

    def test_invalid_warehouse(self):

        result = get_operational_dashboard(
            DashboardInput(
                warehouse="INVALID-WAREHOUSE"
            )
        )

        assert result["status"] == "no_results"

    def test_json_serialisation(self, network):

        json.dumps(network)