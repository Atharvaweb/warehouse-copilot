from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    AwareDatetime,
)


class OrderRiskInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    call_off_number: str = Field(
        min_length=1,
        max_length=50,
    )

    as_of: AwareDatetime | None = None