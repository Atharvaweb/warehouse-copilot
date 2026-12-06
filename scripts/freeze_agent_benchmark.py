import hashlib
import json
import shutil

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from evaluation.agent.schemas import (
    EvaluationDataset,
)

from evaluation.agent.runner import (
    source_fingerprint,
    git_output,
)

from backend.app.agents.config import (
    AGENT_VERSION,
    LLM_MODEL,
    LLM_PROVIDER,
    LLM_CONTEXT_WINDOW,
    LLM_TEMPERATURE,
)

from backend.app.ml.config import (
    MODEL_DIR,
)


ROOT = Path(__file__).resolve().parents[1]

DATA = ROOT / "data" / "evaluation"

CANDIDATE = (
    DATA / "agent_benchmark_candidate_v2.json"
)

ACTIVE = DATA / "agent_benchmark.json"

ARCHIVE = (
    DATA
    / "archive"
    / "agent_benchmark_candidate_v1.json"
)

MANIFEST = DATA / "agent_benchmark_freeze.json"


def sha(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def identity(scenario):

    return (

        tuple(
            " ".join(query.split()).casefold()
            for query in scenario.setup_queries
        ),

        " ".join(
            scenario.query.split()
        ).casefold(),
    )


def main():

    if MANIFEST.exists():

        raise RuntimeError(
            "Benchmark freeze manifest already exists. "
            "Do not overwrite a frozen benchmark."
        )

    original_hash = (
        "fd0f9bbb55da0613c05c9e5951043007a"
        "bdc723e66efd8280bb5859706851e95"
    )

    candidate_hash = (
        "092ad89f27b204602b23f5f6905b6a972"
        "f572ab184e142de0281d4f33970e20d"
    )

    development_hash = (
        "31114def4991b8378ec2133cdb7ea91d"
        "667d7d24c035624fa95b256e975b649d"
    )

    assert sha(ARCHIVE) == original_hash

    assert sha(ACTIVE) == original_hash

    assert sha(CANDIDATE) == candidate_hash

    development_path = (
        DATA / "agent_development.json"
    )

    assert sha(development_path) == development_hash

    dataset = EvaluationDataset.model_validate_json(
        CANDIDATE.read_text(encoding="utf-8")
    )

    development = EvaluationDataset.model_validate_json(
        development_path.read_text(
            encoding="utf-8"
        )
    )

    assert dataset.dataset_version == "2.0.0"

    assert dataset.split == "test"

    assert dataset.synthetic_data is True

    assert len(dataset.scenarios) == 100

    assert len(development.scenarios) == 20

    identities = {
        identity(row)
        for row in dataset.scenarios
    }

    development_identities = {
        identity(row)
        for row in development.scenarios
    }

    assert len(identities) == 100

    assert not (
        identities & development_identities
    )

    distribution = Counter(
        row.category
        for row in dataset.scenarios
    )

    expected_distribution = {

        "inventory": 15,

        "stock_movements": 10,

        "discrepancies": 10,

        "order_status": 10,

        "delay_risk": 10,

        "sop_retrieval": 15,

        "multi_tool": 10,

        "conversation_context": 10,

        "ambiguous": 5,

        "unsupported": 5,
    }

    assert dict(distribution) == expected_distribution

    fact_count = sum(

        len(row.expected_facts)

        for row in dataset.scenarios
    )

    assert fact_count == 491

    for scenario in dataset.scenarios:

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

    references = [

        "agent_reference_data.json",

        "agent_reference_supplement.json",

        "agent_inventory_availability_references.json",

        "agent_ml_score_references.json",
    ]

    reference_hashes = {

        filename: sha(DATA / filename)

        for filename in references
    }

    model_path = (
        MODEL_DIR / "delay_model_candidate.joblib"
    )

    model_hash = sha(model_path)

    ml_reference = json.loads(

        (
            DATA / "agent_ml_score_references.json"
        ).read_text(encoding="utf-8")
    )

    assert (
        ml_reference["model_artifact_sha256"]
        == model_hash
    )

    manifest = {

        "freeze_version": "1.0.0",

        "frozen_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "benchmark_version":
            dataset.dataset_version,

        "benchmark_sha256":
            candidate_hash,

        "original_candidate_sha256":
            original_hash,

        "development_sha256":
            development_hash,

        "source_sha256":
            source_fingerprint(),

        "git_commit":
            git_output("rev-parse", "HEAD"),

        "agent_version":
            AGENT_VERSION,

        "synthetic_data": True,

        "scenario_count": 100,

        "reference_fact_count": fact_count,

        "category_distribution":
            dict(distribution),

        "reference_sha256":
            reference_hashes,

        "model_artifact_sha256":
            model_hash,

        "llm_configuration": {

            "model": LLM_MODEL,

            "provider": LLM_PROVIDER,

            "temperature": LLM_TEMPERATURE,

            "context_window": LLM_CONTEXT_WINDOW,
        },

        "evaluation_targets": {

            "scenario_success": 0.90,

            "tool_required_selection_accuracy": 0.90,

            "positive_evidence_support_proxy": 0.90,

            "automated_correctness_proxy": 0.90,

            "p95_latency_ms_exclusive": 5000,
        },

        "evaluation_protocol": {

            "execution_mode": "live",

            "include_failed_requests": True,

            "include_cold_start_latency": True,

            "report_actual_execution_routes": True,

            "report_llm_invocation_attempts": True,

            "post_freeze_tuning": False,
        },

        "known_limitations": [

            "Synthetic warehouse dataset.",

            "Benchmark partly derived from reusable templates.",

            "SOP checks primarily measure document retrieval.",

            "Evidence support and correctness are automated proxies.",

            "ML reference scores are strongly imbalanced.",

            "Inventory references lack nonzero reservations.",

            "Temporal filtering coverage is limited.",

            "Multi-entity comparative investigations are limited.",
        ],
    }

    # Activate the validated benchmark.

    temporary = ACTIVE.with_suffix(".json.tmp")

    shutil.copyfile(
        CANDIDATE,
        temporary,
    )

    assert sha(temporary) == candidate_hash

    temporary.replace(ACTIVE)

    assert sha(ACTIVE) == candidate_hash

    # Persist the freeze manifest.

    MANIFEST.write_text(

        json.dumps(
            manifest,
            indent=2,
            ensure_ascii=False,
        ),

        encoding="utf-8",
    )

    print("\n========== FINAL BENCHMARK FREEZE ==========")

    print("Scenarios:", len(dataset.scenarios))

    print("Independent facts:", fact_count)

    print("Benchmark version:", dataset.dataset_version)

    print("Benchmark SHA256:", sha(ACTIVE))

    print("Development dataset unchanged: True")

    print("Original candidate preserved: True")

    print("ML artifact integrity: VERIFIED")

    print("Application source SHA256:",
          manifest["source_sha256"])

    print("Manifest:", MANIFEST)

    print("\nFINAL BENCHMARK FROZEN SUCCESSFULLY")


if __name__ == "__main__":

    main()
