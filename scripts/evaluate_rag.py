import json

from time import perf_counter

import numpy as np
import pandas as pd

from backend.app.rag.config import (
    EVALUATION_DIR,
    REPORT_DIR,
)

from backend.app.rag.retriever import (
    get_warehouse_retriever,
)

from backend.app.rag.evaluation import (
    evaluate_ranking,
)


MODES = [

    "dense",

    "bm25",

    "hybrid",

    "hybrid_rerank",
]


SCORE_KEYS = {

    "dense": "dense_score",

    "bm25": "bm25_score",

    "hybrid": "rrf_score",

    "hybrid_rerank": "reranker_score",
}


def select_relevance_threshold(records):

    scores = [

        record["top_score"]

        for record in records

        if record["top_score"] is not None
    ]

    if not scores:

        raise ValueError(
            "No retrieval scores available"
        )

    unique_scores = sorted(
        set(scores)
    )

    thresholds = [

        float(
            np.nextafter(
                unique_scores[0],
                -np.inf,
            )
        ),

        *[

            (left + right) / 2

            for left, right in zip(
                unique_scores,
                unique_scores[1:],
            )
        ],

        float(
            np.nextafter(
                unique_scores[-1],
                np.inf,
            )
        ),
    ]

    candidates = []

    for threshold in thresholds:

        tp = tn = fp = fn = 0

        for record in records:

            accepted = (

                record["top_score"] is not None

                and record["top_score"] >= threshold
            )

            answerable = record["answerable"]

            if answerable and accepted:
                tp += 1

            elif answerable:
                fn += 1

            elif accepted:
                fp += 1

            else:
                tn += 1

        answerable_recall = tp / (tp + fn)

        rejection_recall = tn / (tn + fp)

        balanced_accuracy = (

            answerable_recall
            + rejection_recall

        ) / 2

        candidates.append({

            "threshold": float(threshold),

            "answerable_recall":
                answerable_recall,

            "rejection_recall":
                rejection_recall,

            "balanced_accuracy":
                balanced_accuracy,

            "confusion_matrix": [

                [tn, fp],

                [fn, tp],
            ],
        })

    return max(

        candidates,

        key=lambda candidate: (

            candidate["balanced_accuracy"],

            candidate["answerable_recall"],

            candidate["threshold"],
        )
    )


def evaluate_mode(retriever, questions, mode):

    records = []

    for item in questions:

        result = retriever.retrieve(

            item["query"],

            mode=mode,

            top_k=10,
        )

        evidence = result["evidence"]

        retrieved_ids = [

            entry["chunk_id"]

            for entry in evidence
        ]

        top_score = (

            evidence[0]["scores"][SCORE_KEYS[mode]]

            if evidence

            else None
        )

        metrics = None

        if item["answerable"]:

            metrics = evaluate_ranking(

                retrieved_ids,

                item["relevant_chunk_ids"],
            )

        records.append({

            "query_id": item["query_id"],

            "query": item["query"],

            "answerable": item["answerable"],

            "top_score": top_score,

            "retrieved_ids": retrieved_ids,

            "metrics": metrics,

            "latency_ms":
                result["retrieval_latency_ms"],
        })

    positive_records = [

        record["metrics"]

        for record in records

        if record["answerable"]
    ]

    summary = {

        key: float(

            np.mean([

                metrics[key]

                for metrics in positive_records
            ])
        )

        for key in positive_records[0]
    }

    latencies = [

        record["latency_ms"]

        for record in records
    ]

    summary.update({

        "mean_latency_ms":
            float(np.mean(latencies)),

        "p95_latency_ms":
            float(np.percentile(latencies, 95)),
    })

    threshold = select_relevance_threshold(
        records
    )

    return {

        "summary": summary,

        "relevance_gate": threshold,

        "queries": records,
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

    assert len(development) == 24

    retriever = get_warehouse_retriever()

    # Warm both neural models before benchmarking.

    retriever.retrieve(

        "Stock discrepancy investigation",

        mode="hybrid_rerank",
    )

    results = {}

    comparison = []

    for mode in MODES:

        print("\nEvaluating:", mode)

        report = evaluate_mode(

            retriever,

            development,

            mode,
        )

        results[mode] = report

        summary = report["summary"]

        gate = report["relevance_gate"]

        comparison.append({

            "mode": mode,

            **summary,

            "gate_threshold":
                gate["threshold"],

            "answerable_recall":
                gate["answerable_recall"],

            "rejection_recall":
                gate["rejection_recall"],

            "gate_balanced_accuracy":
                gate["balanced_accuracy"],
        })

    table = pd.DataFrame(comparison)

    print("\n========== DEVELOPMENT RESULTS ==========")

    print(

        table.round(4).to_string(index=False)
    )

    print("\n========== RELEVANCE SCORE DISTRIBUTIONS ==========")

    for mode, report in results.items():

        print("\nMode:", mode)

        for answerable in (True, False):

            scores = [

                record["top_score"]

                for record in report["queries"]

                if (
                    record["answerable"] == answerable
                    and record["top_score"] is not None
                )
            ]

            if scores:

                print(

                    "Answerable" if answerable else "Unsupported",

                    "| Min:", round(min(scores), 5),

                    "| Mean:", round(float(np.mean(scores)), 5),

                    "| Max:", round(max(scores), 5),
                )

        print(

            "Selected threshold:",

            report["relevance_gate"]["threshold"],
        )

        print(

            "Gate confusion matrix:",

            report["relevance_gate"]["confusion_matrix"],
        )

    print("\n========== RETRIEVAL MISSES ==========")

    for mode, report in results.items():

        misses = [

            record

            for record in report["queries"]

            if (

                record["answerable"]

                and record["metrics"]["recall_at_5"] < 1
            )
        ]

        print("\nMode:", mode)

        print("Incomplete recall:", len(misses))

        for record in misses:

            print(

                record["query_id"],

                "| Recall:",

                round(
                    record["metrics"]["recall_at_5"],
                    4,
                ),

                "|",

                record["query"],
            )

    output = {

        "partition": "development",

        "total_queries": len(development),

        "answerable_queries": 16,

        "unsupported_queries": 8,

        "results": results,

        "test_evaluated": False,

        "runtime_seconds":
            perf_counter() - started,
    }

    path = (
        REPORT_DIR / "rag_development_metrics.json"
    )

    path.write_text(

        json.dumps(output, indent=4),

        encoding="utf-8",
    )

    table.to_csv(

        REPORT_DIR / "rag_development_comparison.csv",

        index=False,
    )

    print("\nReport:", path)

    print(

        "Runtime:",

        round(output["runtime_seconds"], 3),

        "seconds",
    )

    print("\nDEVELOPMENT BENCHMARK COMPLETED")


if __name__ == "__main__":

    main()