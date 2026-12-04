from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    AwareDatetime,
    model_validator,
)


MovementType = Literal[
    "RECEIPT",
    "RETURN",
    "PUTAWAY",
    "TRANSFER",
    "PICK",
    "DISPATCH",
    "ADJUSTMENT_IN",
    "ADJUSTMENT_OUT",
    "QUALITY_HOLD",
    "QUALITY_RELEASE",
    "QUARANTINE",
    "REPACK",
    "SCRAP",
]


class StockMovementInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    sku: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
    )

    warehouse: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )

    movement_reference: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
    )

    movement_type: MovementType | None = None

    batch_number: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    lpn: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    reference_number: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    start_at: AwareDatetime | None = None

    end_at: AwareDatetime | None = None

    limit: int = Field(
        default=20,
        ge=1,
        le=100,
    )

    offset: int = Field(
        default=0,
        ge=0,
        le=100000,
    )

    @model_validator(mode="after")
    def validate_request(self):

        if not any((
            self.sku,
            self.warehouse,
            self.movement_reference,
            self.movement_type,
            self.batch_number,
            self.lpn,
            self.reference_number,
            self.start_at,
            self.end_at,
        )):

            raise ValueError(
                "At least one movement filter is required"
            )

        if (
            self.start_at is not None
            and self.end_at is not None
            and self.start_at >= self.end_at
        ):

            raise ValueError(
                "start_at must precede end_at"
            )

        return self