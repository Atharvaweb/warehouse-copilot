from collections import Counter
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from backend.app.db.session import engine
from backend.app.models.item import Item

from scripts.synthetic.config import get_config
from scripts.synthetic.randomness import RandomContext
from scripts.synthetic.catalogue import generate_catalogue


@pytest.fixture(scope="module")
def full_catalogue():
    """Generate the full engineering material catalogue."""

    config = get_config("full")

    return generate_catalogue(
        config,
        RandomContext(config.seed),
    )


# TESTS 01-03 - Dataset profile sizes

@pytest.mark.parametrize(
    "profile, expected_count",
    [
        ("small", 80),
        ("medium", 300),
        ("full", 800),
    ],
)
def test_catalogue_profile_size(profile, expected_count):

    config = get_config(profile)

    rows = generate_catalogue(
        config,
        RandomContext(config.seed),
    )

    assert len(rows) == expected_count


# TEST 04 - Unique material identifiers

def test_unique_material_identifiers(full_catalogue):

    for field in (
        "sku",
        "item_name",
        "barcode",
        "manufacturer_part_number",
        "drawing_reference",
    ):

        values = {
            row[field]
            for row in full_catalogue
        }

        assert len(values) == len(full_catalogue)


# TEST 05 - Exact category distribution

def test_category_distribution(full_catalogue):

    counts = Counter(
        row["category"]
        for row in full_catalogue
    )

    assert counts == {
        "CABLE_MANAGEMENT": 200,
        "STEEL_SUPPORTS": 160,
        "STRUCTURAL_STEEL": 120,
        "ELECTRICAL": 120,
        "FASTENERS": 120,
        "MECHANICAL": 80,
    }


# TEST 06 - Positive engineering dimensions

def test_positive_engineering_dimensions(full_catalogue):

    fields = (
        "length_mm",
        "width_mm",
        "height_mm",
        "thickness_mm",
        "unit_weight_kg",
        "unit_volume_m3",
    )

    for row in full_catalogue:

        for field in fields:

            value = row[field]

            if value is not None:

                assert isinstance(value, Decimal)
                assert value > 0


# TEST 07 - Consistent units of measurement

def test_material_units(full_catalogue):

    for row in full_catalogue:

        if row["category"] in (
            "ELECTRICAL",
            "MECHANICAL",
        ):

            assert row["unit_of_measure"] == "M"
            assert row["length_mm"] == Decimal("1000")

        else:

            assert row["unit_of_measure"] == "EA"


# TEST 08 - Engineering traceability

def test_material_traceability(full_catalogue):

    for row in full_catalogue:

        assert row["tracking_type"] == "BATCH"
        assert row["requires_certificate"] is True
        assert row["requires_inspection"] is True
        assert row["drawing_reference"]
        assert row["drawing_revision"]
        assert row["technical_specification"]
        assert row["handling_instructions"]


# TEST 09 - Catalogue reproducibility

def test_same_seed_reproducibility(full_catalogue):

    repeated = generate_catalogue(
        get_config("full"),
        RandomContext(42),
    )

    assert full_catalogue == repeated


# TEST 10 - Random seed variability

def test_different_seed_changes_catalogue(full_catalogue):

    alternative = generate_catalogue(
        get_config("full", seed=99),
        RandomContext(99),
    )

    original_names = {
        row["item_name"]
        for row in full_catalogue
    }

    alternative_names = {
        row["item_name"]
        for row in alternative
    }

    assert original_names != alternative_names


# TEST 11 - Correct steel plate weight

def test_structural_steel_weight(full_catalogue):

    plates = [
        row
        for row in full_catalogue
        if row["category"] == "STRUCTURAL_STEEL"
    ]

    assert len(plates) == 120

    for row in plates:

        volume = (
            row["length_mm"]
            * row["width_mm"]
            * row["thickness_mm"]
            / Decimal("1000000000")
        )

        expected_weight = (
            volume * Decimal("7850")
        )

        actual_weight = row["unit_weight_kg"]

        assert abs(
            actual_weight - expected_weight
        ) <= Decimal("0.001")


# TEST 12 - PostgreSQL insertion and rollback

def test_full_catalogue_database_insertion(full_catalogue):

    table = Item.__table__

    with engine.connect() as conn:

        transaction = conn.begin()

        try:

            database_name = conn.exec_driver_sql(
                "SELECT current_database()"
            ).scalar_one()

            assert database_name == "warehouse_copilot_test"

            before = conn.execute(
                select(func.count()).select_from(table)
            ).scalar_one()

            assert before == 0, (
                "Catalogue integration testing requires "
                "an empty items table."
            )

            conn.execute(
                table.insert(),
                full_catalogue,
            )

            inserted = conn.execute(
                select(func.count()).select_from(table)
            ).scalar_one()

            assert inserted == 800

            unique_skus = conn.execute(
                select(
                    func.count(
                        func.distinct(table.c.sku)
                    )
                )
            ).scalar_one()

            assert unique_skus == 800

            category_counts = dict(
                conn.execute(
                    select(
                        table.c.category,
                        func.count(),
                    ).group_by(table.c.category)
                ).all()
            )

            assert category_counts == {
                "CABLE_MANAGEMENT": 200,
                "STEEL_SUPPORTS": 160,
                "STRUCTURAL_STEEL": 120,
                "ELECTRICAL": 120,
                "FASTENERS": 120,
                "MECHANICAL": 80,
            }

        finally:

            transaction.rollback()

    with engine.connect() as conn:

        remaining = conn.execute(
            select(func.count()).select_from(table)
        ).scalar_one()

        assert remaining == before