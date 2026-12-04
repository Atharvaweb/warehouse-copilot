from pathlib import Path
from datetime import datetime, timezone

from backend.app.core.dataset import (
    DATASET_START,
    DATASET_END,
)


RANDOM_SEED = 42

FEATURE_VERSION = "v1"

MODEL_VERSION = "1.0.0"

TARGET_COLUMN = "is_delayed"


# --------------------------------------------------
# Model input features
# --------------------------------------------------

CATEGORICAL_FEATURES = [
    "priority",
]

RATIO_FEATURES = [
    "allocation_ratio",
    "picking_ratio",
    "dispatch_ratio",
    "acceptance_ratio",
    "stock_coverage_ratio",
]

COUNT_FEATURES = [
    "active_line_count",
    "quality_hold_line_count",
    "pending_picking_tasks",
    "blocked_picking_tasks",
    "overdue_picking_tasks",
    "warehouse_task_backlog",
]

NUMERICAL_FEATURES = [
    "hours_until_deadline",
    *RATIO_FEATURES,
    *COUNT_FEATURES,
]

FEATURE_COLUMNS = [
    *CATEGORICAL_FEATURES,
    *NUMERICAL_FEATURES,
]

VALID_PRIORITIES = [
    "LOW",
    "NORMAL",
    "HIGH",
    "CRITICAL",
]


# --------------------------------------------------
# Metadata: never included as model input
# --------------------------------------------------

METADATA_COLUMNS = [
    "feature_snapshot_id",
    "call_off_id",
    "call_off_number",
    "warehouse_code",
    "requested_at",
    "snapshot_at",
    "deadline_at",
    "feature_version",
]


# --------------------------------------------------
# Proposed temporal boundaries
# --------------------------------------------------

TRAIN_END = datetime(
    2026, 8, 1,
    tzinfo=timezone.utc,
)

VALIDATION_END = datetime(
    2026, 10, 1,
    tzinfo=timezone.utc,
)

TEST_END = DATASET_END


# --------------------------------------------------
# Evaluation targets
# --------------------------------------------------

TARGET_AVERAGE_PRECISION = 0.80

TARGET_DELAY_RECALL = 0.75


# --------------------------------------------------
# Artifact locations
# --------------------------------------------------

PROJECT_ROOT = Path(
    __file__
).resolve().parents[3]

ARTIFACT_DIR = (
    PROJECT_ROOT / "artifacts" / "ml"
)

MODEL_DIR = ARTIFACT_DIR / "models"

REPORT_DIR = ARTIFACT_DIR / "reports"

PLOT_DIR = ARTIFACT_DIR / "plots"


def ensure_artifact_directories():

    for directory in (
        MODEL_DIR,
        REPORT_DIR,
        PLOT_DIR,
    ):

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )