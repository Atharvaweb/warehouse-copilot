from datetime import date

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from backend.app.rag.config import (
    DOCUMENT_DOMAINS,
    DOCUMENT_SCHEMA_VERSION,
)


class DocumentMetadata(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )

    document_id: str = Field(
        pattern=r"^SOP-[A-Z]{3}-[0-9]{3}$"
    )

    title: str = Field(min_length=3)

    version: str = Field(
        pattern=r"^[0-9]+\.[0-9]+(?:\.[0-9]+)?$"
    )

    schema_version: str

    domain: str

    department: str

    owner: str = Field(min_length=3)

    effective_date: date

    classification: str

    synthetic: bool

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, value):

        if value not in DOCUMENT_DOMAINS:

            raise ValueError(
                f"Unsupported document domain: {value}"
            )

        return value

    @model_validator(mode="after")
    def validate_metadata(self):

        if self.schema_version != DOCUMENT_SCHEMA_VERSION:

            raise ValueError(
                "Unsupported metadata schema version"
            )

        if self.document_id.split("-")[1] != self.domain:

            raise ValueError(
                "Document identifier and domain mismatch"
            )

        if self.department != DOCUMENT_DOMAINS[self.domain]:

            raise ValueError(
                "Document department and domain mismatch"
            )

        if (
            not self.synthetic
            or self.classification != "SYNTHETIC_DEMONSTRATION"
        ):

            raise ValueError(
                "Only synthetic demonstration documents are permitted"
            )

        return self


class DocumentSection(BaseModel):

    model_config = ConfigDict(frozen=True)

    section_number: str

    heading: str

    text: str = Field(min_length=1)

    page_number: int | None = Field(
        default=None,
        ge=1,
    )


class SOPDocument(BaseModel):

    model_config = ConfigDict(frozen=True)

    metadata: DocumentMetadata

    source: str

    source_format: str

    sha256: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    sections: tuple[DocumentSection, ...] = Field(
        min_length=1
    )


class DocumentChunk(BaseModel):

    model_config = ConfigDict(frozen=True)

    chunk_id: str

    document_id: str

    title: str

    version: str

    domain: str

    section_number: str

    section_heading: str

    page_number: int | None = None

    chunk_index: int = Field(ge=0)

    text: str = Field(min_length=1)

    source: str

    document_sha256: str

    synthetic: bool = True

    @property
    def retrieval_text(self):

        return (
            f"{self.document_id} | {self.title}\n"
            f"{self.section_heading}\n"
            f"{self.text}"
        )

    @property
    def citation(self):

        location = (
            f"Page {self.page_number}"
            if self.page_number is not None
            else f"Section {self.section_number}"
        )

        return (
            f"[{self.document_id} v{self.version}, "
            f"{location}: {self.section_heading}]"
        )