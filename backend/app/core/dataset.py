from datetime import datetime, timezone


DATASET_START = datetime(
    2025, 12, 1,
    tzinfo=timezone.utc,
)

DATASET_END = datetime(
    2026, 12, 1,
    tzinfo=timezone.utc,
)

DATASET_IS_SYNTHETIC = True