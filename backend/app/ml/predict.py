import hashlib
import json
import math

from functools import lru_cache
from time import perf_counter

import joblib
import pandas as pd
import sklearn

from threadpoolctl import threadpool_limits

from backend.app.ml.config import (
    MODEL_DIR,
    REPORT_DIR,
    FEATURE_COLUMNS,
    FEATURE_VERSION,
    RATIO_FEATURES,
    COUNT_FEATURES,
    VALID_PRIORITIES,
)


class DelayPredictionEngine:

    def __init__(self):

        model_path = (
            MODEL_DIR / "delay_model_candidate.joblib"
        )

        report_path = (
            REPORT_DIR / "final_test_metrics.json"
        )

        report = json.loads(
            report_path.read_text(
                encoding="utf-8"
            )
        )

        self.artifact_hash = hashlib.sha256(
            model_path.read_bytes()
        ).hexdigest()

        if (
            self.artifact_hash
            != report["artifact_sha256"]
        ):

            raise RuntimeError(
                "Model artifact integrity check failed"
            )

        if (
            report["sklearn_version"]
            != sklearn.__version__
        ):

            raise RuntimeError(
                "Incompatible scikit-learn version"
            )

        if not report.get("test_evaluated"):

            raise RuntimeError(
                "Model has not been evaluated"
            )

        self.bundle = joblib.load(model_path)

        if (
            self.bundle["feature_columns"]
            != FEATURE_COLUMNS
        ):

            raise RuntimeError(
                "Model feature schema mismatch"
            )

        if (
            self.bundle["feature_version"]
            != FEATURE_VERSION
        ):

            raise RuntimeError(
                "Incompatible feature version"
            )

        self.model = self.bundle["model"]

        self.calibrator = self.bundle["calibrator"]

        self.threshold = float(
            self.bundle["decision_threshold"]
        )

        if not 0 <= self.threshold <= 1:

            raise RuntimeError(
                "Invalid model decision threshold"
            )

    @staticmethod
    def classify_risk(probability):

        if probability >= 0.90:
            return "CRITICAL"

        if probability >= 0.67:
            return "HIGH"

        if probability >= 0.30:
            return "MEDIUM"

        return "LOW"

    @staticmethod
    def validate_features(features):

        expected = set(FEATURE_COLUMNS)

        supplied = set(features)

        if expected != supplied:

            raise ValueError(
                f"Feature schema mismatch. "
                f"Missing: {expected - supplied}. "
                f"Unexpected: {supplied - expected}"
            )

        if (
            features["priority"]
            not in VALID_PRIORITIES
        ):

            raise ValueError(
                "Invalid order priority"
            )

        validated = {
            "priority": features["priority"]
        }

        for column in FEATURE_COLUMNS:

            if column == "priority":
                continue

            if isinstance(features[column], bool):

                raise ValueError(
                    f"Invalid numeric feature: {column}"
                )

            value = float(features[column])

            if not math.isfinite(value):

                raise ValueError(
                    f"Non-finite feature: {column}"
                )

            if value < 0:

                raise ValueError(
                    f"Negative feature: {column}"
                )

            if column in RATIO_FEATURES:

                if not 0 <= value <= 1:

                    raise ValueError(
                        f"Invalid ratio: {column}"
                    )

            if column in COUNT_FEATURES:

                if not value.is_integer():

                    raise ValueError(
                        f"Invalid count: {column}"
                    )

                value = int(value)

            validated[column] = value

        if validated["hours_until_deadline"] <= 0:

            raise ValueError(
                "Prediction requires a future deadline"
            )

        if validated["active_line_count"] <= 0:

            raise ValueError(
                "Order must contain active lines"
            )

        if not (
            validated["acceptance_ratio"]
            <= validated["dispatch_ratio"]
            <= validated["picking_ratio"]
            <= validated["allocation_ratio"]
        ):

            raise ValueError(
                "Inconsistent fulfilment progress"
            )

        if (
            validated["quality_hold_line_count"]
            > validated["active_line_count"]
        ):

            raise ValueError(
                "Invalid quality hold line count"
            )

        pending = validated["pending_picking_tasks"]

        if (
            validated["blocked_picking_tasks"] > pending
            or validated["overdue_picking_tasks"] > pending
            or pending > validated["warehouse_task_backlog"]
        ):

            raise ValueError(
                "Inconsistent picking workload"
            )

        return validated

    def predict(self, features):

        started = perf_counter()

        validated = self.validate_features(
            features
        )

        X = pd.DataFrame(
            [validated],
            columns=FEATURE_COLUMNS,
        )

        with threadpool_limits(limits=2):

            probabilities = (
                self.model.predict_proba(X)[:, 1]
            )

        if self.calibrator is not None:

            probabilities = (
                self.calibrator.predict(
                    probabilities
                )
            )

        probability = float(probabilities[0])

        if (
            not math.isfinite(probability)
            or not 0 <= probability <= 1
        ):

            raise RuntimeError(
                "Invalid model prediction"
            )

        predicted_class = int(
            probability >= self.threshold
        )

        return {

            "delay_probability":
                round(probability, 8),

            "decision_threshold":
                self.threshold,

            "predicted_class":
                predicted_class,

            "prediction":
                "DELAY_RISK"
                if predicted_class
                else "LIKELY_ON_TIME",

            "risk_level":
                self.classify_risk(probability),

            "model_name":
                self.bundle["model_name"],

            "model_version":
                self.bundle["model_version"],

            "feature_version":
                self.bundle["feature_version"],

            "model_artifact_sha256":
                self.artifact_hash,

            "inference_latency_ms":
                round(
                    (perf_counter() - started) * 1000,
                    3,
                ),

            "dataset_is_synthetic": True,

            "calibration_method":
                self.bundle["calibration_method"],
        }


@lru_cache(maxsize=1)
def get_prediction_engine():

    return DelayPredictionEngine()