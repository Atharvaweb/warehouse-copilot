from backend.app.rag.config import (
    DENSE_TOP_K,
    BM25_TOP_K,
    HYBRID_TOP_K,
    RRF_K,
    DENSE_WEIGHT,
    BM25_WEIGHT,
)


def reciprocal_rank_fusion(
    dense_results,
    bm25_results,
    top_k=HYBRID_TOP_K,
    k=RRF_K,
):

    if k <= 0:

        raise ValueError(
            "RRF constant must be positive"
        )

    if (
        isinstance(top_k, bool)
        or not isinstance(top_k, int)
        or top_k <= 0
    ):

        raise ValueError(
            "top_k must be a positive integer"
        )

    candidates = {}

    rankings = [

        (
            "dense",
            dense_results,
            DENSE_WEIGHT,
        ),

        (
            "bm25",
            bm25_results,
            BM25_WEIGHT,
        ),
    ]

    for method, results, weight in rankings:

        seen = set()

        for rank, result in enumerate(
            results,
            start=1,
        ):

            chunk = result["chunk"]

            chunk_id = chunk.chunk_id

            if chunk_id in seen:

                raise ValueError(
                    "Duplicate chunk in retrieval ranking"
                )

            seen.add(chunk_id)

            if chunk_id not in candidates:

                candidates[chunk_id] = {

                    "chunk": chunk,

                    "dense_rank": None,

                    "bm25_rank": None,

                    "dense_score": None,

                    "bm25_score": None,

                    "rrf_score": 0.0,
                }

            candidate = candidates[chunk_id]

            if candidate["chunk"] != chunk:

                raise ValueError(
                    "Conflicting chunk metadata"
                )

            candidate[f"{method}_rank"] = rank

            candidate[f"{method}_score"] = (
                result[f"{method}_score"]
            )

            candidate["rrf_score"] += (
                weight / (k + rank)
            )

    results = list(candidates.values())

    results.sort(

        key=lambda result: (

            -result["rrf_score"],

            result["chunk"].chunk_id,
        )
    )

    return results[:top_k]


class HybridRetriever:

    def __init__(
        self,
        vector_store,
        keyword_index,
        embedding_engine,
    ):

        vector_ids = [

            chunk.chunk_id

            for chunk in vector_store.chunks
        ]

        keyword_ids = [

            chunk.chunk_id

            for chunk in keyword_index.chunks
        ]

        if vector_ids != keyword_ids:

            raise ValueError(
                "Dense and keyword corpus mismatch"
            )

        self.vector_store = vector_store

        self.keyword_index = keyword_index

        self.embedding_engine = embedding_engine

    def search(
        self,
        query,
        top_k=HYBRID_TOP_K,
        domain=None,
        document_id=None,
    ):

        if (
            not isinstance(query, str)
            or not query.strip()
        ):

            raise ValueError(
                "Search query cannot be empty"
            )

        query_embedding = (
            self.embedding_engine.embed_query(
                query
            )
        )

        dense_results = self.vector_store.search(

            query_embedding,

            top_k=DENSE_TOP_K,

            domain=domain,

            document_id=document_id,
        )

        bm25_results = self.keyword_index.search(

            query,

            top_k=BM25_TOP_K,

            domain=domain,

            document_id=document_id,
        )

        return reciprocal_rank_fusion(

            dense_results,

            bm25_results,

            top_k=top_k,
        )