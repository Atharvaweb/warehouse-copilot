from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)


class OrderInvestigationInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    call_off_number: str = Field(
        min_length=1,
        max_length=50,
        description="Exact customer call-off reference",
    )