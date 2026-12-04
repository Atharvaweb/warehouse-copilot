from time import perf_counter

import numpy as np

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import (
    RandomForestClassifier,
    HistGradientBoostingClassifier,
)
from sklearn.pipeline import Pipeline

from backend.app.ml.config import (
    RANDOM_SEED,
    TARGET_DELAY_RECALL,
)

from backend.app.ml.preprocessing import (
    build_preprocessor,
)

from backend.app.ml.evaluation import (
    evaluate_predictions,
)


# --------------------------------------------------
# Candidate model definitions
# --------------------------------------------------

def build_candidate_models():

    return {

        "logistic_regression": Pipeline([

            (
                "preprocessing",
                build_preprocessor(
                    scale_numeric=True
                ),
            ),

            (
                "classifier",
                LogisticRegression(
                    C=1.0,
                    max_iter=2000,
                    random_state=RANDOM_SEED,
                ),
            ),
        ]),

        "random_forest": Pipeline([

            (
                "preprocessing",
                build_preprocessor(
                    scale_numeric=False
                ),
            ),

            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=200,
                    max_depth=12,
                    min_samples_leaf=5,
                    max_features="sqrt",
                    random_state=RANDOM_SEED,
                    n_jobs=2,
                ),
            ),
        ]),

        "gradient_boosting": Pipeline([

            (
                "preprocessing",
                build_preprocessor(
                    scale_numeric=False
                ),
            ),

            (
                "classifier",
                HistGradientBoostingClassifier(
                    learning_rate=0.05,
                    max_iter=200,
                    max_leaf_nodes=15,
                    min_samples_leaf=20,
                    l2_regularization=1.0,
                    early_stopping=False,
                    random_state=RANDOM_SEED,
                ),
            ),
        ]),
    }


# --------------------------------------------------
# Class imbalance weighting
# --------------------------------------------------

def get_balanced_training_weights(
    y,
    order_weights,
):

    y = np.asarray(y)

    weights = np.asarray(
        order_weights,
        dtype=float,
    )

    total_weight = weights.sum()

    class_weights = {}

    for label in (0, 1):

        class_total = weights[
            y == label
        ].sum()

        if class_total <= 0:

            raise ValueError(
                "Both classes are required"
            )

        class_weights[label] = (

            total_weight

            / (2 * class_total)
        )

    balanced_weights = weights * np.where(

        y == 1,

        class_weights[1],

        class_weights[0],
    )

    return balanced_weights, class_weights


# --------------------------------------------------
# Threshold optimisation
# --------------------------------------------------

def optimise_threshold(

    y_true,

    probabilities,

    sample_weight,

    minimum_delay_recall=TARGET_DELAY_RECALL,

):

    candidates = np.unique(

        np.concatenate([

            np.linspace(
                0.01,
                0.99,
                99,
            ),

            [0.0, 0.5, 1.0],
        ])
    )

    eligible = []

    for threshold in candidates:

        metrics = evaluate_predictions(

            y_true=y_true,

            probabilities=probabilities,

            threshold=float(threshold),

            sample_weight=sample_weight,
        )

        if (
            metrics["recall_delay"]
            >= minimum_delay_recall
        ):

            eligible.append(metrics)

    if not eligible:

        raise RuntimeError(
            "No threshold meets recall requirement"
        )

    best = max(

        eligible,

        key=lambda row: (

            row["balanced_accuracy"],

            row["macro_f1"],

            row["recall_delay"],
        ),
    )

    return best


# --------------------------------------------------
# Train and evaluate candidate models
# --------------------------------------------------

def train_candidates(

    X_train,

    y_train,

    X_validation,

    y_validation,

    train_weights,

    validation_weights,

):

    balanced_weights, class_weights = (

        get_balanced_training_weights(

            y_train,

            train_weights,
        )
    )

    print(
        "\nClass balancing factors:",
        class_weights,
    )

    results = []

    fitted_models = {}

    weighting_strategies = {

        "order_weighted": np.asarray(
            train_weights,
            dtype=float,
        ),

        "class_balanced": balanced_weights,
    }

    for strategy, weights in (
        weighting_strategies.items()
    ):

        models = build_candidate_models()

        for name, model in models.items():

            model_name = (
                f"{name}_{strategy}"
            )

            print("\n" + "=" * 60)

            print(
                "Training:",
                model_name,
                flush=True,
            )

            started = perf_counter()

            model.fit(

                X_train,

                y_train,

                classifier__sample_weight=weights,
            )

            training_seconds = round(

                perf_counter() - started,

                3,
            )

            inference_started = perf_counter()

            probabilities = model.predict_proba(
                X_validation
            )[:, 1]

            inference_ms = round(

                (
                    perf_counter()
                    - inference_started
                ) * 1000,

                3,
            )

            default_metrics = (
                evaluate_predictions(

                    y_true=y_validation,

                    probabilities=probabilities,

                    threshold=0.5,

                    sample_weight=validation_weights,
                )
            )

            optimised_metrics = optimise_threshold(

                y_true=y_validation,

                probabilities=probabilities,

                sample_weight=validation_weights,
            )

            result = {

                "model_name": model_name,

                "model_family": name,

                "weighting_strategy": strategy,

                "training_seconds":
                    training_seconds,

                "validation_inference_ms":
                    inference_ms,

                "default_metrics":
                    default_metrics,

                "optimised_metrics":
                    optimised_metrics,
            }

            results.append(result)

            fitted_models[model_name] = model

            print(
                "Training seconds:",
                training_seconds,
            )

            print(
                "Validation ROC-AUC:",
                round(
                    optimised_metrics["roc_auc"],
                    4,
                ),
            )

            print(
                "Delay average precision:",
                round(
                    optimised_metrics[
                        "average_precision_delay"
                    ],
                    4,
                ),
            )

            print(
                "On-time average precision:",
                round(
                    optimised_metrics[
                        "average_precision_on_time"
                    ],
                    4,
                ),
            )

            print(
                "Optimised threshold:",
                optimised_metrics["threshold"],
            )

            print(
                "Balanced accuracy:",
                round(
                    optimised_metrics[
                        "balanced_accuracy"
                    ],
                    4,
                ),
            )

            print(
                "Delay recall:",
                round(
                    optimised_metrics[
                        "recall_delay"
                    ],
                    4,
                ),
            )

            print(
                "On-time recall:",
                round(
                    optimised_metrics[
                        "recall_on_time"
                    ],
                    4,
                ),
            )

    return results, fitted_models


# --------------------------------------------------
# Validation-based model selection
# --------------------------------------------------

def rank_candidates(results):

    return sorted(

        results,

        key=lambda row: (

            row["optimised_metrics"][
                "balanced_accuracy"
            ],

            row["optimised_metrics"][
                "average_precision_on_time"
            ],

            row["optimised_metrics"][
                "roc_auc"
            ],

            row["optimised_metrics"][
                "macro_f1"
            ],
        ),

        reverse=True,
    )