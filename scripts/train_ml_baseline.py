import json

from pprint import pprint

from sklearn.dummy import DummyClassifier

from backend.app.ml.config import (
    RANDOM_SEED,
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

from backend.app.ml.evaluation import (
    evaluate_predictions,
)


def main():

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

    reports = {}

    strategies = [

        "most_frequent",

        "prior",
    ]

    for strategy in strategies:

        model = DummyClassifier(

            strategy=strategy,

            random_state=RANDOM_SEED,
        )

        model.fit(

            X_train,

            y_train,

            sample_weight=train_weights,
        )

        probabilities = model.predict_proba(
            X_validation
        )[:, 1]

        metrics = evaluate_predictions(

            y_true=y_validation,

            probabilities=probabilities,

            threshold=0.5,

            sample_weight=validation_weights,
        )

        reports[strategy] = metrics

        print("\n" + "=" * 60)

        print(
            "BASELINE:",
            strategy.upper(),
        )

        print(
            "Training class prior:",
            model.class_prior_,
        )

        print(
            "Evaluation partition: VALIDATION"
        )

        pprint(metrics)

    report_path = (

        REPORT_DIR

        / "baseline_validation_metrics.json"
    )

    report_path.write_text(

        json.dumps(
            reports,
            indent=4,
        ),

        encoding="utf-8",
    )

    print(
        "\nBaseline report saved:",
        report_path,
    )

    print(
        "\nBASELINE TRAINING COMPLETED"
    )


if __name__ == "__main__":

    main()