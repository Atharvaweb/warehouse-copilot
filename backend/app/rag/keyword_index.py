import re

import numpy as np

from rank_bm25 import BM25Okapi

from backend.app.rag.config import (
    BM25_TOP_K,
)


TOKEN_PATTERN = re.compile(
    r"[a-z0-9]+(?:[-_][a-z0-9]+)*"
)


def tokenize(text):

    tokens = []

    for match in TOKEN_PATTERN.findall(
        text.lower()
    ):

        tokens.append(match)

        # Preserve operational identifiers while
        # also making their components searchable.

        if "-" in match or "_" in match:

            tokens.extend(
                re.split(r"[-_]", match)
            )

    return tokens


class BM25KeywordIndex:

    def __init__(self, chunks):

        if not chunks:

            raise ValueError(
                "Keyword index cannot be empty"
            )

        self.chunks = tuple(chunks)

        identifiers = [
            chunk.chunk_id
            for chunk in self.chunks
        ]

        if len(identifiers) != len(set(identifiers)):

            raise ValueError(
                "Duplicate keyword index chunk IDs"
            )

        self.tokenized_corpus = [

            tokenize(chunk.retrieval_text)

            for chunk in self.chunks
        ]

        if any(
            not tokens
            for tokens in self.tokenized_corpus
        ):

            raise ValueError(
                "Empty tokenized document"
            )

        self.index = BM25Okapi(
            self.tokenized_corpus
        )

    def search(
        self,
        query,
        top_k=BM25_TOP_K,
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

        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or top_k <= 0
        ):

            raise ValueError(
                "top_k must be a positive integer"
            )

        query_tokens = list(
            dict.fromkeys(tokenize(query))
        )

        if not query_tokens:

            return []

        scores = self.index.get_scores(
            query_tokens
        )

        if not np.isfinite(scores).all():

            raise RuntimeError(
                "Non-finite BM25 scores"
            )

        results = []

        for index, score in enumerate(scores):

            # Exclude candidates without positive
            # keyword relevance in this corpus.

            if score <= 0:

                continue

            chunk = self.chunks[index]

            if (
                domain is not None
                and chunk.domain != domain
            ):

                continue

            if (
                document_id is not None
                and chunk.document_id != document_id
            ):

                continue

            results.append({

                "chunk": chunk,

                "bm25_score": float(score),
            })

        results.sort(

            key=lambda result: (

                -result["bm25_score"],

                result["chunk"].chunk_id,
            )
        )

        return results[:top_k]