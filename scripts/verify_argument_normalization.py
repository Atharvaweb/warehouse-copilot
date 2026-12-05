from pydantic import ValidationError

from backend.app.agents.arguments import (
    normalize_tool_arguments,
)

from backend.app.agents.tool_registry import (
    get_tool_registry,
)


SCENARIOS = [

    (
        "Inventory empty optional warehouse",
        "inventory_lookup",
        {
            "sku": "SYN-CT-00176",
            "warehouse": {},
        },
        True,
        1,
    ),

    (
        "Movement empty optional warehouse",
        "stock_movement_analysis",
        {
            "sku": "SYN-CT-00176",
            "warehouse": {},
        },
        True,
        1,
    ),

    (
        "Valid warehouse preserved",
        "inventory_lookup",
        {
            "sku": "SYN-CT-00176",
            "warehouse": "Bridgwater",
        },
        True,
        0,
    ),

    (
        "Null warehouse preserved",
        "inventory_lookup",
        {
            "sku": "SYN-CT-00176",
            "warehouse": None,
        },
        True,
        0,
    ),

    (
        "Invalid SKU remains invalid",
        "inventory_lookup",
        {
            "sku": {},
        },
        False,
        0,
    ),

    (
        "Non-empty warehouse object rejected",
        "inventory_lookup",
        {
            "sku": "SYN-CT-00176",
            "warehouse": {
                "name": "Bridgwater",
            },
        },
        False,
        0,
    ),

    (
        "Missing order reference rejected",
        "order_status_investigation",
        {},
        False,
        0,
    ),

    (
        "Invalid order reference rejected",
        "order_delay_risk_prediction",
        {
            "call_off_number": {},
        },
        False,
        0,
    ),

    (
        "Unknown argument rejected",
        "inventory_lookup",
        {
            "sku": "SYN-CT-00176",
            "unexpected": {},
        },
        False,
        0,
    ),

    (
        "SOP query preserved",
        "warehouse_sop_retrieval",
        {
            "query": "Explain cycle counting",
        },
        True,
        0,
    ),
]


def main():

    registry = get_tool_registry()

    passed = 0

    print(
        "\n========== ARGUMENT NORMALIZATION =========="
    )

    for (
        name,
        tool_name,
        raw_arguments,
        expected_valid,
        expected_corrections,
    ) in SCENARIOS:

        original = dict(raw_arguments)

        normalized, corrections = (
            normalize_tool_arguments(
                tool_name,
                raw_arguments,
            )
        )

        schema = registry[tool_name].args_schema

        try:

            unknown = (
                set(normalized)
                - set(schema.model_fields)
            )

            if unknown:

                raise ValueError(
                    "Unknown argument"
                )

            schema.model_validate(normalized)

            valid = True

        except (ValidationError, ValueError):

            valid = False

        outcome = all([

            valid == expected_valid,

            len(corrections)
            == expected_corrections,

            raw_arguments == original,

        ])

        passed += int(outcome)

        print("\nScenario:", name)

        print("Original:", raw_arguments)

        print("Normalized:", normalized)

        print("Corrections:", corrections)

        print("Schema valid:", valid)

        print(
            "Outcome:",
            "PASS" if outcome else "FAIL",
        )

    print(
        "\nChecks passed:",
        passed,
        "/",
        len(SCENARIOS),
    )

    assert passed == len(SCENARIOS)

    print(
        "\nARGUMENT NORMALIZATION VERIFIED"
    )


if __name__ == "__main__":

    main()