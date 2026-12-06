import re

from dataclasses import dataclass


ALL_TOOLS = (
    "inventory_lookup",
    "stock_movement_analysis",
    "discrepancy_investigation",
    "order_status_investigation",
    "order_delay_risk_prediction",
    "warehouse_sop_retrieval",
)


ENTITY_PATTERNS = {

    "discrepancy_references":
        r"\bSYN-DISC-SYN-CC-\d{8}-\d{3}\b",

    "call_off_numbers":
        r"\bSYN-CO-\d{8}\b",

    "skus":
        r"\bSYN-[A-Z0-9]+-\d{5}\b",

    "warehouse_codes":
        r"\bSYN-WH-\d{3}\b",

    "document_ids":
        r"\bSOP-[A-Z]{3}-\d{3}\b",

    "movement_references":
        r"\bSYN-MOV-\d{9}\b",
}


INTENT_PATTERNS = {

    "inventory_lookup": (
        r"\binventory\b",
        r"\bphysical stock\b",
        r"\bavailable stock\b",
        r"\bstock availability\b",
        r"\bavailable quantity\b",
        r"\bavailable to pick\b",
        r"\bstock levels?\b",
        r"\bon.hand quantity\b",
    ),

    "stock_movement_analysis": (
        r"\bstock movements?\b",
        r"\bmovement history\b",
        r"\btransaction history\b",
        r"\bmovement records?\b",
        r"\bmaterial movements?\b",
        r"\bmovement transactions?\b",
    ),

    "discrepancy_investigation": (
        r"\bdiscrepanc(?:y|ies)\b",
        r"\bvariance\b",
        r"\bstock mismatch\b",
        r"\bcount mismatch\b",
        r"\bcount difference\b",
        r"\broot causes?\b",
    ),

    "order_status_investigation": (
        r"\border status\b",
        r"\bfulfilment\b",
        r"\bfulfillment\b",
        r"\btrack\b.*\border\b",
        r"\bstatus of\b.*\border\b",
        r"\bdispatch progress\b",
        r"\ballocation progress\b",
        r"\bpicking progress\b",
    ),

    "order_delay_risk_prediction": (
        r"\bdelay risk\b",
        r"\brisk of delay\b",
        r"\blikelihood\b.*\bdelay\b",
        r"\bprobability\b.*\bdelay\b",
        r"\bpredict\b.*\bdelay\b",
        r"\brisk\b.*\blate delivery\b",
    ),

    "warehouse_sop_retrieval": (
        r"\bsop\b",
        r"\boperating procedures?\b",
        r"\bwarehouse procedures?\b",
        r"\bstandard operating procedures?\b",
        r"\bwhat is the procedure\b",
        r"\bexplain the procedure\b",
        r"\bprocedure for\b",
    ),
}


PROCEDURAL_REQUEST = re.compile(
    r"^(?:please\s+)?"
    r"(?:explain|describe|outline|"
    r"what is|what are|what does|"
    r"how should|how do|how to|which)"
    r"\b.*\b(?:sop|procedures?|"
    r"guidelines?|instructions?)\b",
    re.IGNORECASE,
)


COMPLEX_REQUEST = re.compile(
    r"\b(?:compare|correlate|optimise|optimize|"
    r"recommend|forecast|why|causal|"
    r"trade.off|what if)\b",
    re.IGNORECASE,
)


COMPOSITE_REQUEST = re.compile(
    r"\b(?:and also|also|then|as well as)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class OperationalEntities:

    skus: tuple[str, ...] = ()

    call_off_numbers: tuple[str, ...] = ()

    discrepancy_references: tuple[str, ...] = ()

    warehouse_codes: tuple[str, ...] = ()

    document_ids: tuple[str, ...] = ()

    movement_references: tuple[str, ...] = ()


@dataclass(frozen=True)
class IntentAnalysis:

    entities: OperationalEntities

    matched_tools: tuple[str, ...]

    candidate_tools: tuple[str, ...]

    confidence: str

    reason: str


def extract_entities(query):

    matches = {}

    for name, pattern in ENTITY_PATTERNS.items():

        values = re.findall(
            pattern,
            query,
            flags=re.IGNORECASE,
        )

        matches[name] = tuple(
            dict.fromkeys(
                value.upper()
                for value in values
            )
        )

    return OperationalEntities(**matches)


def analyze_intent(query: str):

    if not isinstance(query, str):

        raise ValueError(
            "Query must be a string"
        )

    normalized = re.sub(
        r"\s+",
        " ",
        query.strip(),
    ).casefold()

    if not normalized:

        raise ValueError(
            "Query cannot be empty"
        )

    entities = extract_entities(query)

    matched = set()

    for tool_name, patterns in (
        INTENT_PATTERNS.items()
    ):

        if any(
            re.search(pattern, normalized)
            for pattern in patterns
        ):

            matched.add(tool_name)

    if entities.discrepancy_references:

        matched.add(
            "discrepancy_investigation"
        )

    if entities.movement_references:

        matched.add(
            "stock_movement_analysis"
        )

    if entities.document_ids:

        matched.add(
            "warehouse_sop_retrieval"
        )

    ordered_matches = tuple(

        name for name in ALL_TOOLS

        if name in matched
    )

    # Retain flexible planning when the request
    # appears analytical, comparative or uncertain.

    if COMPLEX_REQUEST.search(normalized):

        return IntentAnalysis(

            entities=entities,

            matched_tools=ordered_matches,

            candidate_tools=ALL_TOOLS,

            confidence="low",

            reason=(
                "Complex analytical request; "
                "retain unrestricted read-only "
                "tool planning"
            ),
        )

    procedural_only = (

        PROCEDURAL_REQUEST.search(normalized)

        and not entities.skus

        and not entities.call_off_numbers

        and not entities.discrepancy_references

        and not entities.movement_references

        and not COMPOSITE_REQUEST.search(
            normalized
        )
    )

    if procedural_only:

        return IntentAnalysis(

            entities=entities,

            matched_tools=ordered_matches,

            candidate_tools=(
                "warehouse_sop_retrieval",
            ),

            confidence="high",

            reason="Explicit procedural request",
        )

    if not ordered_matches:

        return IntentAnalysis(

            entities=entities,

            matched_tools=(),

            candidate_tools=ALL_TOOLS,

            confidence="low",

            reason=(
                "No reliable operational intent "
                "identified"
            ),
        )

    # Do not narrow mixed procedural and
    # operational investigations prematurely.

    if (

        "warehouse_sop_retrieval"
        in ordered_matches

        and len(ordered_matches) > 1
    ):

        return IntentAnalysis(

            entities=entities,

            matched_tools=ordered_matches,

            candidate_tools=ALL_TOOLS,

            confidence="low",

            reason=(
                "Mixed procedural and operational "
                "request"
            ),
        )

    return IntentAnalysis(

        entities=entities,

        matched_tools=ordered_matches,

        candidate_tools=ordered_matches,

        confidence=(
            "high"
            if len(ordered_matches) == 1
            else "medium"
        ),

        reason=(
            "Recognised operational intent "
            "and relevant tool candidates"
        ),
    )
