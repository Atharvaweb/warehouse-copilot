import logging

from time import perf_counter

from backend.app.schemas.rag import (
    SOPRetrievalInput,
)

from backend.app.rag.config import (
    DEFAULT_RETRIEVAL_MODE,
    HYBRID_TOP_K,
)

from backend.app.rag.retriever import (
    get_warehouse_retriever,
)

from backend.app.rag.relevance import (
    apply_relevance_gate,
)


logger = logging.getLogger(__name__)


def retrieve_sop_evidence(
    request: SOPRetrievalInput,
):

    started = perf_counter()

    retriever = get_warehouse_retriever()

    # Retrieve a consistent candidate set
    # before applying the relevance policy.

    raw_result = retriever.retrieve(

        request.query,

        mode=DEFAULT_RETRIEVAL_MODE,

        top_k=max(
            request.top_k,
            5,
        ),

        domain=request.domain,

        document_id=request.document_id,
    )

    result = apply_relevance_gate(
        raw_result
    )

    result["evidence"] = (
        result["evidence"][:request.top_k]
    )

    result["result_count"] = len(
        result["evidence"]
    )

    result["tool_name"] = (
        "warehouse_sop_retrieval"
    )

    result["knowledge_base_type"] = (
        "SYNTHETIC_WAREHOUSE_SOPS"
    )

    result["interpretation_notes"] = [

        "All retrieved documents are fictional "
        "demonstration procedures.",

        "Retrieved passages are candidate evidence, "
        "not independently verified answers.",

        "Relevance scores are ranking scores, "
        "not calibrated confidence probabilities.",

        "A successful retrieval does not authorise "
        "physical warehouse activities or stock changes.",

        "Actual workplace decisions require approved "
        "site procedures and competent personnel.",
    ]

    result["execution_ms"] = round(

        (perf_counter() - started) * 1000,

        3,
    )

    logger.info(

        "SOP retrieval completed | status=%s | "
        "results=%d | latency_ms=%.3f",

        result["status"],

        result["result_count"],

        result["execution_ms"],
    )

    return result