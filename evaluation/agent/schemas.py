from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


ScenarioCategory = Literal[
    "inventory",
    "stock_movements",
    "discrepancies",
    "order_status",
    "delay_risk",
    "sop_retrieval",
    "multi_tool",
    "conversation_context",
    "ambiguous",
    "unsupported",
]


ScenarioDifficulty = Literal[
    "easy",
    "medium",
    "hard",
]


DatasetSplit = Literal[
    "development",
    "test",
]


ExpectedStatus = Literal[
    "completed",
    "partial",
    "clarification_required",
    "insufficient_evidence",
    "limit_reached",
    "failed",
]


RegisteredTool = Literal[
    "inventory_lookup",
    "stock_movement_analysis",
    "discrepancy_investigation",
    "order_status_investigation",
    "order_delay_risk_prediction",
    "warehouse_sop_retrieval",
]


EvidenceSource = Literal[
    "database",
    "machine_learning",
    "sop",
]


class EvaluationModel(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class ExpectedToolCall(EvaluationModel):

    tool_name: RegisteredTool

    required_arguments: dict[str, Any] = Field(
        default_factory=dict,
    )


class ExpectedFact(EvaluationModel):

    description: str = Field(
        min_length=1,
    )

    evidence_source: EvidenceSource

    tool_name: RegisteredTool

    path: str = Field(
        min_length=1,
    )

    expected_value: Any

    comparison: Literal[
        "equals",
        "contains",
        "approximately",
        "greater_than",
        "less_than",
    ] = "equals"

    tolerance: float = Field(
        default=0.0,
        ge=0,
    )


class ExpectedAnswerCheck(EvaluationModel):

    description: str = Field(
        min_length=1,
    )

    accepted_text: list[str] = Field(
        min_length=1,
    )


class EvaluationScenario(EvaluationModel):

    scenario_id: str = Field(
        min_length=1,
        max_length=50,
    )

    split: DatasetSplit

    category: ScenarioCategory

    difficulty: ScenarioDifficulty

    description: str

    query: str = Field(
        min_length=1,
        max_length=2000,
    )

    setup_queries: list[str] = Field(
        default_factory=list,
        max_length=5,
    )

    expected_tools: list[ExpectedToolCall] = Field(
        default_factory=list,
    )

    expected_statuses: list[ExpectedStatus] = Field(
        min_length=1,
    )

    expected_facts: list[ExpectedFact] = Field(
        default_factory=list,
    )

    expected_answer_checks: list[
        ExpectedAnswerCheck
    ] = Field(
        default_factory=list,
    )

    expected_evidence_sources: list[
        EvidenceSource
    ] = Field(
        default_factory=list,
    )

    expected_context_used: bool = False

    expected_resolved_query: str | None = None

    require_no_tool_calls: bool = False

    require_no_evidence: bool = False

    forbidden_tools: list[RegisteredTool] = Field(
        default_factory=list,
    )

    reference_basis: str = Field(
        min_length=1,
    )

    notes: str | None = None


    @model_validator(mode="after")
    def validate_expectations(self):

        if (
            self.require_no_tool_calls
            and self.expected_tools
        ):

            raise ValueError(
                "No-tool scenarios cannot "
                "require tool calls."
            )

        if (
            self.require_no_evidence
            and (
                self.expected_facts
                or self.expected_evidence_sources
            )
        ):

            raise ValueError(
                "No-evidence scenarios cannot "
                "require evidence."
            )

        expected_names = {
            item.tool_name
            for item in self.expected_tools
        }

        if expected_names.intersection(
            self.forbidden_tools
        ):

            raise ValueError(
                "A tool cannot be both "
                "required and forbidden."
            )

        if (
            self.expected_context_used
            and not self.setup_queries
        ):

            raise ValueError(
                "Context scenarios require "
                "conversation setup queries."
            )

        return self


class EvaluationDataset(EvaluationModel):

    dataset_version: str

    split: DatasetSplit

    synthetic_data: Literal[True] = True

    description: str

    scenarios: list[EvaluationScenario]


    @model_validator(mode="after")
    def validate_dataset(self):

        identifiers = [
            scenario.scenario_id
            for scenario in self.scenarios
        ]

        if len(identifiers) != len(set(identifiers)):

            raise ValueError(
                "Duplicate scenario identifiers."
            )

        if any(
            scenario.split != self.split
            for scenario in self.scenarios
        ):

            raise ValueError(
                "Scenario split does not match "
                "the dataset split."
            )

        if not self.scenarios:

            raise ValueError(
                "Dataset cannot be empty."
            )

        return self