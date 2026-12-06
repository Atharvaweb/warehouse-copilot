import hashlib
import json
import math

from pathlib import Path
from datetime import datetime, timezone

import joblib
import pandas as pd
import sklearn

from threadpoolctl import threadpool_limits

from backend.app.ml.config import (
    MODEL_DIR,
    REPORT_DIR,
    FEATURE_COLUMNS,
    FEATURE_VERSION,
    COUNT_FEATURES,
)


ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data" / "evaluation"

REFERENCE_PATH = (
    DATA_DIR / "agent_reference_data.json"
)

OUTPUT_PATH = (
    DATA_DIR / "agent_ml_score_references.json"
)


def classify_risk(score):

    if score >= 0.90:
        return "CRITICAL"

    if score >= 0.67:
        return "HIGH"

    if score >= 0.30:
        return "MEDIUM"

    return "LOW"


def main():

    model_path = (
        MODEL_DIR / "delay_model_candidate.joblib"
    )

    report_path = (
        REPORT_DIR / "final_test_metrics.json"
    )

    report = json.loads(
        report_path.read_text(encoding="utf-8")
    )

    artifact_hash = hashlib.sha256(
        model_path.read_bytes()
    ).hexdigest()

    assert artifact_hash == report["artifact_sha256"]

    assert report["sklearn_version"] == sklearn.__version__

    assert report["test_evaluated"] is True

    bundle = joblib.load(model_path)

    assert bundle["feature_columns"] == FEATURE_COLUMNS

    assert bundle["feature_version"] == FEATURE_VERSION

    model = bundle["model"]

    calibrator = bundle["calibrator"]

    threshold = float(
        bundle["decision_threshold"]
    )

    assert 0 <= threshold <= 1

    reference = json.loads(
        REFERENCE_PATH.read_text(
            encoding="utf-8"
        )
    )

    results = []

    print("\n========== INDEPENDENT ML REFERENCES ==========")

    print("Model:", bundle["model_name"])

    print("Model version:", bundle["model_version"])

    print("Artifact SHA256:", artifact_hash)

    print("Decision threshold:", threshold)

    print(
        "Calibration:",
        bundle["calibration_method"],
    )

    for row in reference["prediction_snapshots"]:

        features = {}

        for column in FEATURE_COLUMNS:

            value = row[column]

            if column == "priority":

                features[column] = value

            elif column in COUNT_FEATURES:

                number = float(value)

                assert number.is_integer()

                features[column] = int(number)

            else:

                features[column] = float(value)

        X = pd.DataFrame(
            [features],
            columns=FEATURE_COLUMNS,
        )

        with threadpool_limits(limits=2):

            probabilities = model.predict_proba(
                X
            )[:, 1]

        if calibrator is not None:

            probabilities = calibrator.predict(
                probabilities
            )

        score = float(probabilities[0])

        assert math.isfinite(score)

        assert 0 <= score <= 1

        predicted_class = int(
            score >= threshold
        )

        result = {

            "call_off_number":
                row["call_off_number"],

            "snapshot_id":
                row["snapshot_id"],

            "snapshot_at":
                row["snapshot_at"],

            "delay_probability":
                round(score, 8),

            "decision_threshold":
                threshold,

            "predicted_class":
                predicted_class,

            "prediction":
                "DELAY_RISK"
                if predicted_class
                else "LIKELY_ON_TIME",

            "risk_level":
                classify_risk(score),

            "model_artifact_sha256":
                artifact_hash,

            "model_version":
                bundle["model_version"],

            "feature_version":
                bundle["feature_version"],

            "calibration_method":
                bundle["calibration_method"],
        }

        results.append(result)

        print(
            result["call_off_number"],
            "| score:",
            result["delay_probability"],
            "| risk:",
            result["risk_level"],
        )

    assert len(results) == 20

    assert len({
        row["call_off_number"]
        for row in results
    }) == 20

    payload = {

        "reference_version": "1.0.0",

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "synthetic_data": True,

        "reference_method":
            "Direct inference using frozen model "
            "artifact and independent SQL snapshots",

        "source_reference_sha256":
            hashlib.sha256(
                REFERENCE_PATH.read_bytes()
            ).hexdigest(),

        "model_artifact_sha256":
            artifact_hash,

        "predictions": results,
    }

    OUTPUT_PATH.write_text(

        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
        ),

        encoding="utf-8",
    )

    print("\n========== ML REFERENCE SUMMARY ==========")

    print("Independent predictions:", len(results))

    print("Model artifact integrity: VERIFIED")

    print("Feature schema integrity: VERIFIED")

    print("Output:", OUTPUT_PATH)

    print(
        "Reference SHA256:",
        hashlib.sha256(
            OUTPUT_PATH.read_bytes()
        ).hexdigest(),
    )

    print("\nML SCORE REFERENCE EXTRACTION COMPLETED")


if __name__ == "__main__":

    main()
