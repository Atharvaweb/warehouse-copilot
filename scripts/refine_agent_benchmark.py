import copy
import hashlib
import json

from collections import Counter
from pathlib import Path

from evaluation.agent.schemas import (
    EvaluationDataset,
)

from scripts.generate_agent_benchmark import (
    fact,
    answer,
    tool,
    movement_facts,
    order_facts,
    risk_facts,
)


ROOT = Path(__file__).resolve().parents[1]

DATA = ROOT / "data" / "evaluation"

ARCHIVE = (
    DATA
    / "archive"
    / "agent_benchmark_candidate_v1.json"
)

OUTPUT = DATA / "agent_benchmark_candidate_v2.json"


def load(name):

    return json.loads(
        (DATA / name).read_text(
            encoding="utf-8"
        )
    )


def sha(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def indexed(rows, field):

    return {
        row[field]: row
        for row in rows
    }


def add_fact(scenario, new_fact):

    existing = {

        (
            item["tool_name"],
            item["path"],
        )

        for item in scenario["expected_facts"]
    }

    key = (

        new_fact["tool_name"],

        new_fact["path"],
    )

    if key not in existing:

        scenario["expected_facts"].append(
            new_fact
        )


def add_inventory_quantities(
    scenario,
    reference,
    scoped=False,
):

    mapping = {

        "physical_stock":
            "on_hand_quantity",

        "reserved_stock":
            "reserved_quantity",

        "restricted_stock":
            "restricted_quantity",

        "available_to_pick":
            "available_to_pick_quantity",
    }

    for reference_field, result_field in mapping.items():

        add_fact(

            scenario,

            fact(

                f"Independent {reference_field}",

                "database",

                "inventory_lookup",

                f"sum:summary.*.{result_field}",

                reference[reference_field],

                "approximately",

                0.001,
            ),
        )

    if scoped:

        add_fact(

            scenario,

            fact(

                "Correct warehouse",

                "database",

                "inventory_lookup",

                "summary.0.warehouse_code",

                reference["warehouse_code"],
            ),
        )

        add_fact(

            scenario,

            fact(

                "Scoped physical inventory positions",

                "database",

                "inventory_lookup",

                "sum:summary.*.inventory_positions",

                reference["inventory_positions"],
            ),
        )


def add_ml_prediction_facts(
    scenario,
    reference,
):

    numeric = [

        "delay_probability",

        "decision_threshold",
    ]

    exact = [

        "predicted_class",

        "prediction",

        "risk_level",

        "model_artifact_sha256",

        "model_version",

        "feature_version",

        "calibration_method",
    ]

    for field in numeric:

        add_fact(

            scenario,

            fact(

                f"Independent model {field}",

                "machine_learning",

                "order_delay_risk_prediction",

                f"prediction.{field}",

                reference[field],

                "approximately",

                0.000001,
            ),
        )

    for field in exact:

        add_fact(

            scenario,

            fact(

                f"Independent model {field}",

                "machine_learning",

                "order_delay_risk_prediction",

                f"prediction.{field}",

                reference[field],
            ),
        )


def main():

    reference = load(
        "agent_reference_data.json"
    )

    supplement = load(
        "agent_reference_supplement.json"
    )

    availability = load(
        "agent_inventory_availability_references.json"
    )

    ml = load(
        "agent_ml_score_references.json"
    )

    reference_hash = sha(
        DATA / "agent_reference_data.json"
    )

    assert (
        supplement["original_reference_sha256"]
        == reference_hash
    )

    assert (
        availability["source_reference_sha256"]
        == reference_hash
    )

    assert (
        ml["source_reference_sha256"]
        == reference_hash
    )

    original = json.loads(
        ARCHIVE.read_text(encoding="utf-8")
    )

    dataset = copy.deepcopy(original)

    dataset["dataset_version"] = "2.0.0"

    dataset["description"] = (
        "Refined synthetic warehouse agent benchmark "
        "with independent cross-domain facts, inventory "
        "availability, model score references and "
        "diverse operational requests."
    )

    inventory = indexed(
        reference["inventory"],
        "sku",
    )

    availability_by_sku = indexed(
        availability["materials"],
        "sku",
    )

    movements = indexed(

        reference["stock_movements"]

        + supplement["inventory_movement_references"],

        "sku",
    )

    orders = indexed(

        reference["orders"]

        + supplement["snapshot_order_references"],

        "call_off_number",
    )

    snapshots = indexed(

        reference["prediction_snapshots"],

        "call_off_number",
    )

    predictions = indexed(

        ml["predictions"],

        "call_off_number",
    )

    discrepancies = indexed(

        reference["discrepancies"],

        "discrepancy_reference",
    )

    category_index = Counter()

    changed_queries = 0

    added_facts = 0

    context_changes = 0

    warehouse_cases = 0

    receipt_cases = 0

    low_risk_cases = 0

    for scenario in dataset["scenarios"]:

        category = scenario["category"]

        index = category_index[category]

        category_index[category] += 1

        old_query = scenario["query"]

        original_fact_count = len(
            scenario["expected_facts"]
        )

        # ==========================================
        # INVENTORY: warehouse scope and paraphrases
        # ==========================================

        if category == "inventory":

            arguments = scenario[
                "expected_tools"
            ][0]["required_arguments"]

            sku = arguments["sku"]

            material = inventory[sku]

            if index in {3, 8, 13}:

                warehouses = (
                    availability_by_sku[sku]["warehouses"]
                )

                assert warehouses, (
                    f"No positive inventory for {sku}"
                )

                scoped = warehouses[
                    index % len(warehouses)
                ]

                warehouse = scoped["warehouse_code"]

                scenario["query"] = (

                    f"For {sku}, establish how much "
                    f"stock is physically present and "
                    f"how much can actually be picked "
                    f"at warehouse {warehouse} only."
                )

                arguments["warehouse"] = warehouse

                scenario["expected_facts"] = [

                    item

                    for item in scenario["expected_facts"]

                    if item["path"] != (
                        "sum:summary.*.on_hand_quantity"
                    )
                ]

                add_inventory_quantities(
                    scenario,
                    scoped,
                    scoped=True,
                )

                warehouse_cases += 1

            elif index in {1, 4, 6, 9, 11, 14}:

                queries = [

                    f"Establish the usable stock "
                    f"balance for material {sku}, "
                    f"including physical and "
                    f"available-to-pick quantities.",

                    f"The warehouse team needs an "
                    f"inventory availability assessment "
                    f"for {sku} across the network.",

                    f"For material {sku}, distinguish "
                    f"the recorded physical quantity "
                    f"from stock that is available "
                    f"for picking.",
                ]

                scenario["query"] = queries[
                    index % len(queries)
                ]

        # ==========================================
        # MOVEMENTS: filtered receipt investigations
        # ==========================================

        elif category == "stock_movements":

            arguments = scenario[
                "expected_tools"
            ][0]["required_arguments"]

            sku = arguments["sku"]

            row = movements[sku]

            if (

                index in {2, 6, 9}

                and row["receipt_count"] > 0
            ):

                scenario["query"] = (

                    f"Investigate the receipt "
                    f"transactions recorded for {sku}. "
                    f"Exclude other movement types "
                    f"and report the transaction count."
                )

                arguments["movement_type"] = "RECEIPT"

                scenario["expected_facts"] = [

                    fact(

                        "Receipt transaction count",

                        "database",

                        "stock_movement_analysis",

                        "statistics.total_movements",

                        row["receipt_count"],

                        "approximately",

                        0,
                    )
                ]

                count = int(row["receipt_count"])

                scenario["expected_answer_checks"] = [

                    answer(

                        "Receipt movement count",

                        f"Total movements: {count}",

                        f"Total movements: {count:,}",
                    ),

                    answer(
                        "Material reference",
                        sku,
                    ),
                ]

                receipt_cases += 1

            elif index in {1, 4, 7}:

                scenario["query"] = (

                    f"Review the recorded transaction "
                    f"history for {sku} and establish "
                    f"the number of stock movements."
                )

        # ==========================================
        # DISCREPANCIES
        # ==========================================

        elif category == "discrepancies":

            arguments = scenario[
                "expected_tools"
            ][0]["required_arguments"]

            number = arguments[
                "discrepancy_reference"
            ]

            row = discrepancies[number]

            if index % 2 == 1:

                scenario["query"] = (

                    f"Retrieve the investigation "
                    f"findings for discrepancy {number}. "
                    f"I need the recorded stock variance "
                    f"and whether it has been resolved."
                )

            add_fact(

                scenario,

                fact(

                    "Recorded discrepancy severity",

                    "database",

                    "discrepancy_investigation",

                    "discrepancies.0.severity",

                    row["severity"],
                ),
            )

        # ==========================================
        # ORDER STATUS
        # ==========================================

        elif category == "order_status":

            number = scenario[
                "expected_tools"
            ][0]["required_arguments"][
                "call_off_number"
            ]

            if index % 2 == 1:

                scenario["query"] = (

                    f"Establish where customer "
                    f"call-off {number} stands in "
                    f"the fulfilment process, using "
                    f"its recorded order status "
                    f"and priority."
                )

        # ==========================================
        # HISTORICAL ML RISK
        # ==========================================

        elif category == "delay_risk":

            number = scenario[
                "expected_tools"
            ][0]["required_arguments"][
                "call_off_number"
            ]

            if index % 2 == 1:

                scenario["query"] = (

                    f"Using the historical model "
                    f"assessment for {number}, "
                    f"establish its predicted delay "
                    f"risk and the relevant "
                    f"operational indicators."
                )

        # ==========================================
        # MULTI-TOOL INVESTIGATIONS
        # ==========================================

        elif category == "multi_tool":

            calls = {

                item["tool_name"]:
                    item["required_arguments"]

                for item in scenario["expected_tools"]
            }

            if "inventory_lookup" in calls:

                sku = calls[
                    "inventory_lookup"
                ]["sku"]

                for item in movement_facts(
                    movements[sku]
                ):

                    add_fact(scenario, item)

                if index in {2, 4, 8}:

                    scenario["query"] = (

                        f"Prepare a material investigation "
                        f"for {sku}: establish the current "
                        f"inventory availability and "
                        f"retrieve its historical stock "
                        f"movement records."
                    )

            else:

                number = calls[
                    "order_status_investigation"
                ]["call_off_number"]

                for item in order_facts(
                    orders[number]
                ):

                    add_fact(scenario, item)

                if index in {1, 5, 9}:

                    scenario["query"] = (

                        f"For customer order {number}, "
                        f"establish both its recorded "
                        f"fulfilment position and "
                        f"the historical model-estimated "
                        f"risk of delivery delay."
                    )

            scenario["reference_basis"] += (

                "; supplemented with independent "
                "cross-domain SQL references"
            )

        # ==========================================
        # CROSS-TOOL CONVERSATION CONTEXT
        # ==========================================

        elif category == "conversation_context":

            arguments = scenario[
                "expected_tools"
            ][0]["required_arguments"]

            if index in {2, 6}:

                sku = arguments["sku"]

                scenario["query"] = (
                    "Show its movement history."
                )

                scenario["expected_resolved_query"] = (

                    f"Show historical stock "
                    f"movements for SKU {sku}."
                )

                scenario["expected_tools"] = [

                    tool(
                        "stock_movement_analysis",
                        sku=sku,
                    ),
                ]

                scenario["expected_facts"] = (
                    movement_facts(movements[sku])
                )

                scenario["expected_answer_checks"] = [

                    answer(
                        "Material identifier",
                        sku,
                    ),
                ]

                scenario["description"] = (

                    "Cross-tool conversation: "
                    "inventory to movements"
                )

                scenario["reference_basis"] = (

                    "Independent movement statistics "
                    "and conversation setup"
                )

                context_changes += 1

            elif index in {3, 7}:

                risk_numbers = list(predictions)

                number = risk_numbers[
                    14 if index == 3 else 15
                ]

                scenario["setup_queries"] = [

                    f"Track order {number}."
                ]

                scenario["query"] = (
                    "What is its delay risk?"
                )

                scenario["expected_resolved_query"] = (

                    f"Predict delay risk "
                    f"for order {number}."
                )

                scenario["expected_tools"] = [

                    tool(

                        "order_delay_risk_prediction",

                        call_off_number=number,
                    )
                ]

                scenario["expected_facts"] = (
                    risk_facts(snapshots[number])
                )

                scenario["expected_answer_checks"] = [

                    answer(
                        "Order identifier",
                        number,
                    ),

                    answer(
                        "Historical assessment",
                        "historical",
                        "retrospective",
                    ),
                ]

                scenario["expected_evidence_sources"] = [

                    "machine_learning",
                ]

                scenario["description"] = (

                    "Cross-tool conversation: "
                    "order status to historical risk"
                )

                scenario["reference_basis"] = (

                    "Independent historical model "
                    "snapshot and conversation setup"
                )

                context_changes += 1

        # ==========================================
        # APPLY ADDITIONAL FACTS TO ALL CAPABILITIES
        # ==========================================

        for expected in scenario["expected_tools"]:

            name = expected["tool_name"]

            args = expected["required_arguments"]

            if name == "inventory_lookup":

                sku = args["sku"]

                if not args.get("warehouse"):

                    add_inventory_quantities(

                        scenario,

                        availability_by_sku[
                            sku
                        ]["network"],
                    )

            elif name == "order_delay_risk_prediction":

                number = args["call_off_number"]

                prediction = predictions[number]

                add_ml_prediction_facts(
                    scenario,
                    prediction,
                )

                if prediction["risk_level"] == "LOW":

                    low_risk_cases += 1

        if scenario["query"] != old_query:

            changed_queries += 1

        added_facts += (

            len(scenario["expected_facts"])

            - original_fact_count
        )

    # ==============================================
    # STATIC VALIDATION
    # ==============================================

    validated = EvaluationDataset.model_validate(
        dataset
    )

    assert len(validated.scenarios) == 100

    assert Counter(

        row["category"]

        for row in original["scenarios"]

    ) == Counter(

        row.category

        for row in validated.scenarios
    )

    identities = {

        (

            tuple(
                query.strip().casefold()
                for query in row.setup_queries
            ),

            row.query.strip().casefold(),
        )

        for row in validated.scenarios
    }

    assert len(identities) == 100

    development = load(
        "agent_development.json"
    )

    development_identities = {

        (

            tuple(
                query.strip().casefold()
                for query in row.get(
                    "setup_queries", []
                )
            ),

            row["query"].strip().casefold(),
        )

        for row in development["scenarios"]
    }

    assert not (
        identities & development_identities
    )

    for scenario in validated.scenarios:

        expected = {

            item.tool_name

            for item in scenario.expected_tools
        }

        verified = {

            item.tool_name

            for item in scenario.expected_facts
        }

        assert expected <= verified, (

            scenario.scenario_id,

            expected - verified,
        )

    assert low_risk_cases > 0

    OUTPUT.write_text(

        validated.model_dump_json(indent=2),

        encoding="utf-8",
    )

    print(
        "\n========== REFINED BENCHMARK SUMMARY =========="
    )

    print(
        "Total scenarios:",
        len(validated.scenarios),
    )

    print("Changed queries:", changed_queries)

    print("Net additional facts:", added_facts)

    print("Warehouse-specific cases:", warehouse_cases)

    print("Receipt-only cases:", receipt_cases)

    print("Cross-tool context changes:", context_changes)

    print("Low-risk ML cases:", low_risk_cases)

    print("Missing tool-level facts: 0")

    print("Exact cross-split duplicates: 0")

    print("Category distribution:", dict(category_index))

    print("Original candidate SHA256:", sha(ARCHIVE))

    print("Refined candidate SHA256:", sha(OUTPUT))

    print("Output:", OUTPUT)

    print(
        "\nREFINED BENCHMARK CANDIDATE CREATED"
    )


if __name__ == "__main__":

    main()
