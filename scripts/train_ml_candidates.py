import json

from time import perf_counter

import pandas as pd

from threadpoolctl import threadpool_limits

from backend.app.ml.config import (
    REPORT_DIR,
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
    train_candidates,
    rank_candidates,
)


def main():

    started = perf_counter()

    ensure_artifact_directories()

    df = load_dataset()

    splits = create_temporal_split(df)

    X_train, y_train = get_features_and_target(
        splits.train
    )

    X_validation, y_validation = (
        get_features_and_target(
            splits.validation
        )
    )

    train_weights = get_sample_weights(
        splits.train
    )

    validation_weights = get_sample_weights(
        splits.validation
    )

    print(
        "\n========== ML EXPERIMENT =========="
    )

    print(
        "Training shape:",
        X_train.shape,
    )

    print(
        "Validation shape:",
        X_validation.shape,
    )

    print(
        "Candidate models: 6"
    )

    print(
        "Test predictive evaluation: untouched"
    )

    # Limit native computation threads
    # to avoid overloading the laptop.

    with threadpool_limits(limits=2):

        results, fitted_models = (

            train_candidates(

                X_train=X_train,

                y_train=y_train,

                X_validation=X_validation,

                y_validation=y_validation,

                train_weights=train_weights,

                validation_weights=validation_weights,
            )
        )

    ranked = rank_candidates(results)

    comparison = []

    for rank, result in enumerate(
        ranked,
        start=1,
    ):

        metrics = result["optimised_metrics"]

        comparison.append({

            "rank": rank,

            "model": result["model_name"],

            "threshold":
                metrics["threshold"],

            "delay_AP":
                metrics[
                    "average_precision_delay"
                ],

            "on_time_AP":
                metrics[
                    "average_precision_on_time"
                ],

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

            "training_seconds":
                result["training_seconds"],
        })

    comparison_df = pd.DataFrame(
        comparison
    )

    print(
        "\n========== MODEL COMPARISON =========="
    )

    print(

        comparison_df.round(4)

        .to_string(index=False)
    )

    best = ranked[0]

    print(
        "\n========== BEST VALIDATION MODEL =========="
    )

    print(
        "Selected model:",
        best["model_name"],
    )

    print(
        "Optimised threshold:",
        best["optimised_metrics"][
            "threshold"
        ],
    )

    print(
        "Weighted confusion matrix:",
        best["optimised_metrics"][
            "weighted_confusion_matrix"
        ],
    )

    print(
        "Raw confusion matrix:",
        best["optimised_metrics"][
            "raw_confusion_matrix"
        ],
    )

    baseline_path = (

        REPORT_DIR

        / "baseline_validation_metrics.json"
    )

    if baseline_path.exists():

        baseline = json.loads(

            baseline_path.read_text(
                encoding="utf-8"
            )
        )["prior"]

        best_metrics = best[
            "optimised_metrics"
        ]

        print(
            "\n========== BASELINE IMPROVEMENTS =========="
        )

        for metric in [

            "average_precision_delay",

            "average_precision_on_time",

            "roc_auc",

            "balanced_accuracy",

            "macro_f1",
        ]:

            improvement = (

                best_metrics[metric]

                - baseline[metric]
            )

            print(

                f"{metric}: "

                f"{baseline[metric]:.4f} "

                f"-> {best_metrics[metric]:.4f} "

                f"({improvement:+.4f})"
            )

    report = {

        "evaluation_partition":
            "validation",

        "candidate_count":
            len(results),

        "selection_metric":
            "balanced_accuracy",

        "minimum_delay_recall":
            0.75,

        "selected_candidate":
            best["model_name"],

        "ranked_results":
            ranked,
    }

    report_path = (

        REPORT_DIR

        / "candidate_validation_metrics.json"
    )

    report_path.write_text(

        json.dumps(
            report,
            indent=4,
        ),

        encoding="utf-8",
    )

    comparison_path = (

        REPORT_DIR

        / "candidate_model_comparison.csv"
    )

    comparison_df.to_csv(

        comparison_path,

        index=False,
    )

    print(
        "\nJSON report:",
        report_path,
    )

    print(
        "CSV comparison:",
        comparison_path,
    )

    print(
        "Total runtime:",
        round(
            perf_counter() - started,
            3,
        ),
        "seconds",
    )

    print(
        "\nCANDIDATE MODEL EXPERIMENT COMPLETED"
    )


if __name__ == "__main__":

    main()