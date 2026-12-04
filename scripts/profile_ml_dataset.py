from time import perf_counter

from backend.app.ml.dataset import (
    load_dataset,
    validate_dataset,
    get_features_and_target,
)

from backend.app.ml.config import (
    TARGET_COLUMN,
    FEATURE_COLUMNS,
)


def main():

    started = perf_counter()

    df = load_dataset()

    checks = validate_dataset(df)

    X, y = get_features_and_target(df)

    print(
        "\n========== ML DATASET VALIDATION =========="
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

    print(
        "\n========== DATASET DIMENSIONS =========="
    )

    print("Feature snapshots:", len(df))

    print(
        "Unique orders:",
        df["call_off_id"].nunique(),
    )

    print("Feature matrix shape:", X.shape)

    print("Target shape:", y.shape)

    print("Number of features:", len(FEATURE_COLUMNS))

    print(
        "First snapshot:",
        df["snapshot_at"].min(),
    )

    print(
        "Last snapshot:",
        df["snapshot_at"].max(),
    )

    print(
        "\n========== ORDER-LEVEL LABELS =========="
    )

    orders = df.drop_duplicates(
        subset=["call_off_id"]
    ).copy()

    order_counts = (
        orders[TARGET_COLUMN]
        .value_counts()
        .sort_index()
    )

    for label, count in order_counts.items():

        percentage = (
            count / len(orders) * 100
        )

        print(
            f"Label {label}: "
            f"{count} orders "
            f"({percentage:.2f}%)"
        )

    print(
        "\n========== SNAPSHOT-LEVEL LABELS =========="
    )

    snapshot_counts = (
        y.value_counts().sort_index()
    )

    for label, count in snapshot_counts.items():

        percentage = count / len(df) * 100

        print(
            f"Label {label}: "
            f"{count} snapshots "
            f"({percentage:.2f}%)"
        )

    print(
        "\n========== MONTHLY ORDER OUTCOMES =========="
    )

    orders["month"] = (
        orders["requested_at"]
        .dt.strftime("%Y-%m")
    )

    monthly = (

        orders.groupby("month")[TARGET_COLUMN]

        .agg(
            total_orders="count",
            delayed_orders="sum",
        )

        .reset_index()
    )

    monthly["on_time_orders"] = (

        monthly["total_orders"]

        - monthly["delayed_orders"]
    )

    monthly["delay_rate_pct"] = (

        monthly["delayed_orders"]

        / monthly["total_orders"]

        * 100
    ).round(2)

    print(
        monthly.to_string(index=False)
    )

    print(
        "\n========== FEATURE STATISTICS =========="
    )

    print(

        X.describe(
            include="all"
        ).transpose().to_string()
    )

    print(
        "\n========== CONSTANT FEATURES =========="
    )

    constant_features = [

        column

        for column in X.columns

        if X[column].nunique() <= 1
    ]

    print(constant_features)

    print(
        "\n========== FEATURE MATRIX COLUMNS =========="
    )

    for column in X.columns:

        print(column)

    print(
        "\n========== PERFORMANCE =========="
    )

    print(
        "Total runtime:",
        round(perf_counter() - started, 3),
        "seconds",
    )

    print(
        "Dataset memory usage:",
        round(
            df.memory_usage(deep=True).sum()
            / 1024 ** 2,
            3,
        ),
        "MB",
    )

    print(
        "\nML DATASET PROFILING COMPLETED"
    )


if __name__ == "__main__":

    main()