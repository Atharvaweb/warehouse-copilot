import json

from collections import Counter

from backend.app.rag.config import (
    EVALUATION_DIR,
    ensure_rag_directories,
)

from backend.app.rag.loader import (
    load_knowledge_base,
)

from backend.app.rag.chunker import (
    chunk_knowledge_base,
)


# Format:
# (query, [(document_id, section_number), ...])

DEVELOPMENT = [

    (
        "How do I investigate a stock discrepancy?",
        [("SOP-INV-002", "3")],
    ),

    (
        "Can quality held materials be allocated?",
        [
            ("SOP-QUA-001", "3"),
            ("SOP-OUT-002", "4"),
        ],
    ),

    (
        "What should I do when a customer order is at risk of delay?",
        [
            ("SOP-OPS-001", "3"),
            ("SOP-OPS-001", "4"),
        ],
    ),

    (
        "How should accepted and rejected delivery quantities be recorded?",
        [("SOP-OUT-004", "3")],
    ),

    (
        "SOP-INV-002",
        [
            ("SOP-INV-002", str(section))
            for section in range(1, 6)
        ],
    ),

    (
        "ASN goods receipt verification",
        [("SOP-INB-002", "3")],
    ),

    (
        "What should I do if the physical quantity does not match the system balance?",
        [
            ("SOP-INV-001", "3"),
            ("SOP-INV-002", "3"),
        ],
    ),

    (
        "How can I find materials that are not already committed to other orders?",
        [
            ("SOP-OUT-002", "3"),
            ("SOP-OPS-002", "3"),
        ],
    ),

    (
        "What records are needed for a goods receipt?",
        [("SOP-INB-001", "5")],
    ),

    (
        "Who can authorise the release of restricted material?",
        [
            ("SOP-QUA-001", "2"),
            ("SOP-QUA-001", "3"),
        ],
    ),

    (
        "How should damaged engineering components be documented?",
        [("SOP-QUA-002", "3")],
    ),

    (
        "How do I choose an appropriate putaway location?",
        [("SOP-STO-001", "3")],
    ),

    (
        "How should cable trays and steel brackets be identified?",
        [("SOP-STO-002", "3")],
    ),

    (
        "What approval is needed before adjusting inventory?",
        [
            ("SOP-INV-003", "3"),
            ("SOP-INV-003", "4"),
        ],
    ),

    (
        "How should blocked picking tasks be recorded?",
        [("SOP-OUT-003", "4")],
    ),

    (
        "Which information is required when creating a call-off?",
        [
            ("SOP-OUT-001", "3"),
            ("SOP-OUT-001", "5"),
        ],
    ),
]


HELD_OUT = [

    (
        "A supplier has delivered more units than the purchase order specifies. What happens next?",
        [("SOP-INB-002", "4")],
    ),

    (
        "A pallet has arrived without an identifiable item code or purchase order. What should be done?",
        [("SOP-INB-001", "4")],
    ),

    (
        "Missing certification is preventing material from being released. Who should review it?",
        [("SOP-QUA-001", "4")],
    ),

    (
        "An inspection has identified defective material that is needed for an upcoming shipment. How should this be managed?",
        [
            ("SOP-QUA-002", "3"),
            ("SOP-QUA-002", "4"),
        ],
    ),

    (
        "The proposed destination bin is inactive. Can the stock still be transferred there?",
        [("SOP-STO-001", "4")],
    ),

    (
        "Can I determine lifting equipment suitability from a steel component description alone?",
        [("SOP-STO-002", "4")],
    ),

    (
        "How do I calculate the difference between the expected stock balance and the actual count?",
        [("SOP-INV-001", "3")],
    ),

    (
        "An investigation cannot establish why inventory disappeared. How should the cause be recorded?",
        [
            ("SOP-INV-002", "3"),
            ("SOP-INV-002", "4"),
        ],
    ),

    (
        "What information must be retained after an authorised stock correction?",
        [("SOP-INV-003", "5")],
    ),

    (
        "Some quantities on a customer material request have been formally cancelled. How is the remaining requirement determined?",
        [("SOP-OUT-001", "3")],
    ),

    (
        "How can I prevent the same inventory from being promised to two different customers?",
        [
            ("SOP-OUT-002", "3"),
            ("SOP-OUT-002", "4"),
        ],
    ),

    (
        "What should happen to a reservation when its associated material has been picked?",
        [
            ("SOP-OUT-003", "3"),
            ("SOP-OUT-002", "3"),
        ],
    ),

    (
        "Does sending a shipment prove that the customer accepted every item?",
        [
            ("SOP-OUT-004", "4"),
            ("SOP-OUT-001", "4"),
        ],
    ),

    (
        "Can a historical risk estimate from several months ago be presented as today's operational risk?",
        [("SOP-OPS-001", "4")],
    ),

    (
        "Should anticipated supplier deliveries be counted as stock already available for allocation?",
        [("SOP-OPS-002", "4")],
    ),

    (
        "What evidence is required to record an escalation for an endangered delivery deadline?",
        [("SOP-OPS-001", "5")],
    ),
]


DEVELOPMENT_UNSUPPORTED = [

    "How do I submit an annual leave request?",

    "What is the capital of France?",

    "How do I configure my company email?",

    "What is the warehouse employee pension contribution rate?",

    "What is the exact maximum lifting capacity of forklift FL-001?",

    "What is the permitted maximum stacking height for steel components?",

    "What is the process for customer invoice payment?",

    "How do I reset my payroll account password?",
]


HELD_OUT_UNSUPPORTED = [

    "How many days of sick leave am I entitled to?",

    "What is the warehouse fire alarm test schedule?",

    "Which specific crane model should be used to lift a five tonne steel assembly?",

    "What is the mandatory forklift inspection interval at this facility?",

    "What is the company policy on employee disciplinary hearings?",

    "Who is the current chief executive of the organisation?",

    "What temperature must the warehouse maintain during winter?",

    "What is the exact financial penalty for missing a customer delivery deadline?",
]


def main():

    ensure_rag_directories()

    chunks = chunk_knowledge_base(
        load_knowledge_base()
    )

    section_lookup = {}

    for chunk in chunks:

        identity = (
            chunk.document_id,
            chunk.section_number,
        )

        section_lookup.setdefault(
            identity,
            [],
        ).append(chunk.chunk_id)

    benchmark = []

    partitions = [

        (
            "development",
            DEVELOPMENT,
            DEVELOPMENT_UNSUPPORTED,
        ),

        (
            "test",
            HELD_OUT,
            HELD_OUT_UNSUPPORTED,
        ),
    ]

    for partition, positives, negatives in partitions:

        prefix = (
            "DEV"
            if partition == "development"
            else "TEST"
        )

        for index, (query, references) in enumerate(
            positives,
            start=1,
        ):

            relevant_ids = []

            for reference in references:

                if reference not in section_lookup:

                    raise ValueError(
                        f"Unknown benchmark reference: {reference}"
                    )

                relevant_ids.extend(
                    section_lookup[reference]
                )

            benchmark.append({

                "query_id": f"{prefix}-P{index:03d}",

                "partition": partition,

                "query": query,

                "answerable": True,

                "relevant_sections": [

                    {
                        "document_id": document_id,
                        "section_number": section_number,
                    }

                    for document_id, section_number in references
                ],

                "relevant_chunk_ids": sorted(
                    set(relevant_ids)
                ),
            })

        for index, query in enumerate(
            negatives,
            start=1,
        ):

            benchmark.append({

                "query_id": f"{prefix}-N{index:03d}",

                "partition": partition,

                "query": query,

                "answerable": False,

                "relevant_sections": [],

                "relevant_chunk_ids": [],
            })

    assert len(benchmark) == 48

    assert len({

        item["query"].strip().lower()

        for item in benchmark

    }) == len(benchmark)

    assert all(

        bool(item["relevant_chunk_ids"])
        == item["answerable"]

        for item in benchmark
    )

    path = (
        EVALUATION_DIR / "rag_benchmark.json"
    )

    path.write_text(

        json.dumps(
            benchmark,
            indent=4,
        ),

        encoding="utf-8",
    )

    print("\n========== RAG BENCHMARK ==========")

    print("Total queries:", len(benchmark))

    for partition in ("development", "test"):

        subset = [

            item

            for item in benchmark

            if item["partition"] == partition
        ]

        print("\nPartition:", partition)

        print("Queries:", len(subset))

        print(

            "Answerability:",

            dict(
                Counter(
                    item["answerable"]
                    for item in subset
                )
            ),
        )

    print("\nBenchmark:", path)

    print("\nRAG BENCHMARK GENERATED")


if __name__ == "__main__":

    main()