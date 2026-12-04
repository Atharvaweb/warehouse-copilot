import re

from functools import lru_cache
from time import perf_counter

from backend.app.rag.config import (
    FINAL_TOP_K,
    HYBRID_TOP_K,
    MAX_QUERY_LENGTH,
    MAX_RETURNED_CHUNKS,
    DOCUMENT_DOMAINS,
    INDEX_VERSION,
)

from backend.app.rag.loader import (
    load_knowledge_base,
)

from backend.app.rag.chunker import (
    chunk_knowledge_base,
)

from backend.app.rag.embeddings import (
    get_embedding_engine,
)

from backend.app.rag.vector_store import (
    FaissVectorStore,
)

from backend.app.rag.keyword_index import (
    BM25KeywordIndex,
)

from backend.app.rag.hybrid import (
    HybridRetriever,
)

from backend.app.rag.reranker import (
    get_reranker,
)


SUPPORTED_MODES = {
    "dense",
    "bm25",
    "hybrid",
    "hybrid_rerank",
}

DOCUMENT_ID_PATTERN = re.compile(
    r"\bSOP-[A-Z]{3}-[0-9]{3}\b",
    re.IGNORECASE,
)


class WarehouseRetriever:

    def __init__(self):

        started = perf_counter()

        documents = load_knowledge_base()

        chunks = chunk_knowledge_base(documents)

        self.vector_store = FaissVectorStore.load(
            expected_chunks=chunks,
        )

        self.keyword_index = BM25KeywordIndex(
            chunks
        )

        self.document_ids = {

            chunk.document_id

            for chunk in chunks
        }

        self.initialization_seconds = (
            perf_counter() - started
        )

    def retrieve(
        self,
        query,
        mode="hybrid_rerank",
        top_k=FINAL_TOP_K,
        domain=None,
        document_id=None,
    ):

        started = perf_counter()

        if (
            not isinstance(query, str)
            or not query.strip()
        ):

            raise ValueError(
                "Retrieval query cannot be empty"
            )

        query = query.strip()

        if len(query) > MAX_QUERY_LENGTH:

            raise ValueError(
                "Retrieval query exceeds maximum length"
            )

        if mode not in SUPPORTED_MODES:

            raise ValueError(
                f"Unsupported retrieval mode: {mode}"
            )

        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or not 1 <= top_k <= MAX_RETURNED_CHUNKS
        ):

            raise ValueError(
                "Invalid retrieval top_k"
            )

        if domain is not None:

            domain = domain.strip().upper()

            if domain not in DOCUMENT_DOMAINS:

                raise ValueError(
                    f"Unknown document domain: {domain}"
                )

        if document_id is not None:

            document_id = document_id.strip().upper()

            if not DOCUMENT_ID_PATTERN.fullmatch(
                document_id
            ):

                raise ValueError(
                    "Invalid document identifier"
                )

        mentioned_ids = set(

            match.upper()

            for match in DOCUMENT_ID_PATTERN.findall(
                query
            )
        )

        # A single explicit SOP reference is treated
        # as an exact document filter.

        if len(mentioned_ids) == 1:

            mentioned_id = next(iter(mentioned_ids))

            if (
                document_id is not None
                and document_id != mentioned_id
            ):

                raise ValueError(
                    "Conflicting document identifiers"
                )

            document_id = mentioned_id

        filters = {

            "domain": domain,

            "document_id": document_id,
        }

        if (
            document_id is not None
            and document_id not in self.document_ids
        ):

            results = []

        elif (
            document_id is not None
            and domain is not None
            and document_id.split("-")[1] != domain
        ):

            results = []

        elif mode == "bm25":

            results = self.keyword_index.search(
                query,
                top_k=top_k,
                **filters,
            )

        elif mode == "dense":

            embedding = (
                get_embedding_engine()
                .embed_query(query)
            )

            results = self.vector_store.search(
                embedding,
                top_k=top_k,
                **filters,
            )

        else:

            hybrid = HybridRetriever(

                self.vector_store,

                self.keyword_index,

                get_embedding_engine(),
            )

            candidates = hybrid.search(

                query,

                top_k=max(
                    top_k,
                    HYBRID_TOP_K,
                ),

                **filters,
            )

            if mode == "hybrid_rerank" and candidates:

                results = get_reranker().rerank(
                    query,
                    candidates,
                    top_k=top_k,
                )

            else:

                results = candidates[:top_k]

        evidence = []

        for rank, result in enumerate(
            results,
            start=1,
        ):

            chunk = result["chunk"]

            scores = {

                key: result.get(key)

                for key in (

                    "dense_score",
                    "bm25_score",
                    "rrf_score",
                    "reranker_score",
                )
            }

            rankings = {

                key: result.get(key)

                for key in (

                    "dense_rank",
                    "bm25_rank",
                    "hybrid_rank",
                    "reranker_rank",
                )
            }

            evidence.append({

                "rank": rank,

                "chunk_id": chunk.chunk_id,

                "document_id": chunk.document_id,

                "title": chunk.title,

                "version": chunk.version,

                "domain": chunk.domain,

                "section_number":
                    chunk.section_number,

                "section_heading":
                    chunk.section_heading,

                "page_number": chunk.page_number,

                "source": chunk.source,

                "citation": chunk.citation,

                "text": chunk.text,

                "document_sha256":
                    chunk.document_sha256,

                "scores": scores,

                "retrieval_ranks": rankings,

                "synthetic": chunk.synthetic,
            })

        return {

            "query": query,

            "mode": mode,

            "index_version": INDEX_VERSION,

            "filters": filters,

            "status":
                "success"
                if evidence
                else "no_results",

            "result_count": len(evidence),

            "evidence": evidence,

            "retrieval_latency_ms": round(
                (perf_counter() - started) * 1000,
                3,
            ),

            "synthetic_knowledge_base": True,
        }


@lru_cache(maxsize=1)
def get_warehouse_retriever():

    return WarehouseRetriever()