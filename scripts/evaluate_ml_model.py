import hashlib
import json

from time import perf_counter

import joblib
import numpy as np
import pandas as pd
import sklearn

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from sklearn.metrics import (
    PrecisionRecallDisplay,
    RocCurveDisplay,
    ConfusionMatrixDisplay,
    confusion_matrix,
)

from threadpoolctl import threadpool_limits

from backend.app.ml.config import (
    MODEL_DIR,
    REPORT_DIR,
    PLOT_DIR,
    FEATURE_COLUMNS,
    FEATURE_VERSION,
    TARGET_AVERAGE_PRECISION,
    TARGET_DELAY_RECALL,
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

from backend.app.ml.evaluation import (
    evaluate_predictions,
)


def predict_probabilities(bundle, X):

    with threadpool_limits(limits=2):

        probabilities = (
            bundle["model"].predict_proba(X)[:, 1]
        )

    if bundle["calibrator"] is not None:

        probabilities = (
            bundle["calibrator"].predict(probabilities)
        )

    return probabilities


def evaluate_horizons(test, threshold):

    scenarios = {

        "More than 72 hours":
            test["hours_until_deadline"] > 72,

        "24 to 72 hours": (
            (test["hours_until_deadline"] > 24)
            & (test["hours_until_deadline"] <= 72)
        ),

        "6 to 24 hours": (
            (test["hours_until_deadline"] > 6)
            & (test["hours_until_deadline"] <= 24)
        ),

        "Within 6 hours":
            test["hours_until_deadline"] <= 6,
    }

    subsets = {
        name: test.loc[mask].copy()
        for name, mask in scenarios.items()
    }

    subsets["First snapshot per order"] = (
        test.sort_values("snapshot_at")
        .drop_duplicates("call_off_id", keep="first")
    )

    results = []

    for name, subset in subsets.items():

        if subset["is_delayed"].nunique() < 2:

            print(name, "- insufficient class diversity")

            continue

        metrics = evaluate_predictions(
            y_true=subset["is_delayed"],
            probabilities=subset["probability"],
            threshold=threshold,
            sample_weight=get_sample_weights(subset),
        )

        results.append({

            "scenario": name,

            "snapshots": len(subset),

            "orders": subset["call_off_id"].nunique(),

            "delay_AP":
                metrics["average_precision_delay"],

            "on_time_AP":
                metrics["average_precision_on_time"],

            "ROC_AUC":
                metrics["roc_auc"],

            "balanced_accuracy":
                metrics["balanced_accuracy"],

            "delay_recall":
                metrics["recall_delay"],

            "on_time_recall":
                metrics["recall_on_time"],
        })

    return results


def save_plots(y, probabilities, weights, threshold):

    # Precision-recall curve

    fig, ax = plt.subplots(figsize=(8, 6))

    PrecisionRecallDisplay.from_predictions(
        y,
        probabilities,
        sample_weight=weights,
        name="Gradient boosting",
        ax=ax,
    )

    ax.axhline(
        np.average(y, weights=weights),
        linestyle="--",
        color="grey",
        label="Class prevalence baseline",
    )

    ax.set_title("Held-out Delay Precision-Recall Curve")
    ax.legend()
    fig.tight_layout()

    fig.savefig(
        PLOT_DIR / "test_precision_recall.png",
        dpi=200,
    )

    plt.close(fig)

    # ROC curve

    fig, ax = plt.subplots(figsize=(8, 6))

    RocCurveDisplay.from_predictions(
        y,
        probabilities,
        sample_weight=weights,
        name="Gradient boosting",
        ax=ax,
    )

    ax.plot(
        [0, 1],
        [0, 1],
        linestyle="--",
        color="grey",
    )

    ax.set_title("Held-out ROC Curve")
    fig.tight_layout()

    fig.savefig(
        PLOT_DIR / "test_roc_curve.png",
        dpi=200,
    )

    plt.close(fig)

    # Confusion matrix

    predictions = (
        probabilities >= threshold
    ).astype(int)

    matrix = confusion_matrix(
        y,
        predictions,
        labels=[0, 1],
    )

    fig, ax = plt.subplots(figsize=(7, 6))

    ConfusionMatrixDisplay(
        confusion_matrix=matrix,
        display_labels=["On time", "Delayed"],
    ).plot(
        ax=ax,
        cmap="Blues",
        values_format="d",
    )

    ax.set_title("Held-out Snapshot Confusion Matrix")
    fig.tight_layout()

    fig.savefig(
        PLOT_DIR / "test_confusion_matrix.png",
        dpi=200,
    )

    plt.close(fig)


def main():

    started = perf_counter()

    ensure_artifact_directories()

    model_path = (
        MODEL_DIR / "delay_model_candidate.joblib"
    )

    artifact_hash = hashlib.sha256(
        model_path.read_bytes()
    ).hexdigest()

    bundle = joblib.load(model_path)

    assert bundle["feature_columns"] == FEATURE_COLUMNS
    assert bundle["feature_version"] == FEATURE_VERSION

    threshold = bundle["decision_threshold"]

    assert np.isclose(threshold, 0.67)

    df = load_dataset()

    splits = create_temporal_split(df)

    test = splits.test.copy()

    X_test, y_test = get_features_and_target(test)

    weights = get_sample_weights(test)

    # --------------------------------------------
    # Locked model evaluation
    # --------------------------------------------

    inference_started = perf_counter()

    probabilities = predict_probabilities(
        bundle,
        X_test,
    )

    inference_ms = (
        perf_counter() - inference_started
    ) * 1000

    test["probability"] = probabilities

    model_metrics = evaluate_predictions(
        y_true=y_test,
        probabilities=probabilities,
        threshold=threshold,
        sample_weight=weights,
    )

    # --------------------------------------------
    # Training-prior baseline
    # --------------------------------------------

    training_prior = float(
        np.average(
            splits.train["is_delayed"],
            weights=get_sample_weights(splits.train),
        )
    )

    baseline_probabilities = np.full(
        len(test),
        training_prior,
    )

    baseline_metrics = evaluate_predictions(
        y_true=y_test,
        probabilities=baseline_probabilities,
        threshold=0.5,
        sample_weight=weights,
    )

    # --------------------------------------------
    # Operational heuristic baseline
    # Threshold selected previously on validation.
    # --------------------------------------------

    heuristic_scores = (
        1 - test["allocation_ratio"]
    )

    heuristic_metrics = evaluate_predictions(
        y_true=y_test,
        probabilities=heuristic_scores,
        threshold=0.03,
        sample_weight=weights,
    )

    # --------------------------------------------
    # Model comparison
    # --------------------------------------------

    reports = {

        "dummy_prior": baseline_metrics,

        "allocation_heuristic": heuristic_metrics,

        "gradient_boosting": model_metrics,
    }

    comparison = []

    for name, metrics in reports.items():

        comparison.append({

            "model": name,

            "delay_AP":
                metrics["average_precision_delay"],

            "on_time_AP":
                metrics["average_precision_on_time"],

            "ROC_AUC":
                metrics["roc_auc"],

            "balanced_accuracy":
                metrics["balanced_accuracy"],

            "delay_recall":
                metrics["recall_delay"],

            "on_time_recall":
                metrics["recall_on_time"],

            "macro_F1":
                metrics["macro_f1"],

            "Brier":
                metrics["brier_score"],
        })

    comparison_df = pd.DataFrame(comparison)

    print("\n========== FINAL HELD-OUT RESULTS ==========")

    print("Test snapshots:", len(test))

    print("Test orders:", test["call_off_id"].nunique())

    print("Locked threshold:", threshold)

    print(
        comparison_df.round(4)
        .to_string(index=False)
    )

    print("\n========== CONFUSION MATRICES ==========")

    print(
        "Raw snapshot matrix:",
        model_metrics["raw_confusion_matrix"],
    )

    print(
        "Order-weighted matrix:",
        model_metrics["weighted_confusion_matrix"],
    )

    # --------------------------------------------
    # Prediction horizons
    # --------------------------------------------

    horizons = evaluate_horizons(test, threshold)

    print("\n========== HELD-OUT PREDICTION HORIZONS ==========")

    print(
        pd.DataFrame(horizons)
        .round(4)
        .to_string(index=False)
    )

    # --------------------------------------------
    # Original CV target verification
    # --------------------------------------------

    targets = {

        "delay_average_precision_target": bool(
            model_metrics["average_precision_delay"]
            >= TARGET_AVERAGE_PRECISION
        ),

        "delay_recall_target": bool(
            model_metrics["recall_delay"]
            >= TARGET_DELAY_RECALL
        ),

        "beats_dummy_balanced_accuracy": bool(
            model_metrics["balanced_accuracy"]
            > baseline_metrics["balanced_accuracy"]
        ),

        "beats_heuristic_balanced_accuracy": bool(
            model_metrics["balanced_accuracy"]
            > heuristic_metrics["balanced_accuracy"]
        ),

        "beats_heuristic_on_time_AP": bool(
            model_metrics["average_precision_on_time"]
            > heuristic_metrics["average_precision_on_time"]
        ),
    }

    print("\n========== PERFORMANCE TARGETS ==========")

    for name, passed in targets.items():

        print(
            name,
            "PASSED" if passed else "NOT MET",
        )

    # --------------------------------------------
    # Save evaluation reports
    # --------------------------------------------

    report = {

        "model_name": bundle["model_name"],

        "model_version": bundle["model_version"],

        "feature_version": bundle["feature_version"],

        "artifact_sha256": artifact_hash,

        "sklearn_version": sklearn.__version__,

        "decision_threshold": float(threshold),

        "calibration_method":
            bundle["calibration_method"],

        "test_orders": int(
            test["call_off_id"].nunique()
        ),

        "test_snapshots": len(test),

        "metrics": reports,

        "prediction_horizons": horizons,

        "targets": targets,

        "batch_inference_ms": inference_ms,

        "dataset_is_synthetic": True,

        "test_evaluated": True,
    }

    report_path = (
        REPORT_DIR / "final_test_metrics.json"
    )

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    comparison_df.to_csv(
        REPORT_DIR / "final_test_comparison.csv",
        index=False,
    )

    test[[
        "feature_snapshot_id",
        "call_off_id",
        "call_off_number",
        "snapshot_at",
        "deadline_at",
        "hours_until_deadline",
        "is_delayed",
        "probability",
    ]].assign(

        predicted_class=(
            probabilities >= threshold
        ).astype(int)

    ).to_csv(

        REPORT_DIR / "test_predictions.csv",

        index=False,
    )

    save_plots(
        y_test,
        probabilities,
        weights,
        threshold,
    )

    print("\n========== ARTIFACT VERIFICATION ==========")

    print("SHA-256:", artifact_hash)

    print(
        "Batch inference time:",
        round(inference_ms, 3),
        "ms",
    )

    print("Report:", report_path)

    print("Plots saved to:", PLOT_DIR)

    print(
        "Total runtime:",
        round(perf_counter() - started, 3),
        "seconds",
    )

    print("\nFINAL MODEL EVALUATION COMPLETED")


if __name__ == "__main__":

    main()