import hashlib

from pathlib import Path

from evaluation.agent.schemas import (
    EvaluationDataset,
)


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

DATA_DIR = (
    PROJECT_ROOT / "data" / "evaluation"
)

DATASET_FILES = {
    "development": "agent_development.json",
    "test": "agent_benchmark.json",
}

EXPECTED_COUNTS = {
    "development": 20,
    "test": 100,
}


def load_dataset(split: str):

    if split not in DATASET_FILES:

        raise ValueError(
            f"Unknown dataset split: {split}"
        )

    path = DATA_DIR / DATASET_FILES[split]

    raw = path.read_bytes()

    dataset = (
        EvaluationDataset.model_validate_json(raw)
    )

    if dataset.split != split:

        raise ValueError(
            "Dataset split mismatch."
        )

    expected_count = EXPECTED_COUNTS[split]

    if len(dataset.scenarios) != expected_count:

        raise ValueError(
            f"Expected {expected_count} scenarios, "
            f"found {len(dataset.scenarios)}."
        )

    fingerprint = hashlib.sha256(
        raw
    ).hexdigest()

    return dataset, fingerprint


def validate_split_independence():

    development, _ = load_dataset(
        "development"
    )

    test, _ = load_dataset("test")

    def identity(scenario):

        return (
            tuple(
                q.strip().casefold()
                for q in scenario.setup_queries
            ),
            scenario.query.strip().casefold(),
        )

    development_keys = {
        identity(s)
        for s in development.scenarios
    }

    test_keys = {
        identity(s)
        for s in test.scenarios
    }

    overlap = development_keys & test_keys

    if overlap:

        raise ValueError(
            f"Cross-split duplicate count: "
            f"{len(overlap)}"
        )

    return True