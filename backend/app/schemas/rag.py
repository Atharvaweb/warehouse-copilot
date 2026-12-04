from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from backend.app.rag.config import (
    DOCUMENT_DOMAINS,
    MAX_QUERY_LENGTH,
    MAX_RETURNED_CHUNKS,
    FINAL_TOP_K,
)


class SOPRetrievalInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    query: str = Field(
        min_length=1,
        max_length=MAX_QUERY_LENGTH,
    )

    top_k: int = Field(
        default=FINAL_TOP_K,
        ge=1,
        le=MAX_RETURNED_CHUNKS,
        strict=True,
    )

    domain: str | None = None

    document_id: str | None = Field(
        default=None,
        pattern=r"^SOP-[A-Z]{3}-[0-9]{3}$",
    )

    @field_validator(
        "domain",
        "document_id",
        mode="before",
    )
    @classmethod
    def normalize_identifiers(cls, value):

        if isinstance(value, str):

            return value.strip().upper()

        return value

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, value):

        if (
            value is not None
            and value not in DOCUMENT_DOMAINS
        ):

            raise ValueError(
                "Unknown warehouse document domain"
            )

        return value