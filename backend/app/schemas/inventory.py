from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class InventoryLookupInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    sku: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
        description="Exact material SKU",
    )

    search: str | None = Field(
        default=None,
        min_length=2,
        max_length=150,
        description="Material name or description",
    )

    category: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="Material category",
    )

    warehouse: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
        description="Warehouse code, name or city",
    )

    include_zero_stock: bool = False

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

    @field_validator(
        "sku",
        "search",
        "category",
        "warehouse",
        mode="before",
    )
    @classmethod
    def normalise_text(cls, value):

        if isinstance(value, str):

            value = value.strip()

        return value

    @model_validator(mode="after")
    def validate_filters(self):

        if not any((
            self.sku,
            self.search,
            self.category,
            self.warehouse,
        )):

            raise ValueError(
                "At least one inventory search filter "
                "must be provided"
            )

        return self