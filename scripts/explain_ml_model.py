import json

import joblib
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from sklearn.inspection import permutation_importance
from threadpoolctl import threadpool_limits

from backend.app.ml.config import (
    MODEL_DIR,
    REPORT_DIR,
    PLOT_DIR,
    RANDOM_SEED,
    FEATURE_COLUMNS,
)

from backend.app.ml.dataset import (
    load_dataset,
    get_features_and_target,
)

from backend.app.ml.preprocessing import (
    create_temporal_split,
    get_sample_weights,
)


def main():

    bundle = joblib.load(
        MODEL_DIR / "delay_model_candidate.joblib"
    )

    model = bundle["model"]

    splits = create_temporal_split(load_dataset())

    X, y = get_features_and_target(
        splits.validation
    )

    weights = get_sample_weights(
        splits.validation
    )

    with threadpool_limits(limits=2):

        importance = permutation_importance(
            model,
            X,
            y,
            scoring="roc_auc",
            n_repeats=10,
            random_state=RANDOM_SEED,
            sample_weight=weights,
            n_jobs=1,
        )

    results = pd.DataFrame({
        "feature": FEATURE_COLUMNS,
        "importance_mean": importance.importances_mean,
        "importance_std": importance.importances_std,
    }).sort_values(
        "importance_mean",
        ascending=False,
    )

    print("\n========== FEATURE IMPORTANCE ==========")

    print(
        results.round(6).to_string(index=False)
    )

    results.to_csv(
        REPORT_DIR / "feature_importance.csv",
        index=False,
    )

    report = {
        "method": "permutation_importance",
        "evaluation_partition": "validation",
        "scoring": "roc_auc",
        "repeats": 10,
        "features": results.to_dict(
            orient="records"
        ),
    }

    (
        REPORT_DIR / "feature_importance.json"
    ).write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    plot_data = results.sort_values(
        "importance_mean"
    )

    fig, ax = plt.subplots(figsize=(10, 7))

    ax.barh(
        plot_data["feature"],
        plot_data["importance_mean"],
        xerr=plot_data["importance_std"],
        color="#2563eb",
        alpha=0.85,
    )

    ax.axvline(
        0,
        color="grey",
        linewidth=1,
    )

    ax.set_xlabel("Mean decrease in ROC-AUC")

    ax.set_title(
        "Warehouse Order Delay — Feature Importance"
    )

    fig.tight_layout()

    fig.savefig(
        PLOT_DIR / "feature_importance.png",
        dpi=200,
    )

    plt.close(fig)

    print("\nFEATURE IMPORTANCE COMPLETED")


if __name__ == "__main__":
    main()