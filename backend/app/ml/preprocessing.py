from dataclasses import dataclass

import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.feature_selection import VarianceThreshold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import (
    OneHotEncoder,
    StandardScaler,
)

from backend.app.ml.config import (
    DATASET_START,
    TRAIN_END,
    VALIDATION_END,
    TEST_END,
    TARGET_COLUMN,
    CATEGORICAL_FEATURES,
    NUMERICAL_FEATURES,
    FEATURE_COLUMNS,
)


@dataclass
class TemporalDataset:

    train: pd.DataFrame

    validation: pd.DataFrame

    test: pd.DataFrame

    excluded: pd.DataFrame


# --------------------------------------------------
# Chronological order-grouped splitting
# --------------------------------------------------

def create_temporal_split(
    df: pd.DataFrame,
) -> TemporalDataset:

    if not (
        DATASET_START
        < TRAIN_END
        < VALIDATION_END
        < TEST_END
    ):

        raise ValueError(
            "Invalid temporal boundaries"
        )

    metadata_consistency = (

        df.groupby("call_off_id")[
            [
                "requested_at",
                "deadline_at",
                TARGET_COLUMN,
            ]
        ]

        .nunique()

        .le(1)

        .all()

        .all()
    )

    if not metadata_consistency:

        raise ValueError(
            "Inconsistent order metadata"
        )

    train_mask = (

        df["requested_at"].ge(DATASET_START)

        & df["requested_at"].lt(TRAIN_END)

        & df["deadline_at"].lt(TRAIN_END)
    )

    validation_mask = (

        df["requested_at"].ge(TRAIN_END)

        & df["requested_at"].lt(VALIDATION_END)

        & df["deadline_at"].lt(VALIDATION_END)
    )

    test_mask = (

        df["requested_at"].ge(VALIDATION_END)

        & df["requested_at"].lt(TEST_END)

        & df["deadline_at"].lt(TEST_END)
    )

    excluded_mask = ~(

        train_mask

        | validation_mask

        | test_mask
    )

    splits = TemporalDataset(

        train=df.loc[train_mask].copy(),

        validation=df.loc[
            validation_mask
        ].copy(),

        test=df.loc[test_mask].copy(),

        excluded=df.loc[
            excluded_mask
        ].copy(),
    )

    validate_temporal_split(
        splits,
        original=df,
    )

    return splits


# --------------------------------------------------
# Temporal and group leakage checks
# --------------------------------------------------

def validate_temporal_split(
    splits: TemporalDataset,
    original: pd.DataFrame,
) -> dict:

    train = splits.train

    validation = splits.validation

    test = splits.test

    excluded = splits.excluded

    train_orders = set(
        train["call_off_id"]
    )

    validation_orders = set(
        validation["call_off_id"]
    )

    test_orders = set(
        test["call_off_id"]
    )

    excluded_orders = set(
        excluded["call_off_id"]
    )

    partitions = [

        train,

        validation,

        test,

        excluded,
    ]

    combined = pd.concat(
        partitions,
        ignore_index=True,
    )

    order_sets = [

        train_orders,

        validation_orders,

        test_orders,

        excluded_orders,
    ]

    checks = {

        "nonempty_partitions": all(

            not part.empty

            for part in (
                train,
                validation,
                test,
            )
        ),

        "train_validation_disjoint":

            train_orders.isdisjoint(
                validation_orders
            ),

        "train_test_disjoint":

            train_orders.isdisjoint(
                test_orders
            ),

        "validation_test_disjoint":

            validation_orders.isdisjoint(
                test_orders
            ),

        "excluded_orders_disjoint": all(

            excluded_orders.isdisjoint(
                order_ids
            )

            for order_ids in order_sets[:3]
        ),

        "all_snapshots_accounted_for":

            len(combined) == len(original)

            and set(
                combined["feature_snapshot_id"]
            ) == set(
                original["feature_snapshot_id"]
            ),

        "no_duplicate_snapshot_ids":

            combined[
                "feature_snapshot_id"
            ].is_unique,

        "training_period_valid":

            train["requested_at"]
            .ge(DATASET_START).all()

            and train["requested_at"]
            .lt(TRAIN_END).all()

            and train["snapshot_at"]
            .lt(TRAIN_END).all(),

        "validation_period_valid":

            validation["requested_at"]
            .ge(TRAIN_END).all()

            and validation["snapshot_at"]
            .ge(TRAIN_END).all()

            and validation["snapshot_at"]
            .lt(VALIDATION_END).all(),

        "test_period_valid":

            test["requested_at"]
            .ge(VALIDATION_END).all()

            and test["snapshot_at"]
            .ge(VALIDATION_END).all()

            and test["snapshot_at"]
            .lt(TEST_END).all(),

        "training_labels_observable":

            train["deadline_at"]
            .lt(TRAIN_END)
            .all(),

        "validation_labels_observable":

            validation["deadline_at"]
            .lt(VALIDATION_END)
            .all(),

        "test_labels_observable":

            test["deadline_at"]
            .lt(TEST_END)
            .all(),

        "training_has_both_classes":

            train[TARGET_COLUMN]
            .nunique() == 2,

        "validation_has_both_classes":

            validation[TARGET_COLUMN]
            .nunique() == 2,

        "test_has_both_classes":

            test[TARGET_COLUMN]
            .nunique() == 2,

        "metadata_not_in_features":

            not set(FEATURE_COLUMNS).intersection(
                {
                    "call_off_id",
                    "call_off_number",
                    "feature_snapshot_id",
                    "requested_at",
                    "snapshot_at",
                    "deadline_at",
                    TARGET_COLUMN,
                }
            ),
    }

    checks = {

        name: bool(value)

        for name, value in checks.items()
    }

    failed = [

        name

        for name, passed in checks.items()

        if not passed
    ]

    if failed:

        raise ValueError(
            f"Temporal validation failed: {failed}"
        )

    return checks


# --------------------------------------------------
# Order-level sample weighting
# --------------------------------------------------

def get_sample_weights(
    df: pd.DataFrame,
) -> pd.Series:

    snapshot_counts = (

        df.groupby("call_off_id")[
            "feature_snapshot_id"
        ]

        .transform("count")
    )

    weights = 1.0 / snapshot_counts

    order_weights = (

        weights.groupby(
            df["call_off_id"]
        ).sum()
    )

    if not np.allclose(
        order_weights.to_numpy(),
        1.0,
    ):

        raise ValueError(
            "Invalid order-level sample weights"
        )

    return weights.astype(float)


# --------------------------------------------------
# Training-only preprocessing
# --------------------------------------------------

def build_preprocessor(
    scale_numeric: bool = True,
) -> Pipeline:

    numeric_transformer = (

        StandardScaler()

        if scale_numeric

        else "passthrough"
    )

    transformer = ColumnTransformer(

        transformers=[

            (
                "numeric",
                numeric_transformer,
                NUMERICAL_FEATURES,
            ),

            (
                "categorical",
                OneHotEncoder(
                    handle_unknown="ignore",
                    sparse_output=False,
                ),
                CATEGORICAL_FEATURES,
            ),
        ],

        remainder="drop",
    )

    return Pipeline(

        steps=[

            (
                "transform",
                transformer,
            ),

            (
                "remove_constants",
                VarianceThreshold(
                    threshold=0.0
                ),
            ),
        ]
    )