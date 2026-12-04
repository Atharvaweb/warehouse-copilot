import json

from datetime import datetime, timezone

import joblib
import numpy as np

from threadpoolctl import threadpool_limits

from backend.app.ml.config import (
    MODEL_DIR,
    REPORT_DIR,
    FEATURE_COLUMNS,
    FEATURE_VERSION,
    MODEL_VERSION,
    ensure_artifact_directories,
)

from backend.app.ml.dataset import (
    load_dataset,
    get_features_and_target,
)

from backend.app.ml.preprocessing import (
    create_temporal_split,
    get_sample_weights,
)

from backend.app.ml.train import (
    build_candidate_models,
    optimise_threshold,
)

from backend.app.ml.calibration import (
    SigmoidCalibrator,
)


def main():

    ensure_artifact_directories()

    df = load_dataset()

    splits = create_temporal_split(df)

    boundary = datetime(
        2026, 9, 1,
        tzinfo=timezone.utc,
    )

    validation = splits.validation

    calibration_data = validation.loc[
        validation["requested_at"].lt(boundary)
        & validation["deadline_at"].lt(boundary)
    ].copy()

    selection_data = validation.loc[
        validation["requested_at"].ge(boundary)
    ].copy()

    calibration_orders = set(
        calibration_data["call_off_id"]
    )

    selection_orders = set(
        selection_data["call_off_id"]
    )

    assert calibration_orders.isdisjoint(
        selection_orders
    )

    assert calibration_data[
        "is_delayed"
    ].nunique() == 2

    assert selection_data[
        "is_delayed"
    ].nunique() == 2

    excluded = (
        len(validation)
        - len(calibration_data)
        - len(selection_data)
    )

    print("\n========== CALIBRATION SPLIT ==========")

    print(
        "Calibration snapshots:",
        len(calibration_data),
    )

    print(
        "Calibration orders:",
        len(calibration_orders),
    )

    print(
        "Selection snapshots:",
        len(selection_data),
    )

    print(
        "Selection orders:",
        len(selection_orders),
    )

    print("Boundary exclusions:", excluded)

    X_train, y_train = get_features_and_target(
        splits.train
    )

    X_cal, y_cal = get_features_and_target(
        calibration_data
    )

    X_selection, y_selection = (
        get_features_and_target(selection_data)
    )

    train_weights = get_sample_weights(
        splits.train
    )

    cal_weights = get_sample_weights(
        calibration_data
    )

    selection_weights = get_sample_weights(
        selection_data
    )

    model = build_candidate_models()[
        "gradient_boosting"
    ]

    with threadpool_limits(limits=2):

        model.fit(
            X_train,
            y_train,
            classifier__sample_weight=train_weights,
        )

        calibration_probabilities = (
            model.predict_proba(X_cal)[:, 1]
        )

        raw_probabilities = (
            model.predict_proba(X_selection)[:, 1]
        )

    calibrator = SigmoidCalibrator()

    calibrator.fit(
        calibration_probabilities,
        y_cal,
        sample_weight=cal_weights,
    )

    calibrated_probabilities = (
        calibrator.predict(raw_probabilities)
    )

    candidates = {
        "uncalibrated": raw_probabilities,
        "sigmoid_calibrated": calibrated_probabilities,
    }

    reports = {}

    for name, probabilities in candidates.items():

        metrics = optimise_threshold(
            y_selection,
            probabilities,
            selection_weights,
        )

        reports[name] = metrics

        print("\n" + "=" * 55)
        print("METHOD:", name)

        for metric in [
            "threshold",
            "brier_score",
            "log_loss",
            "roc_auc",
            "average_precision_delay",
            "average_precision_on_time",
            "balanced_accuracy",
            "recall_delay",
            "recall_on_time",
            "macro_f1",
        ]:

            print(
                metric,
                round(metrics[metric], 6),
            )

    raw = reports["uncalibrated"]

    calibrated = reports["sigmoid_calibrated"]

    # Prefer calibration only when probability
    # quality improves without materially harming
    # classification performance.

    use_calibration = (

        calibrated["brier_score"]
        < raw["brier_score"]

        and calibrated["log_loss"]
        < raw["log_loss"]

        and calibrated["balanced_accuracy"]
        >= raw["balanced_accuracy"] - 0.01
    )

    selected_method = (

        "sigmoid_calibrated"

        if use_calibration

        else "uncalibrated"
    )

    selected_metrics = reports[selected_method]

    threshold = selected_metrics["threshold"]

    print("\n========== SELECTION ==========")

    print("Selected method:", selected_method)

    print("Decision threshold:", threshold)

    print(
        "Brier score:",
        selected_metrics["brier_score"],
    )

    print(
        "Calibration coefficient:",
        calibrator.model.coef_[0, 0],
    )

    print(
        "Calibration intercept:",
        calibrator.model.intercept_[0],
    )

    bundle = {

        "model": model,

        "calibrator": (
            calibrator if use_calibration else None
        ),

        "model_name":
            "gradient_boosting_order_weighted",

        "model_version": MODEL_VERSION,

        "feature_version": FEATURE_VERSION,

        "feature_columns": FEATURE_COLUMNS,

        "calibration_method": selected_method,

        "decision_threshold": float(threshold),
    }

    model_path = (

        MODEL_DIR / "delay_model_candidate.joblib"
    )

    joblib.dump(
        bundle,
        model_path,
        compress=3,
    )

    # Verify model persistence and reproducibility.

    restored = joblib.load(model_path)

    with threadpool_limits(limits=2):

        restored_probabilities = (
            restored["model"].predict_proba(
                X_selection
            )[:, 1]
        )

    if restored["calibrator"] is not None:

        restored_probabilities = (
            restored["calibrator"].predict(
                restored_probabilities
            )
        )

    assert np.allclose(
        restored_probabilities,
        candidates[selected_method],
        rtol=0,
        atol=1e-12,
    )

    print("Model persistence check: PASSED")

    report = {

        "calibration_orders":
            len(calibration_orders),

        "selection_orders":
            len(selection_orders),

        "excluded_snapshots": excluded,

        "selected_method": selected_method,

        "decision_threshold": float(threshold),

        "candidate_metrics": reports,

        "test_evaluated": False,
    }

    report_path = (
        REPORT_DIR / "calibration_metrics.json"
    )

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print("\nModel artifact:", model_path)

    print("Calibration report:", report_path)

    print(
        "\nCALIBRATION EXPERIMENT COMPLETED"
    )


if __name__ == "__main__":
    main()