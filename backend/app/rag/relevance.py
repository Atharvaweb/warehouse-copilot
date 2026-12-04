import math

from backend.app.rag.config import (
    DEFAULT_RETRIEVAL_MODE,
    RERANKER_RELEVANCE_THRESHOLD,
    RETRIEVAL_POLICY_VERSION,
)


def apply_relevance_gate(result):

    if result["mode"] != DEFAULT_RETRIEVAL_MODE:

        raise ValueError(
            "Relevance gate requires the selected retrieval mode"
        )

    evidence = result["evidence"]

    output = result.copy()

    top_score = None

    accepted = False

    if not evidence:

        reason = "NO_MATCHING_EVIDENCE"

    else:

        top_score = evidence[0]["scores"][
            "reranker_score"
        ]

        if (
            top_score is None
            or not math.isfinite(top_score)
        ):

            raise RuntimeError(
                "Invalid relevance score"
            )

        accepted = (
            top_score >= RERANKER_RELEVANCE_THRESHOLD
        )

        reason = (

            "RELEVANCE_THRESHOLD_MET"

            if accepted

            else "INSUFFICIENT_RELEVANCE"
        )

    output["relevance_gate"] = {

        "policy_version": RETRIEVAL_POLICY_VERSION,

        "accepted": accepted,

        "top_score": top_score,

        "threshold":
            RERANKER_RELEVANCE_THRESHOLD,

        "reason": reason,
    }

    output["candidate_count"] = len(evidence)

    if not accepted:

        output["status"] = (

            "no_results"

            if not evidence

            else "insufficient_evidence"
        )

        output["evidence"] = []

        output["result_count"] = 0

        output["message"] = (
            "The synthetic warehouse knowledge base "
            "does not provide sufficiently relevant "
            "evidence to support this request."
        )

    else:

        output["message"] = (
            "Candidate operational evidence retrieved. "
            "Each passage must still be checked "
            "for actual support of the requested answer."
        )

    return output