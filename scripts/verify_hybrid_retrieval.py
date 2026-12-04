import json

from time import perf_counter

import numpy as np

from backend.app.rag.config import REPORT_DIR

from backend.app.rag.loader import (
    load_knowledge_base,
)

from backend.app.rag.chunker import (
    chunk_knowledge_base,
)

from backend.app.rag.embeddings import (
    get_embedding_engine,
)

from backend.app.rag.vector_store import (
    FaissVectorStore,
)

from backend.app.rag.keyword_index import (
    BM25KeywordIndex,
)

from backend.app.rag.hybrid import (
    HybridRetriever,
    reciprocal_rank_fusion,
)


QUERIES = [

    "How do I investigate a stock discrepancy?",

    "Can quality held materials be allocated?",

    "What should I do when a customer order is at risk of delay?",

    "How should accepted and rejected delivery quantities be recorded?",

    "SOP-INV-002",

    "ASN goods receipt verification",

    "What should I do if the physical quantity does not match the system balance?",

    "How can I find materials that are not already committed to other orders?",
]


def print_results(name, results):

    print(f"\n{name}:")

    for rank, result in enumerate(
        results[:3],
        start=1,
    ):

        print(
            rank,
            "|",
            result["chunk"].citation,
        )


def main():

    started = perf_counter()

    chunks = chunk_knowledge_base(
        load_knowledge_base()
    )

    store = FaissVectorStore.load(
        expected_chunks=chunks
    )

    keyword_index = BM25KeywordIndex(
        chunks
    )

    engine = get_embedding_engine()

    hybrid = HybridRetriever(

        store,

        keyword_index,

        engine,
    )

    reports = []

    latencies = []

    print("\n========== HYBRID RETRIEVAL ==========")

    for query in QUERIES:

        dense = store.search(

            engine.embed_query(query),

            top_k=5,
        )

        bm25 = keyword_index.search(

            query,

            top_k=5,
        )

        query_started = perf_counter()

        results = hybrid.search(
            query
        )

        latency_ms = (
            perf_counter() - query_started
        ) * 1000

        latencies.append(latency_ms)

        assert results

        assert len(results) == len({

            result["chunk"].chunk_id

            for result in results
        })

        print("\n" + "=" * 60)

        print("Query:", query)

        print_results("Dense", dense)

        print_results("BM25", bm25)

        print_results("Hybrid", results)

        print("\nHybrid score breakdown:")

        for rank, result in enumerate(
            results[:5],
            start=1,
        ):

            print(

                rank,

                "| Dense rank:",
                result["dense_rank"],

                "| BM25 rank:",
                result["bm25_rank"],

                "| RRF:",
                round(result["rrf_score"], 6),

                "|",
                result["chunk"].citation,
            )

        print(
            "Hybrid latency:",
            round(latency_ms, 3),
            "ms",
        )

        reports.append({

            "query": query,

            "dense_top_5": [

                r["chunk"].chunk_id

                for r in dense
            ],

            "bm25_top_5": [

                r["chunk"].chunk_id

                for r in bm25
            ],

            "hybrid_top_5": [

                {

                    "chunk_id":
                        r["chunk"].chunk_id,

                    "citation":
                        r["chunk"].citation,

                    "dense_rank":
                        r["dense_rank"],

                    "bm25_rank":
                        r["bm25_rank"],

                    "rrf_score":
                        r["rrf_score"],
                }

                for r in results[:5]
            ],

            "latency_ms": latency_ms,
        })

    print("\n========== FUSION VALIDATION ==========")

    filtered = hybrid.search(

        "stock discrepancy investigation",

        domain="INV",
    )

    assert filtered

    assert all(

        r["chunk"].domain == "INV"

        for r in filtered
    )

    print("Domain filtering: PASSED")

    filtered = hybrid.search(

        "inventory adjustment",

        document_id="SOP-INV-003",
    )

    assert filtered

    assert all(

        r["chunk"].document_id == "SOP-INV-003"

        for r in filtered
    )

    print("Document filtering: PASSED")

    assert reciprocal_rank_fusion(
        [],
        [],
    ) == []

    print("Empty fusion handling: PASSED")

    query = "stock discrepancy"

    first = hybrid.search(query)

    second = hybrid.search(query)

    assert [

        r["chunk"].chunk_id

        for r in first

    ] == [

        r["chunk"].chunk_id

        for r in second
    ]

    print("Deterministic ranking: PASSED")

    report = {

        "queries": reports,

        "total_queries": len(QUERIES),

        "mean_latency_ms":
            float(np.mean(latencies)),

        "median_latency_ms":
            float(np.median(latencies)),

        "maximum_latency_ms":
            float(np.max(latencies)),

        "validation_passed": True,

        "total_runtime_seconds":
            perf_counter() - started,
    }

    report_path = (
        REPORT_DIR / "hybrid_verification.json"
    )

    report_path.write_text(

        json.dumps(report, indent=4),

        encoding="utf-8",
    )

    print("\n========== PERFORMANCE ==========")

    print(
        "Mean latency:",
        round(report["mean_latency_ms"], 3),
        "ms",
    )

    print(
        "Median latency:",
        round(report["median_latency_ms"], 3),
        "ms",
    )

    print(
        "Maximum latency:",
        round(report["maximum_latency_ms"], 3),
        "ms",
    )

    print("\nReport:", report_path)

    print("\nHYBRID RETRIEVAL VERIFIED")


if __name__ == "__main__":

    main()