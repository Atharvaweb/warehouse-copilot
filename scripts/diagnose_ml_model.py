import json

import numpy as np
import pandas as pd

from sklearn.base import clone
from threadpoolctl import threadpool_limits

from backend.app.ml.config import REPORT_DIR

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

from backend.app.ml.evaluation import (
    evaluate_predictions,
)


def evaluate_subset(
    name,
    df,
    probabilities,
    threshold,
):

    if df.empty:
        return None

    if df["is_delayed"].nunique() < 2:

        print(
            name,
            "- Insufficient class diversity",
        )

        return None

    metrics = evaluate_predictions(
        y_true=df["is_delayed"],
        probabilities=probabilities,
        threshold=threshold,
        sample_weight=get_sample_weights(df),
    )

    return {
        "scenario": name,
        "snapshots": len(df),
        "orders": df["call_off_id"].nunique(),
        "delay_AP": metrics[
            "average_precision_delay"
        ],
        "on_time_AP": metrics[
            "average_precision_on_time"
        ],
        "ROC_AUC": metrics["roc_auc"],
        "balanced_accuracy": metrics[
            "balanced_accuracy"
        ],
        "delay_recall": metrics["recall_delay"],
        "on_time_recall": metrics["recall_on_time"],
        "Brier": metrics["brier_score"],
    }


def main():

    df = load_dataset()

    splits = create_temporal_split(df)

    train = splits.train
    validation = splits.validation.copy()

    X_train, y_train = get_features_and_target(
        train
    )

    X_val, y_val = get_features_and_target(
        validation
    )

    train_weights = get_sample_weights(train)

    val_weights = get_sample_weights(validation)

    model = build_candidate_models()[
        "gradient_boosting"
    ]

    with threadpool_limits(limits=2):

        model.fit(
            X_train,
            y_train,
            classifier__sample_weight=train_weights,
        )

        validation["probability"] = (
            model.predict_proba(X_val)[:, 1]
        )

    threshold = 0.67

    results = []

    # --------------------------------------------
    # Prediction horizon analysis
    # --------------------------------------------

    print("\n========== PREDICTION HORIZONS ==========")

    horizon_masks = {

        "All validation snapshots":
            np.ones(len(validation), dtype=bool),

        "More than 72 hours":
            validation["hours_until_deadline"] > 72,

        "24 to 72 hours":
            (
                validation["hours_until_deadline"] > 24
            ) & (
                validation["hours_until_deadline"] <= 72
            ),

        "6 to 24 hours":
            (
                validation["hours_until_deadline"] > 6
            ) & (
                validation["hours_until_deadline"] <= 24
            ),

        "Within 6 hours":
            validation["hours_until_deadline"] <= 6,
    }

    for name, mask in horizon_masks.items():

        subset = validation.loc[mask]

        result = evaluate_subset(
            name,
            subset,
            subset["probability"],
            threshold,
        )

        if result is not None:
            results.append(result)

    # --------------------------------------------
    # Earliest snapshot per order
    # --------------------------------------------

    first_snapshots = (

        validation.sort_values("snapshot_at")

        .drop_duplicates(
            subset="call_off_id",
            keep="first",
        )
    )

    result = evaluate_subset(
        "First snapshot per order",
        first_snapshots,
        first_snapshots["probability"],
        threshold,
    )

    if result is not None:
        results.append(result)

    print(
        pd.DataFrame(results)
        .round(4)
        .to_string(index=False)
    )

    # --------------------------------------------
    # Simple operational heuristic
    # --------------------------------------------

    print("\n========== HEURISTIC BASELINE ==========")

    heuristic_scores = (
        1 - validation["allocation_ratio"]
    )

    heuristic_metrics = optimise_threshold(
        y_val,
        heuristic_scores,
        val_weights,
    )

    for metric in [
        "threshold",
        "roc_auc",
        "average_precision_delay",
        "average_precision_on_time",
        "balanced_accuracy",
        "recall_delay",
        "recall_on_time",
    ]:

        print(
            metric,
            round(heuristic_metrics[metric], 4),
        )

    # --------------------------------------------
    # Feature ablation experiments
    # --------------------------------------------

    print("\n========== FEATURE ABLATION ==========")

    feature_groups = {

        "Without acceptance ratio": [
            "acceptance_ratio",
        ],

        "Without delivery progress": [
            "dispatch_ratio",
            "acceptance_ratio",
        ],

        "Without fulfilment progress": [
            "allocation_ratio",
            "picking_ratio",
            "dispatch_ratio",
            "acceptance_ratio",
        ],

        "Without progress and stock coverage": [
            "allocation_ratio",
            "picking_ratio",
            "dispatch_ratio",
            "acceptance_ratio",
            "stock_coverage_ratio",
        ],
    }

    ablation_results = []

    for name, columns in feature_groups.items():

        X_train_modified = X_train.copy()
        X_val_modified = X_val.copy()

        # Neutralise selected features in both sets.
        # Training-only variance filtering removes them.

        X_train_modified[columns] = 0.0
        X_val_modified[columns] = 0.0

        candidate = clone(model)

        with threadpool_limits(limits=2):

            candidate.fit(
                X_train_modified,
                y_train,
                classifier__sample_weight=train_weights,
            )

            probabilities = candidate.predict_proba(
                X_val_modified
            )[:, 1]

        metrics = optimise_threshold(
            y_val,
            probabilities,
            val_weights,
        )

        ablation_results.append({

            "scenario": name,

            "ROC_AUC": metrics["roc_auc"],

            "delay_AP": metrics[
                "average_precision_delay"
            ],

            "on_time_AP": metrics[
                "average_precision_on_time"
            ],

            "balanced_accuracy": metrics[
                "balanced_accuracy"
            ],

            "delay_recall": metrics[
                "recall_delay"
            ],

            "on_time_recall": metrics[
                "recall_on_time"
            ],
        })

    print(
        pd.DataFrame(ablation_results)
        .round(4)
        .to_string(index=False)
    )

    # --------------------------------------------
    # Probability calibration inspection
    # --------------------------------------------

    print("\n========== CALIBRATION INSPECTION ==========")

    validation["sample_weight"] = val_weights

    validation["probability_bin"] = pd.cut(

        validation["probability"],

        bins=np.linspace(0, 1, 11),

        include_lowest=True,
    )

    calibration = []

    for interval, group in validation.groupby(
        "probability_bin",
        observed=True,
    ):

        weights = group["sample_weight"]

        calibration.append({

            "probability_bin": str(interval),

            "snapshots": len(group),

            "mean_prediction": float(
                np.average(
                    group["probability"],
                    weights=weights,
                )
            ),

            "observed_delay_rate": float(
                np.average(
                    group["is_delayed"],
                    weights=weights,
                )
            ),
        })

    print(
        pd.DataFrame(calibration)
        .round(4)
        .to_string(index=False)
    )

    report = {

        "evaluation_partition": "validation",

        "selected_model":
            "gradient_boosting_order_weighted",

        "prediction_horizons": results,

        "heuristic_baseline": heuristic_metrics,

        "feature_ablation": ablation_results,

        "calibration": calibration,
    }

    report_path = (
        REPORT_DIR / "model_diagnostics.json"
    )

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print("\nDiagnostic report:", report_path)

    print("\nML MODEL DIAGNOSTICS COMPLETED")


if __name__ == "__main__":
    main()