import json

from time import perf_counter

import numpy as np

from backend.app.rag.config import (
    EVALUATION_DIR,
    REPORT_DIR,
)

from backend.app.rag.retriever import (
    get_warehouse_retriever,
)

from backend.app.rag.embeddings import (
    get_embedding_engine,
)

from backend.app.rag.reranker import (
    get_reranker,
)

from backend.app.rag.hybrid import (
    reciprocal_rank_fusion,
)

from backend.app.rag.evaluation import (
    evaluate_ranking,
)

from scripts.evaluate_rag import (
    select_relevance_threshold,
)


CONFIGURATIONS = [

    (15, 12),

    (20, 16),

    (25, 20),

    (30, 25),
]


FAILURE_IDS = {

    "DEV-P008",

    "DEV-P010",

    "DEV-P011",
}


def main():

    started = perf_counter()

    benchmark = json.loads(

        (
            EVALUATION_DIR / "rag_benchmark.json"
        ).read_text(encoding="utf-8")
    )

    development = [

        item

        for item in benchmark

        if item["partition"] == "development"
    ]

    retriever = get_warehouse_retriever()

    engine = get_embedding_engine()

    reranker = get_reranker()

    retriever.retrieve(
        "Stock discrepancy investigation"
    )

    print("\n========== RETRIEVAL DIAGNOSTICS ==========")

    comparison = []

    for retrieval_k, candidate_k in CONFIGURATIONS:

        print(
            "\nConfiguration:",
            f"retrieval_k={retrieval_k}",
            f"candidate_k={candidate_k}",
        )

        records = []

        for item in development:

            query = item["query"]

            query_started = perf_counter()

            # Preserve the existing exact-ID
            # filtering behaviour.

            document_id = None

            if query.strip().upper() in retriever.document_ids:

                document_id = query.strip().upper()

            dense = retriever.vector_store.search(

                engine.embed_query(query),

                top_k=retrieval_k,

                document_id=document_id,
            )

            bm25 = retriever.keyword_index.search(

                query,

                top_k=retrieval_k,

                document_id=document_id,
            )

            candidates = reciprocal_rank_fusion(

                dense,

                bm25,

                top_k=candidate_k,
            )

            reranked = reranker.rerank(

                query,

                candidates,

                top_k=10,
            )

            latency_ms = (

                perf_counter() - query_started

            ) * 1000

            relevant = set(
                item["relevant_chunk_ids"]
            )

            candidate_ids = {

                result["chunk"].chunk_id

                for result in candidates
            }

            retrieved_ids = [

                result["chunk"].chunk_id

                for result in reranked
            ]

            metrics = None

            candidate_recall = None

            if item["answerable"]:

                candidate_recall = (

                    len(relevant & candidate_ids)

                    / len(relevant)
                )

                metrics = evaluate_ranking(

                    retrieved_ids,

                    relevant,
                )

            record = {

                "query_id": item["query_id"],

                "query": query,

                "answerable": item["answerable"],

                "candidate_recall": candidate_recall,

                "metrics": metrics,

                "top_score": (

                    reranked[0]["reranker_score"]

                    if reranked

                    else None
                ),

                "latency_ms": latency_ms,

                "candidate_ids": sorted(
                    candidate_ids
                ),

                "retrieved_ids": retrieved_ids,
            }

            records.append(record)

            if item["query_id"] in FAILURE_IDS:

                print(

                    item["query_id"],

                    "| Candidate recall:",
                    round(candidate_recall, 4),

                    "| Recall@5:",
                    round(metrics["recall_at_5"], 4),

                    "| MRR@10:",
                    round(metrics["mrr_at_10"], 4),
                )

        positives = [

            record

            for record in records

            if record["answerable"]
        ]

        summary = {

            key: float(

                np.mean([

                    record["metrics"][key]

                    for record in positives
                ])
            )

            for key in positives[0]["metrics"]
        }

        summary["mean_candidate_recall"] = float(

            np.mean([

                record["candidate_recall"]

                for record in positives
            ])
        )

        summary["mean_latency_ms"] = float(

            np.mean([

                record["latency_ms"]

                for record in records
            ])
        )

        summary["p95_latency_ms"] = float(

            np.percentile(

                [
                    record["latency_ms"]
                    for record in records
                ],

                95,
            )
        )

        gate = select_relevance_threshold(
            records
        )

        comparison.append({

            "retrieval_k": retrieval_k,

            "candidate_k": candidate_k,

            "summary": summary,

            "relevance_gate": gate,

            "queries": records,
        })

    print("\n========== CONFIGURATION COMPARISON ==========")

    for result in comparison:

        metrics = result["summary"]

        gate = result["relevance_gate"]

        print(

            "\nRetrieval K:",
            result["retrieval_k"],

            "| Candidate K:",
            result["candidate_k"],
        )

        for key, value in metrics.items():

            print(
                key,
                ":",
                round(value, 5),
            )

        print(

            "Gate balanced accuracy:",

            round(
                gate["balanced_accuracy"],
                5,
            ),
        )

        print(

            "Gate threshold:",

            gate["threshold"],
        )

        print(

            "Gate confusion matrix:",

            gate["confusion_matrix"],
        )

    report = {

        "partition": "development",

        "configurations": comparison,

        "test_evaluated": False,

        "runtime_seconds":
            perf_counter() - started,
    }

    path = (
        REPORT_DIR / "rag_candidate_diagnostics.json"
    )

    path.write_text(

        json.dumps(report, indent=4),

        encoding="utf-8",
    )

    print("\nReport:", path)

    print(

        "Runtime:",

        round(
            report["runtime_seconds"],
            3,
        ),

        "seconds",
    )

    print("\nRETRIEVAL DIAGNOSTICS COMPLETED")


if __name__ == "__main__":

    main()