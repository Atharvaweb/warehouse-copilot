from backend.app.schemas.rag import (
    SOPRetrievalInput,
)

from backend.app.services.sop import (
    retrieve_sop_evidence,
)

from backend.app.rag.config import (
    FINAL_TOP_K,
)


def warehouse_sop_retrieval(
    query: str,
    top_k: int = FINAL_TOP_K,
    domain: str | None = None,
    document_id: str | None = None,
) -> dict:
    """
    Retrieve evidence from synthetic warehouse
    standard operating procedures.

    Supports inbound receiving, quality holds,
    storage, inventory control, stock discrepancies,
    customer call-offs, allocations, picking,
    dispatch, delivery confirmation and escalation.

    Returns versioned source citations, relevant
    passages, retrieval scores and an evidence
    acceptance decision.

    This tool is read-only and does not authorise
    operational actions.
    """

    request = SOPRetrievalInput(

        query=query,

        top_k=top_k,

        domain=domain,

        document_id=document_id,
    )

    return retrieve_sop_evidence(
        request
    )