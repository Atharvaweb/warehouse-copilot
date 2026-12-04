import numpy as np

from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)


def evaluate_predictions(

    y_true,

    probabilities,

    threshold=0.5,

    sample_weight=None,

) -> dict:

    y_true = np.asarray(y_true)

    probabilities = np.asarray(
        probabilities,
        dtype=float,
    )

    if not 0 <= threshold <= 1:

        raise ValueError(
            "Invalid decision threshold"
        )

    if len(y_true) != len(probabilities):

        raise ValueError(
            "Prediction length mismatch"
        )

    if not np.isin(
        y_true,
        [0, 1],
    ).all():

        raise ValueError(
            "Invalid binary target"
        )

    if len(np.unique(y_true)) != 2:

        raise ValueError(
            "Both classes are required"
        )

    if (

        not np.isfinite(
            probabilities
        ).all()

        or (probabilities < 0).any()

        or (probabilities > 1).any()
    ):

        raise ValueError(
            "Invalid prediction probabilities"
        )

    predictions = (

        probabilities >= threshold

    ).astype(int)

    weights = {

        "sample_weight": sample_weight,
    }

    matrix = confusion_matrix(

        y_true,

        predictions,

        labels=[0, 1],

        **weights,
    )

    raw_matrix = confusion_matrix(

        y_true,

        predictions,

        labels=[0, 1],
    )

    metrics = {

        "threshold": float(threshold),

        "delay_prevalence": float(

            np.average(
                y_true,
                weights=sample_weight,
            )
        ),

        "accuracy": accuracy_score(

            y_true,
            predictions,
            **weights,
        ),

        "balanced_accuracy":

            balanced_accuracy_score(

                y_true,
                predictions,
                **weights,
            ),

        "roc_auc": roc_auc_score(

            y_true,
            probabilities,
            **weights,
        ),

        "average_precision_delay":

            average_precision_score(

                y_true,
                probabilities,
                **weights,
            ),

        "average_precision_on_time":

            average_precision_score(

                1 - y_true,

                1 - probabilities,

                **weights,
            ),

        "precision_delay": precision_score(

            y_true,
            predictions,
            zero_division=0,
            **weights,
        ),

        "recall_delay": recall_score(

            y_true,
            predictions,
            zero_division=0,
            **weights,
        ),

        "f1_delay": f1_score(

            y_true,
            predictions,
            zero_division=0,
            **weights,
        ),

        "precision_on_time":

            precision_score(

                y_true,
                predictions,
                pos_label=0,
                zero_division=0,
                **weights,
            ),

        "recall_on_time": recall_score(

            y_true,
            predictions,
            pos_label=0,
            zero_division=0,
            **weights,
        ),

        "f1_on_time": f1_score(

            y_true,
            predictions,
            pos_label=0,
            zero_division=0,
            **weights,
        ),

        "macro_f1": f1_score(

            y_true,
            predictions,
            average="macro",
            zero_division=0,
            **weights,
        ),

        "brier_score": brier_score_loss(

            y_true,
            probabilities,
            **weights,
        ),

        "log_loss": log_loss(

            y_true,
            probabilities,
            labels=[0, 1],
            **weights,
        ),

        "weighted_confusion_matrix":

            matrix.tolist(),

        "raw_confusion_matrix":

            raw_matrix.tolist(),
    }

    return metrics