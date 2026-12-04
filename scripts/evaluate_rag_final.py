import hashlib
import json

from time import perf_counter

import numpy as np
import pandas as pd

from backend.app.rag.config import (
    EVALUATION_DIR,
    REPORT_DIR,
    INDEX_DIR,
    DEFAULT_RETRIEVAL_MODE,
    RERANKER_RELEVANCE_THRESHOLD,
    RETRIEVAL_POLICY_VERSION,
    DENSE_TOP_K,
    BM25_TOP_K,
    HYBRID_TOP_K,
    FINAL_TOP_K,
    TARGET_RECALL_AT_5,
    TARGET_MRR_AT_10,
    TARGET_ANSWERABLE_ACCEPTANCE,
    TARGET_UNSUPPORTED_REJECTION,
)

from backend.app.rag.retriever import (
    get_warehouse_retriever,
)

from backend.app.rag.evaluation import (
    evaluate_ranking,
)

from backend.app.rag.relevance import (
    apply_relevance_gate,
)

from backend.app.tools.sop import (
    warehouse_sop_retrieval,
)

from scripts.evaluate_rag import (
    MODES,
    SCORE_KEYS,
)


def fingerprint(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def evaluate_test_mode(
    retriever,
    questions,
    mode,
):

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

            "retrieved_ids": retrieved_ids,

            "relevant_ids":
                item["relevant_chunk_ids"],

            "top_score": (

                evidence[0]["scores"][
                    SCORE_KEYS[mode]
                ]

                if evidence

                else None
            ),

            "metrics": metrics,

            "latency_ms":
                result["retrieval_latency_ms"],
        })

    positives = [

        record["metrics"]

        for record in records

        if record["answerable"]
    ]

    summary = {

        key: float(

            np.mean([

                metrics[key]

                for metrics in positives
            ])
        )

        for key in positives[0]
    }

    latencies = [

        record["latency_ms"]

        for record in records
    ]

    summary["mean_latency_ms"] = float(
        np.mean(latencies)
    )

    summary["p95_latency_ms"] = float(
        np.percentile(latencies, 95)
    )

    return {

        "summary": summary,

        "queries": records,
    }


def evaluate_operational_tool(questions):

    records = []

    tp = tn = fp = fn = 0

    for item in questions:

        result = warehouse_sop_retrieval(

            item["query"],

            top_k=FINAL_TOP_K,
        )

        accepted = result[
            "relevance_gate"
        ]["accepted"]

        answerable = item["answerable"]

        if answerable and accepted:
            tp += 1

        elif answerable:
            fn += 1

        elif accepted:
            fp += 1

        else:
            tn += 1

        retrieved_ids = [

            entry["chunk_id"]

            for entry in result["evidence"]
        ]

        relevant = set(
            item["relevant_chunk_ids"]
        )

        hits = len(
            relevant.intersection(retrieved_ids)
        )

        gated_recall = (

            hits / len(relevant)

            if answerable

            else None
        )

        supported_hit = (

            bool(hits)

            if answerable

            else None
        )

        record = {

            "query_id": item["query_id"],

            "query": item["query"],

            "answerable": answerable,

            "accepted": accepted,

            "status": result["status"],

            "decision_correct":
                accepted == answerable,

            "top_score": result[
                "relevance_gate"
            ]["top_score"],

            "retrieved_ids": retrieved_ids,

            "gated_recall_at_5":
                gated_recall,

            "supported_hit":
                supported_hit,

            "execution_ms":
                result["execution_ms"],
        }

        records.append(record)

        print(

            item["query_id"],

            "| Expected:",
            "ACCEPT" if answerable else "REJECT",

            "| Actual:",
            "ACCEPT" if accepted else "REJECT",

            "|",
            "PASS" if accepted == answerable
            else "FAIL",

            "| Score:",

            round(record["top_score"], 5)

            if record["top_score"] is not None

            else None,
        )

    positives = [

        record

        for record in records

        if record["answerable"]
    ]

    answerable_acceptance = tp / (tp + fn)

    unsupported_rejection = tn / (tn + fp)

    return {

        "answerable_acceptance":
            answerable_acceptance,

        "unsupported_rejection":
            unsupported_rejection,

        "balanced_accuracy": (

            answerable_acceptance
            + unsupported_rejection

        ) / 2,

        "accuracy": (
            tp + tn
        ) / len(records),

        "confusion_matrix": [

            [tn, fp],

            [fn, tp],
        ],

        "gated_recall_at_5": float(

            np.mean([

                record["gated_recall_at_5"]

                for record in positives
            ])
        ),

        "gated_evidence_hit_rate": float(

            np.mean([

                record["supported_hit"]

                for record in positives
            ])
        ),

        "mean_execution_ms": float(

            np.mean([

                record["execution_ms"]

                for record in records
            ])
        ),

        "p95_execution_ms": float(

            np.percentile(

                [
                    record["execution_ms"]

                    for record in records
                ],

                95,
            )
        ),

        "queries": records,
    }


def main():

    started = perf_counter()

    benchmark_path = (
        EVALUATION_DIR / "rag_benchmark.json"
    )

    benchmark = json.loads(
        benchmark_path.read_text(
            encoding="utf-8"
        )
    )

    test = [

        item

        for item in benchmark

        if item["partition"] == "test"
    ]

    assert len(test) == 24

    assert sum(
        item["answerable"] for item in test
    ) == 16

    print("\n========== LOCKED CONFIGURATION ==========")

    print("Mode:", DEFAULT_RETRIEVAL_MODE)

    print("Dense K:", DENSE_TOP_K)

    print("BM25 K:", BM25_TOP_K)

    print("Candidate K:", HYBRID_TOP_K)

    print("Final K:", FINAL_TOP_K)

    print(
        "Relevance threshold:",
        RERANKER_RELEVANCE_THRESHOLD,
    )

    assert DEFAULT_RETRIEVAL_MODE == "hybrid_rerank"

    assert (
        DENSE_TOP_K,
        BM25_TOP_K,
        HYBRID_TOP_K,
        FINAL_TOP_K,
    ) == (15, 15, 12, 5)

    assert (
        RERANKER_RELEVANCE_THRESHOLD
        == -4.8166797161102295
    )

    retriever = get_warehouse_retriever()

    # Warm the pipeline using a development query.

    retriever.retrieve(

        "Stock discrepancy investigation",

        mode=DEFAULT_RETRIEVAL_MODE,
    )

    results = {}

    comparison = []

    for mode in MODES:

        print("\nEvaluating test mode:", mode)

        result = evaluate_test_mode(

            retriever,

            test,

            mode,
        )

        results[mode] = result

        comparison.append({

            "mode": mode,

            **result["summary"],
        })

    table = pd.DataFrame(comparison)

    print("\n========== HELD-OUT RETRIEVAL RESULTS ==========")

    print(
        table.round(4).to_string(index=False)
    )

    print("\n========== OPERATIONAL TOOL EVALUATION ==========")

    operational = evaluate_operational_tool(test)

    print("\n========== RELEVANCE GATE RESULTS ==========")

    for key, value in operational.items():

        if key != "queries":

            print(

                key,

                ":",

                round(value, 5)

                if isinstance(value, float)

                else value,
            )

    selected = results[
        DEFAULT_RETRIEVAL_MODE
    ]["summary"]

    targets = {

        "recall_at_5": {

            "actual": selected["recall_at_5"],

            "target": TARGET_RECALL_AT_5,
        },

        "mrr_at_10": {

            "actual": selected["mrr_at_10"],

            "target": TARGET_MRR_AT_10,
        },

        "answerable_acceptance": {

            "actual":
                operational["answerable_acceptance"],

            "target":
                TARGET_ANSWERABLE_ACCEPTANCE,
        },

        "unsupported_rejection": {

            "actual":
                operational["unsupported_rejection"],

            "target":
                TARGET_UNSUPPORTED_REJECTION,
        },
    }

    print("\n========== TARGET ASSESSMENT ==========")

    for name, assessment in targets.items():

        assessment["passed"] = (

            assessment["actual"]

            >= assessment["target"]
        )

        print(

            name,

            "| Actual:",
            round(assessment["actual"], 5),

            "| Target:",
            assessment["target"],

            "|",

            "PASSED"

            if assessment["passed"]

            else "NOT MET",
        )

    print("\n========== FAILED TEST CASES ==========")

    for record in operational["queries"]:

        incorrect_decision = (
            not record["decision_correct"]
        )

        missing_evidence = (

            record["answerable"]

            and not record["supported_hit"]
        )

        if incorrect_decision or missing_evidence:

            print(

                record["query_id"],

                "| Status:", record["status"],

                "| Decision correct:",
                record["decision_correct"],

                "| Evidence hit:",
                record["supported_hit"],

                "|",

                record["query"],
            )

    report = {

        "partition": "test",

        "test_evaluated": True,

        "total_queries": len(test),

        "answerable_queries": 16,

        "unsupported_queries": 8,

        "selected_mode": DEFAULT_RETRIEVAL_MODE,

        "policy_version": RETRIEVAL_POLICY_VERSION,

        "relevance_threshold":
            RERANKER_RELEVANCE_THRESHOLD,

        "benchmark_sha256":
            fingerprint(benchmark_path),

        "index_manifest_sha256":

            fingerprint(
                INDEX_DIR / "manifest.json"
            ),

        "retrieval_results": results,

        "operational_tool_results": operational,

        "target_assessment": targets,

        "runtime_seconds":
            perf_counter() - started,
    }

    report_path = (
        REPORT_DIR / "rag_final_test_metrics.json"
    )

    report_path.write_text(

        json.dumps(report, indent=4),

        encoding="utf-8",
    )

    table.to_csv(

        REPORT_DIR / "rag_final_test_comparison.csv",

        index=False,
    )

    pd.DataFrame(

        operational["queries"]

    ).to_csv(

        REPORT_DIR / "rag_test_predictions.csv",

        index=False,
    )

    print("\n========== FINAL SUMMARY ==========")

    print(

        "Targets met:",

        sum(
            value["passed"]

            for value in targets.values()
        ),

        "/",

        len(targets),
    )

    print("Report:", report_path)

    print(

        "Runtime:",

        round(report["runtime_seconds"], 3),

        "seconds",
    )

    print("\nFINAL HELD-OUT RAG EVALUATION COMPLETED")


if __name__ == "__main__":

    main()