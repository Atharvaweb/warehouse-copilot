import logging

from functools import lru_cache
from time import perf_counter

import numpy as np
import torch

from sentence_transformers import CrossEncoder

from backend.app.rag.config import (
    RERANKER_MODEL,
    RERANKER_BATCH_SIZE,
    CPU_THREADS,
    DEVICE,
    FINAL_TOP_K,
)


logger = logging.getLogger(__name__)


class CrossEncoderReranker:

    def __init__(self):

        torch.set_num_threads(CPU_THREADS)

        started = perf_counter()

        self.model = CrossEncoder(
            RERANKER_MODEL,
            device=DEVICE,
            trust_remote_code=False,
        )

        self.load_seconds = (
            perf_counter() - started
        )

        logger.info(
            "Cross-encoder loaded in %.3f seconds",
            self.load_seconds,
        )

    def rerank(
        self,
        query,
        candidates,
        top_k=FINAL_TOP_K,
    ):

        if (
            not isinstance(query, str)
            or not query.strip()
        ):

            raise ValueError(
                "Reranking query cannot be empty"
            )

        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or top_k <= 0
        ):

            raise ValueError(
                "top_k must be a positive integer"
            )

        if not candidates:
            return []

        identifiers = [

            candidate["chunk"].chunk_id

            for candidate in candidates
        ]

        if len(identifiers) != len(set(identifiers)):

            raise ValueError(
                "Duplicate reranking candidates"
            )

        pairs = [

            (
                query,
                candidate["chunk"].retrieval_text,
            )

            for candidate in candidates
        ]

        started = perf_counter()

        with torch.inference_mode():

            scores = self.model.predict(
                pairs,
                batch_size=RERANKER_BATCH_SIZE,
                show_progress_bar=False,
            )

        scores = np.asarray(
            scores,
            dtype=np.float32,
        )

        if scores.shape != (len(candidates),):

            raise RuntimeError(
                "Unexpected reranker score shape"
            )

        if not np.isfinite(scores).all():

            raise RuntimeError(
                "Non-finite reranker scores"
            )

        results = []

        for rank, (candidate, score) in enumerate(
            zip(candidates, scores),
            start=1,
        ):

            result = candidate.copy()

            result["hybrid_rank"] = rank

            result["reranker_score"] = float(score)

            results.append(result)

        results.sort(

            key=lambda result: (

                -result["reranker_score"],

                result["hybrid_rank"],

                result["chunk"].chunk_id,
            )
        )

        for rank, result in enumerate(
            results,
            start=1,
        ):

            result["reranker_rank"] = rank

        logger.info(
            "Reranked %d candidates in %.3f seconds",
            len(candidates),
            perf_counter() - started,
        )

        return results[:top_k]


@lru_cache(maxsize=1)
def get_reranker():

    return CrossEncoderReranker()