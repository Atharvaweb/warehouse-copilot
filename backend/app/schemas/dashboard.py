from pydantic import BaseModel, ConfigDict, Field


class DashboardInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    warehouse: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
        description="Warehouse code, name or city",
    )