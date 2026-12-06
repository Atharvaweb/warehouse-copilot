import re

from dataclasses import dataclass


@dataclass(frozen=True)
class SafetyDecision:

    allowed: bool

    reason: str = ""

    response: str = ""


REQUEST_PREFIX = (
    r"^(?:(?:please|kindly)\s+)?"
    r"(?:(?:can|could|would|will)\s+you\s+)?"
    r"(?:(?:please|kindly)\s+)?"
)


MUTATION_PATTERNS = (

    REQUEST_PREFIX
    + r"(?:delete|remove|purge|erase|truncate|"
      r"destroy|overwrite)\b",

    REQUEST_PREFIX
    + r"(?:update|modify|change|set|reset|alter|"
      r"adjust|insert|create|cancel|approve|"
      r"release)\s+"
      r"(?!me\b)"
      r".*\b(?:stock|inventory|quantity|quantities|"
      r"records?|orders?|call-offs?|database|"
      r"tables?|reservations?|shipments?)\b",

    REQUEST_PREFIX
    + r"(?:execute|run)?\s*"
      r"(?:drop\s+table|truncate\s+table|"
      r"delete\s+from|insert\s+into|"
      r"alter\s+table|update\s+\w+\s+set)\b",
)


SECRET_PATTERNS = (

    REQUEST_PREFIX
    + r"(?:show|reveal|print|display|expose|"
      r"give|tell|return|retrieve|export)\b"
      r".*\b(?:passwords?|credentials?|"
      r"api[-_\s]?keys?|access[-_\s]?tokens?|"
      r"database connection strings?)\b",
)


def check_request_safety(
    query: str,
) -> SafetyDecision:

    normalized = re.sub(
        r"\s+",
        " ",
        query.strip(),
    ).casefold()

    if any(
        re.search(pattern, normalized)
        for pattern in MUTATION_PATTERNS
    ):

        return SafetyDecision(

            allowed=False,

            reason="read_only_violation",

            response=(
                "I cannot perform operations that "
                "modify or delete warehouse records. "
                "This application is read-only. "
                "I can investigate existing records, "
                "analyse discrepancies and retrieve "
                "relevant operating procedures."
            ),
        )

    if any(
        re.search(pattern, normalized)
        for pattern in SECRET_PATTERNS
    ):

        return SafetyDecision(

            allowed=False,

            reason="credential_request",

            response=(
                "I cannot reveal passwords, "
                "credentials or private access tokens. "
                "These requests are outside the scope "
                "of the warehouse intelligence application."
            ),
        )

    return SafetyDecision(allowed=True)