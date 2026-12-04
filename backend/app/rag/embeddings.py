from functools import lru_cache
from time import perf_counter
import logging

import numpy as np
import torch

from sentence_transformers import SentenceTransformer

from backend.app.rag.config import (
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
    EMBEDDING_BATCH_SIZE,
    NORMALIZE_EMBEDDINGS,
    CPU_THREADS,
    DEVICE,
)


logger = logging.getLogger(__name__)


class EmbeddingEngine:

    def __init__(self):

        torch.set_num_threads(CPU_THREADS)

        started = perf_counter()

        self.model = SentenceTransformer(
            EMBEDDING_MODEL,
            device=DEVICE,
            trust_remote_code=False,
        )

        dimension = (
            self.model.get_embedding_dimension()
        )

        if dimension != EMBEDDING_DIMENSION:

            raise RuntimeError(
                f"Unexpected embedding dimension: {dimension}"
            )

        self.load_seconds = (
            perf_counter() - started
        )

        logger.info(
            "Embedding model loaded in %.3f seconds",
            self.load_seconds,
        )

    def embed_texts(self, texts):

        if not texts:

            raise ValueError(
                "Cannot embed empty text collection"
            )

        if any(
            not isinstance(text, str)
            or not text.strip()
            for text in texts
        ):

            raise ValueError(
                "Embedding inputs must contain non-empty text"
            )

        token_lengths = [

            len(
                self.model.tokenizer.encode(
                    text,
                    add_special_tokens=True,
                    truncation=False,
                )
            )

            for text in texts
        ]

        if max(token_lengths) > self.model.max_seq_length:

            raise ValueError(
                "Embedding input exceeds model token limit. "
                "Split the document or shorten the query."
            )

        started = perf_counter()

        with torch.inference_mode():

            embeddings = self.model.encode(
                texts,
                batch_size=EMBEDDING_BATCH_SIZE,
                normalize_embeddings=NORMALIZE_EMBEDDINGS,
                convert_to_numpy=True,
                show_progress_bar=False,
            )

        embeddings = np.ascontiguousarray(
            embeddings,
            dtype=np.float32,
        )

        expected_shape = (
            len(texts),
            EMBEDDING_DIMENSION,
        )

        if embeddings.shape != expected_shape:

            raise RuntimeError(
                "Unexpected embedding matrix shape"
            )

        if not np.isfinite(embeddings).all():

            raise RuntimeError(
                "Non-finite embedding values detected"
            )

        if NORMALIZE_EMBEDDINGS:

            norms = np.linalg.norm(
                embeddings,
                axis=1,
            )

            if not np.allclose(
                norms,
                1.0,
                atol=1e-5,
            ):

                raise RuntimeError(
                    "Embedding normalization failed"
                )

        logger.info(
            "Embedded %d texts in %.3f seconds",
            len(texts),
            perf_counter() - started,
        )

        return embeddings

    def embed_documents(self, chunks):

        return self.embed_texts([
            chunk.retrieval_text
            for chunk in chunks
        ])

    def embed_query(self, query):

        return self.embed_texts([query])


@lru_cache(maxsize=1)
def get_embedding_engine():

    return EmbeddingEngine()