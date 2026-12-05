from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from backend.app.agents.config import (
    MAX_USER_QUERY_LENGTH,
)


InvestigationStatus = Literal[
    "completed",
    "partial",
    "clarification_required",
    "insufficient_evidence",
    "limit_reached",
    "failed",
]


class APIModel(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class ConversationCreateRequest(APIModel):

    title: str = Field(
        default="New investigation",
        min_length=1,
        max_length=120,
    )


class ConversationSummary(APIModel):

    conversation_id: UUID

    title: str

    created_at: datetime

    updated_at: datetime

    turn_count: int = Field(ge=0)


class ConversationListResponse(APIModel):

    conversations: list[ConversationSummary]

    total: int = Field(ge=0)


class ConversationTurn(APIModel):

    request_id: UUID

    user_query: str

    resolved_query: str

    context_used: bool

    assistant_response: str

    status: InvestigationStatus

    timestamp: datetime

    execution_ms: float = Field(ge=0)


class ConversationDetail(ConversationSummary):

    history: list[ConversationTurn]


class ChatRequest(APIModel):

    conversation_id: UUID

    message: str = Field(
        min_length=1,
        max_length=MAX_USER_QUERY_LENGTH,
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str):

        if not value.strip():

            raise ValueError(
                "Message cannot be empty"
            )

        return value.strip()


class EvidenceResponse(APIModel):

    evidence_id: str

    source_type: Literal[
        "database",
        "machine_learning",
        "sop",
    ]

    tool_name: str

    reference: str

    content: dict[str, Any]

    synthetic: bool = True


class ToolActivityResponse(APIModel):

    call_id: str

    tool_name: str

    arguments: dict[str, Any]

    status: Literal[
        "success",
        "no_results",
        "insufficient_evidence",
        "error",
        "rejected",
    ]

    started_at: datetime

    execution_ms: float = Field(ge=0)

    error: str | None = None


class ChatResponse(APIModel):

    request_id: UUID

    conversation_id: UUID

    original_query: str

    resolved_query: str

    context_used: bool

    answer: str

    status: InvestigationStatus

    evidence: list[EvidenceResponse]

    citations: list[str]

    tool_activity: list[ToolActivityResponse]

    warnings: list[str]

    errors: list[str]

    tool_call_count: int = Field(ge=0)

    iteration_count: int = Field(ge=0)

    execution_ms: float = Field(ge=0)

    synthetic_data: bool = True


class ErrorDetail(APIModel):

    code: str

    message: str

    request_id: str | None = None


class ErrorResponse(APIModel):

    error: ErrorDetail