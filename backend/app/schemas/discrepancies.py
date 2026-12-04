from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


DiscrepancySeverity = Literal[
    "LOW",
    "MEDIUM",
    "HIGH",
    "CRITICAL",
]


class DiscrepancyInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    discrepancy_reference: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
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

    severity: DiscrepancySeverity | None = None

    status: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
    )

    root_cause_code: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    unresolved_only: bool = False

    limit: int = Field(
        default=10,
        ge=1,
        le=50,
    )

    offset: int = Field(
        default=0,
        ge=0,
        le=100000,
    )

    @model_validator(mode="after")
    def validate_filters(self):

        if not any((
            self.discrepancy_reference,
            self.sku,
            self.warehouse,
            self.severity,
            self.status,
            self.root_cause_code,
            self.unresolved_only,
        )):

            raise ValueError(
                "At least one investigation filter "
                "must be provided"
            )

        return self