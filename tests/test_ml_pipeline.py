import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from pydantic import ValidationError

from backend.app.ml.config import (
    FEATURE_COLUMNS,
    MODEL_DIR,
    REPORT_DIR,
    TRAIN_END,
    VALIDATION_END,
    TEST_END,
)

from backend.app.ml.dataset import (
    load_dataset,
    validate_dataset,
    get_features_and_target,
)

from backend.app.ml.preprocessing import (
    create_temporal_split,
    validate_temporal_split,
    get_sample_weights,
    build_preprocessor,
)

from backend.app.ml.predict import (
    DelayPredictionEngine,
    get_prediction_engine,
)

from backend.app.tools.risk import (
    order_delay_risk_prediction,
)


# --------------------------------------------------
# Shared fixtures
# --------------------------------------------------

@pytest.fixture(scope="module")
def dataset():

    return load_dataset()


@pytest.fixture(scope="module")
def splits(dataset):

    return create_temporal_split(dataset)


@pytest.fixture(scope="module")
def engine():

    return get_prediction_engine()


@pytest.fixture
def valid_features(splits):

    row = splits.test.iloc[0]

    return {
        column: row[column]
        for column in FEATURE_COLUMNS
    }


# --------------------------------------------------
# Dataset verification
# --------------------------------------------------

class TestMLDataset:

    def test_dataset_dimensions(self, dataset):

        assert len(dataset) == 16734

        assert dataset["call_off_id"].nunique() == 5951

    def test_all_integrity_checks(self, dataset):

        checks = validate_dataset(dataset)

        assert len(checks) == 21

        assert all(checks.values())

    def test_order_labels(self, dataset):

        orders = dataset.drop_duplicates(
            "call_off_id"
        )

        assert orders["is_delayed"].value_counts().to_dict() == {
            0: 451,
            1: 5500,
        }

    def test_snapshot_labels(self, dataset):

        assert dataset["is_delayed"].value_counts().to_dict() == {
            0: 565,
            1: 16169,
        }

    def test_feature_allowlist(self, dataset):

        X, y = get_features_and_target(dataset)

        assert list(X.columns) == FEATURE_COLUMNS

        assert X.shape == (16734, 13)

        assert y.name == "is_delayed"

        assert "is_delayed" not in X.columns

        assert "call_off_id" not in X.columns

    def test_invalid_snapshot_rejected(self, dataset):

        modified = dataset.copy()

        index = modified.index[0]

        modified.loc[index, "snapshot_at"] = (
            modified.loc[index, "deadline_at"]
        )

        with pytest.raises(ValueError):

            validate_dataset(modified)

    def test_duplicate_snapshot_rejected(self, dataset):

        modified = pd.concat([
            dataset,
            dataset.iloc[[0]],
        ])

        with pytest.raises(ValueError):

            validate_dataset(modified)

    def test_missing_feature_rejected(self, dataset):

        modified = dataset.drop(
            columns=["allocation_ratio"]
        )

        with pytest.raises(ValueError):

            validate_dataset(modified)

    def test_invalid_ratio_rejected(self, dataset):

        modified = dataset.copy()

        modified.loc[
            modified.index[0],
            "stock_coverage_ratio"
        ] = 1.5

        with pytest.raises(ValueError):

            validate_dataset(modified)


# --------------------------------------------------
# Temporal separation
# --------------------------------------------------

class TestTemporalSplit:

    def test_all_temporal_checks(self, dataset, splits):

        checks = validate_temporal_split(
            splits,
            original=dataset,
        )

        assert len(checks) == 17

        assert all(checks.values())

    def test_partition_sizes(self, splits):

        assert len(splits.train) == 11204
        assert len(splits.validation) == 2539
        assert len(splits.test) == 2579
        assert len(splits.excluded) == 412

    def test_order_partition_sizes(self, splits):

        assert splits.train["call_off_id"].nunique() == 3957
        assert splits.validation["call_off_id"].nunique() == 918
        assert splits.test["call_off_id"].nunique() == 931

    def test_no_order_overlap(self, splits):

        train = set(splits.train["call_off_id"])
        validation = set(splits.validation["call_off_id"])
        test = set(splits.test["call_off_id"])

        assert train.isdisjoint(validation)
        assert train.isdisjoint(test)
        assert validation.isdisjoint(test)

    def test_label_observation_boundaries(self, splits):

        assert splits.train["deadline_at"].max() < TRAIN_END

        assert (
            splits.validation["deadline_at"].max()
            < VALIDATION_END
        )

        assert splits.test["deadline_at"].max() < TEST_END

    def test_boundary_exclusions(self, splits):

        assert (
            splits.excluded["call_off_id"].nunique()
            == 145
        )

    @pytest.mark.parametrize(
        "partition",
        ["train", "validation", "test"],
    )
    def test_equal_order_weights(self, splits, partition):

        df = getattr(splits, partition)

        weights = get_sample_weights(df)

        totals = weights.groupby(
            df["call_off_id"]
        ).sum()

        assert np.allclose(totals, 1.0)

        assert np.isclose(
            weights.sum(),
            df["call_off_id"].nunique(),
        )

    def test_preprocessing(self, splits):

        X_train, _ = get_features_and_target(
            splits.train
        )

        X_test, _ = get_features_and_target(
            splits.test
        )

        pipeline = build_preprocessor()

        train = pipeline.fit_transform(X_train)

        test = pipeline.transform(X_test)

        assert train.shape == (11204, 15)

        assert test.shape == (2579, 15)

        assert np.isfinite(train).all()

        assert np.isfinite(test).all()


# --------------------------------------------------
# Model artifact and prediction validation
# --------------------------------------------------

class TestPredictionEngine:

    def test_model_cache(self, engine):

        assert get_prediction_engine() is engine

    def test_artifact_integrity(self, engine):

        path = MODEL_DIR / "delay_model_candidate.joblib"

        digest = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        assert digest == engine.artifact_hash

    def test_locked_threshold(self, engine):

        assert engine.threshold == 0.67

    def test_valid_prediction(self, engine, valid_features):

        result = engine.predict(valid_features)

        probability = result["delay_probability"]

        assert 0 <= probability <= 1

        assert result["predicted_class"] in (0, 1)

        assert result["model_version"] == "1.0.0"

    def test_deterministic_prediction(
        self, engine, valid_features
    ):

        first = engine.predict(valid_features)

        second = engine.predict(valid_features)

        assert (
            first["delay_probability"]
            == second["delay_probability"]
        )

    def test_missing_feature(self, valid_features):

        valid_features.pop("priority")

        with pytest.raises(ValueError):

            DelayPredictionEngine.validate_features(
                valid_features
            )

    def test_unexpected_feature(self, valid_features):

        valid_features["is_delayed"] = 1

        with pytest.raises(ValueError):

            DelayPredictionEngine.validate_features(
                valid_features
            )

    @pytest.mark.parametrize(
        "column,value",
        [
            ("priority", "INVALID"),
            ("allocation_ratio", 1.1),
            ("stock_coverage_ratio", -0.1),
            ("hours_until_deadline", 0),
            ("active_line_count", 0),
            ("active_line_count", 1.5),
            ("allocation_ratio", float("nan")),
            ("allocation_ratio", float("inf")),
            ("allocation_ratio", True),
            ("pending_picking_tasks", -1),
        ],
    )
    def test_invalid_features(
        self, valid_features, column, value
    ):

        valid_features[column] = value

        with pytest.raises(ValueError):

            DelayPredictionEngine.validate_features(
                valid_features
            )

    @pytest.mark.parametrize(
        "probability,expected",
        [
            (0.0, "LOW"),
            (0.2999, "LOW"),
            (0.30, "MEDIUM"),
            (0.6699, "MEDIUM"),
            (0.67, "HIGH"),
            (0.8999, "HIGH"),
            (0.90, "CRITICAL"),
            (1.0, "CRITICAL"),
        ],
    )
    def test_risk_boundaries(self, probability, expected):

        assert (
            DelayPredictionEngine.classify_risk(
                probability
            )
            == expected
        )

    def test_evaluation_targets(self):

        report = json.loads(
            (REPORT_DIR / "final_test_metrics.json")
            .read_text(encoding="utf-8")
        )

        metrics = report["metrics"]["gradient_boosting"]

        assert report["test_evaluated"]

        assert report["dataset_is_synthetic"]

        assert metrics["average_precision_delay"] >= 0.80

        assert metrics["recall_delay"] >= 0.75


# --------------------------------------------------
# Risk tool integration
# --------------------------------------------------

class TestRiskTool:

    def test_known_high_risk_order(self):

        result = order_delay_risk_prediction(
            "SYN-CO-00000001"
        )

        assert result["status"] == "success"

        assert (
            result["prediction"]["risk_level"]
            == "CRITICAL"
        )

    def test_held_out_on_time_order(self):

        result = order_delay_risk_prediction(
            "SYN-CO-00005027",
            "2026-10-01T12:26:35Z",
        )

        assert result["status"] == "success"

        assert result["prediction"]["predicted_class"] == 0

    def test_held_out_delayed_order(self):

        result = order_delay_risk_prediction(
            "SYN-CO-00005021",
            "2026-10-01T07:02:27Z",
        )

        assert result["status"] == "success"

        assert result["prediction"]["predicted_class"] == 1

    def test_nonexistent_order(self):

        result = order_delay_risk_prediction(
            "INVALID-ORDER-999"
        )

        assert result["status"] == "no_results"

    def test_order_not_yet_created(self):

        result = order_delay_risk_prediction(
            "SYN-CO-00000001",
            "2025-12-01T00:00:00Z",
        )

        assert result["status"] == "no_results"

    def test_snapshot_not_yet_available(self):

        result = order_delay_risk_prediction(
            "SYN-CO-00000001",
            "2025-12-01T06:30:00Z",
        )

        assert result["status"] == "no_snapshot_available"

    def test_outside_dataset_period(self):

        result = order_delay_risk_prediction(
            "SYN-CO-00000001",
            "2026-12-02T00:00:00Z",
        )

        assert result["status"] == "outside_dataset_period"

    def test_no_future_snapshot(self):

        result = order_delay_risk_prediction(
            "SYN-CO-00005027",
            "2026-10-01T12:26:35Z",
        )

        snapshot = pd.Timestamp(
            result["snapshot"]["snapshot_at"]
        )

        requested = pd.Timestamp(
            result["requested_as_of"]
        )

        deadline = pd.Timestamp(
            result["snapshot"]["deadline_at"]
        )

        assert snapshot <= requested

        assert snapshot < deadline

    def test_historical_assessment_type(self):

        result = order_delay_risk_prediction(
            "SYN-CO-00000001"
        )

        assert (
            result["assessment_type"]
            == "RETROSPECTIVE_HISTORICAL_ESTIMATE"
        )

    def test_evidence_traceability(self):

        result = order_delay_risk_prediction(
            "SYN-CO-00000001"
        )

        assert (
            result["evidence"]["feature_snapshot_id"]
            == result["snapshot"]["feature_snapshot_id"]
        )

        assert (
            result["evidence"]["call_off_id"]
            == result["order"]["call_off_id"]
        )

    def test_json_serialisation(self):

        result = order_delay_risk_prediction(
            "SYN-CO-00000001"
        )

        json.dumps(result)

    def test_blank_reference_rejected(self):

        with pytest.raises(ValidationError):

            order_delay_risk_prediction("   ")

    def test_naive_timestamp_rejected(self):

        with pytest.raises(ValidationError):

            order_delay_risk_prediction(
                "SYN-CO-00000001",
                "2026-10-01T12:00:00",
            )