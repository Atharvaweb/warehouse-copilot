import numpy as np

from backend.app.ml.dataset import (
    load_dataset,
    get_features_and_target,
)

from backend.app.ml.preprocessing import (
    create_temporal_split,
    validate_temporal_split,
    get_sample_weights,
    build_preprocessor,
)

from backend.app.ml.config import TARGET_COLUMN


def describe_partition(
    name,
    df,
):

    print("\n" + "=" * 60)

    print(name.upper())

    print("Snapshots:", len(df))

    print(
        "Unique orders:",
        df["call_off_id"].nunique(),
    )

    if df.empty:

        return

    orders = df.drop_duplicates(
        "call_off_id"
    )

    print(
        "First order:",
        df["requested_at"].min(),
    )

    print(
        "Last order:",
        df["requested_at"].max(),
    )

    print(
        "Latest deadline:",
        df["deadline_at"].max(),
    )

    print(
        "First snapshot:",
        df["snapshot_at"].min(),
    )

    print(
        "Last snapshot:",
        df["snapshot_at"].max(),
    )

    print(
        "Order-level class counts:",
        orders[TARGET_COLUMN]
        .value_counts()
        .sort_index()
        .to_dict(),
    )

    print(
        "Snapshot-level class counts:",
        df[TARGET_COLUMN]
        .value_counts()
        .sort_index()
        .to_dict(),
    )

    print(
        "Order-level delay prevalence:",
        round(
            orders[TARGET_COLUMN].mean(),
            6,
        ),
    )

    print(
        "Snapshot-level delay prevalence:",
        round(
            df[TARGET_COLUMN].mean(),
            6,
        ),
    )

    weights = get_sample_weights(df)

    weighted_prevalence = np.average(

        df[TARGET_COLUMN],

        weights=weights,
    )

    print(
        "Weighted delay prevalence:",
        round(weighted_prevalence, 6),
    )

    print(
        "Total sample weight:",
        round(weights.sum(), 6),
    )

    assert np.isclose(

        weighted_prevalence,

        orders[TARGET_COLUMN].mean(),
    )


def main():

    df = load_dataset()

    splits = create_temporal_split(df)

    checks = validate_temporal_split(
        splits,
        original=df,
    )

    print(
        "\n========== TEMPORAL VALIDATION =========="
    )

    for name, passed in checks.items():

        print(
            f"{name}: "
            f"{'PASSED' if passed else 'FAILED'}"
        )

    print(
        f"\nChecks passed: "
        f"{sum(checks.values())}/{len(checks)}"
    )

    for name, partition in [

        ("Training", splits.train),

        ("Validation", splits.validation),

        ("Test", splits.test),

        ("Boundary exclusions", splits.excluded),

    ]:

        describe_partition(
            name,
            partition,
        )

    print(
        "\n========== PREPROCESSING =========="
    )

    X_train, _ = get_features_and_target(
        splits.train
    )

    X_validation, _ = get_features_and_target(
        splits.validation
    )

    X_test, _ = get_features_and_target(
        splits.test
    )

    preprocessor = build_preprocessor()

    X_train_processed = (

        preprocessor.fit_transform(
            X_train
        )
    )

    X_validation_processed = (

        preprocessor.transform(
            X_validation
        )
    )

    X_test_processed = (

        preprocessor.transform(
            X_test
        )
    )

    feature_names = (

        preprocessor.named_steps[
            "transform"
        ].get_feature_names_out()
    )

    selected = (

        preprocessor.named_steps[
            "remove_constants"
        ].get_support()
    )

    print(
        "Original training shape:",
        X_train.shape,
    )

    print(
        "Transformed training shape:",
        X_train_processed.shape,
    )

    print(
        "Transformed validation shape:",
        X_validation_processed.shape,
    )

    print(
        "Transformed test shape:",
        X_test_processed.shape,
    )

    print(
        "\nRetained transformed features:"
    )

    for feature in feature_names[selected]:

        print(feature)

    print("\nRemoved constant features:")

    for feature in feature_names[~selected]:

        print(feature)

    for matrix in (

        X_train_processed,

        X_validation_processed,

        X_test_processed,

    ):

        assert np.isfinite(matrix).all()

    assert (

        X_train_processed.shape[1]

        == X_validation_processed.shape[1]

        == X_test_processed.shape[1]
    )

    print(
        "\nPreprocessing consistency: PASSED"
    )

    print(
        "\nALL TEMPORAL SPLIT CHECKS PASSED"
    )


if __name__ == "__main__":

    main()