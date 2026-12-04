import json

from time import perf_counter

import numpy as np

from backend.app.rag.config import REPORT_DIR

from backend.app.rag.retriever import (
    get_warehouse_retriever,
)

from backend.app.rag.embeddings import (
    get_embedding_engine,
)

from backend.app.rag.reranker import (
    get_reranker,
)

from scripts.verify_hybrid_retrieval import (
    QUERIES,
)


MODES = [

    "dense",

    "bm25",

    "hybrid",

    "hybrid_rerank",
]


def main():

    started = perf_counter()

    retriever = get_warehouse_retriever()

    embedding = get_embedding_engine()

    reranker = get_reranker()

    print("\n========== MODEL INITIALIZATION ==========")

    print(
        "Retriever initialization seconds:",
        round(
            retriever.initialization_seconds,
            4,
        ),
    )

    print(
        "Embedding model load seconds:",
        round(embedding.load_seconds, 4),
    )

    print(
        "Reranker model load seconds:",
        round(reranker.load_seconds, 4),
    )

    # Warm up the complete pipeline.

    retriever.retrieve(
        "Stock discrepancy investigation",
        mode="hybrid_rerank",
    )

    print("\nBoth neural models loaded successfully")

    reports = []

    latencies = {
        mode: []
        for mode in MODES
    }

    for query in QUERIES:

        print("\n" + "=" * 65)

        print("Query:", query)

        query_report = {
            "query": query,
            "modes": {},
        }

        for mode in MODES:

            result = retriever.retrieve(

                query,

                mode=mode,

                top_k=5,
            )

            latencies[mode].append(
                result["retrieval_latency_ms"]
            )

            print("\nMODE:", mode)

            for item in result["evidence"][:3]:

                score = item["scores"][
                    {

                        "dense": "dense_score",

                        "bm25": "bm25_score",

                        "hybrid": "rrf_score",

                        "hybrid_rerank":
                            "reranker_score",

                    }[mode]
                ]

                print(

                    item["rank"],

                    "| Score:",
                    round(score, 5),

                    "|",
                    item["citation"],
                )

            print(

                "Latency:",

                result["retrieval_latency_ms"],

                "ms",
            )

            query_report["modes"][mode] = result

        reports.append(query_report)

    print("\n========== FILTERING AND EDGE CASES ==========")

    result = retriever.retrieve(
        "Explain SOP-INV-002",
        mode="hybrid_rerank",
    )

    assert result["evidence"]

    assert all(

        item["document_id"] == "SOP-INV-002"

        for item in result["evidence"]
    )

    print("Explicit document identifier: PASSED")

    result = retriever.retrieve(
        "Explain SOP-INV-999",
        mode="hybrid_rerank",
    )

    assert result["status"] == "no_results"

    print("Unknown document identifier: PASSED")

    result = retriever.retrieve(

        "How do I investigate inventory differences?",

        mode="hybrid_rerank",

        domain="INV",
    )

    assert result["evidence"]

    assert all(

        item["domain"] == "INV"

        for item in result["evidence"]
    )

    print("Domain filtering: PASSED")

    result = retriever.retrieve(

        "xyzunknownkeyword987",

        mode="bm25",
    )

    assert result["status"] == "no_results"

    print("Unknown keyword handling: PASSED")

    first = retriever.retrieve(
        "stock discrepancy",
        mode="hybrid_rerank",
    )

    second = retriever.retrieve(
        "stock discrepancy",
        mode="hybrid_rerank",
    )

    assert [

        item["chunk_id"]

        for item in first["evidence"]

    ] == [

        item["chunk_id"]

        for item in second["evidence"]
    ]

    print("Deterministic reranking: PASSED")

    print("\n========== LATENCY COMPARISON ==========")

    statistics = {}

    for mode, values in latencies.items():

        metrics = {

            "mean_ms": float(np.mean(values)),

            "median_ms": float(np.median(values)),

            "p95_ms": float(
                np.percentile(values, 95)
            ),

            "maximum_ms": float(np.max(values)),
        }

        statistics[mode] = metrics

        print(
            mode,
            "|",
            {
                key: round(value, 3)
                for key, value in metrics.items()
            }
        )

    report = {

        "total_queries": len(QUERIES),

        "retrieval_modes": MODES,

        "queries": reports,

        "latency_statistics": statistics,

        "validation_passed": True,

        "total_runtime_seconds":
            perf_counter() - started,
    }

    report_path = (
        REPORT_DIR / "reranking_verification.json"
    )

    report_path.write_text(

        json.dumps(report, indent=4),

        encoding="utf-8",
    )

    print("\nReport:", report_path)

    print(
        "Total runtime:",
        round(
            report["total_runtime_seconds"],
            3,
        ),
        "seconds",
    )

    print("\nUNIFIED RETRIEVAL AND RERANKING VERIFIED")


if __name__ == "__main__":

    main()