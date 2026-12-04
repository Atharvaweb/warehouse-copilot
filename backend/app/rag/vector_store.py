import hashlib
import json

from pathlib import Path

import faiss
import numpy as np

from backend.app.rag.config import (
    INDEX_DIR,
    INDEX_VERSION,
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
    NORMALIZE_EMBEDDINGS,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    CPU_THREADS,
    DENSE_TOP_K,
)

from backend.app.rag.document import DocumentChunk


def sha256_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def serialize_chunks(chunks):

    return json.dumps(

        [
            chunk.model_dump(mode="json")
            for chunk in chunks
        ],

        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),

    ).encode("utf-8")


def chunk_fingerprint(chunks):

    return hashlib.sha256(
        serialize_chunks(chunks)
    ).hexdigest()


class FaissVectorStore:

    def __init__(self, index, chunks):

        self.index = index

        self.chunks = tuple(chunks)

        self.validate()

    def validate(self):

        if not self.chunks:

            raise ValueError(
                "Vector store cannot be empty"
            )

        if self.index.d != EMBEDDING_DIMENSION:

            raise ValueError(
                "FAISS dimension mismatch"
            )

        if self.index.ntotal != len(self.chunks):

            raise ValueError(
                "FAISS vector and chunk count mismatch"
            )

        if not isinstance(
            self.index,
            faiss.IndexFlatIP,
        ):

            raise ValueError(
                "Unexpected FAISS index type"
            )

        identifiers = [
            chunk.chunk_id
            for chunk in self.chunks
        ]

        if len(identifiers) != len(set(identifiers)):

            raise ValueError(
                "Duplicate chunk IDs in vector store"
            )

        if not all(
            chunk.synthetic
            for chunk in self.chunks
        ):

            raise ValueError(
                "Non-synthetic document detected"
            )

    @classmethod
    def build(cls, chunks, embeddings):

        if not chunks:

            raise ValueError(
                "Cannot build empty vector index"
            )

        if not NORMALIZE_EMBEDDINGS:

            raise ValueError(
                "This index requires normalized embeddings"
            )

        embeddings = np.ascontiguousarray(
            embeddings,
            dtype=np.float32,
        )

        if embeddings.shape != (
            len(chunks),
            EMBEDDING_DIMENSION,
        ):

            raise ValueError(
                "Embedding and chunk shape mismatch"
            )

        if not np.isfinite(embeddings).all():

            raise ValueError(
                "Invalid embedding values"
            )

        if not np.allclose(
            np.linalg.norm(embeddings, axis=1),
            1.0,
            atol=1e-5,
        ):

            raise ValueError(
                "Embeddings must be normalized"
            )

        faiss.omp_set_num_threads(CPU_THREADS)

        index = faiss.IndexFlatIP(
            EMBEDDING_DIMENSION
        )

        index.add(embeddings)

        return cls(index, chunks)

    def search(
        self,
        query_embedding,
        top_k=DENSE_TOP_K,
        domain=None,
        document_id=None,
    ):

        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or top_k <= 0
        ):

            raise ValueError(
                "top_k must be a positive integer"
            )

        query_embedding = np.ascontiguousarray(
            query_embedding,
            dtype=np.float32,
        )

        if query_embedding.shape != (
            1,
            EMBEDDING_DIMENSION,
        ):

            raise ValueError(
                "Invalid query embedding shape"
            )

        if not np.isfinite(query_embedding).all():

            raise ValueError(
                "Invalid query embedding values"
            )

        if not np.allclose(
            np.linalg.norm(query_embedding, axis=1),
            1.0,
            atol=1e-5,
        ):

            raise ValueError(
                "Query embedding must be normalized"
            )

        # The corpus is small, so retrieve all
        # candidates before applying metadata filters.

        scores, indices = self.index.search(
            query_embedding,
            self.index.ntotal,
        )

        results = []

        for score, index in zip(
            scores[0],
            indices[0],
        ):

            if index < 0:
                continue

            chunk = self.chunks[int(index)]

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

                "dense_score": float(
                    np.clip(score, -1.0, 1.0)
                ),
            })

        # Stable secondary sorting for tied scores.

        results.sort(
            key=lambda result: (
                -result["dense_score"],
                result["chunk"].chunk_id,
            )
        )

        return results[:top_k]

    def save(self, directory: Path = INDEX_DIR):

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        vectors_path = directory / "vectors.faiss"

        chunks_path = directory / "chunks.json"

        manifest_path = directory / "manifest.json"

        temporary_vectors = (
            directory / "vectors.faiss.tmp"
        )

        temporary_chunks = (
            directory / "chunks.json.tmp"
        )

        temporary_manifest = (
            directory / "manifest.json.tmp"
        )

        faiss.write_index(
            self.index,
            str(temporary_vectors),
        )

        temporary_chunks.write_bytes(
            serialize_chunks(self.chunks)
        )

        manifest = {

            "index_version": INDEX_VERSION,

            "index_type": "IndexFlatIP",

            "embedding_model": EMBEDDING_MODEL,

            "embedding_dimension":
                EMBEDDING_DIMENSION,

            "normalized_embeddings":
                NORMALIZE_EMBEDDINGS,

            "chunk_size": CHUNK_SIZE,

            "chunk_overlap": CHUNK_OVERLAP,

            "total_chunks": len(self.chunks),

            "total_vectors": self.index.ntotal,

            "corpus_sha256":
                chunk_fingerprint(self.chunks),

            "vectors_sha256":
                sha256_file(temporary_vectors),

            "chunks_sha256":
                sha256_file(temporary_chunks),
        }

        temporary_manifest.write_text(
            json.dumps(manifest, indent=4),
            encoding="utf-8",
        )

        temporary_vectors.replace(vectors_path)

        temporary_chunks.replace(chunks_path)

        # Publish the manifest last.
        temporary_manifest.replace(manifest_path)

        return manifest

    @classmethod
    def load(
        cls,
        directory: Path = INDEX_DIR,
        expected_chunks=None,
    ):

        vectors_path = directory / "vectors.faiss"

        chunks_path = directory / "chunks.json"

        manifest_path = directory / "manifest.json"

        manifest = json.loads(
            manifest_path.read_text(
                encoding="utf-8"
            )
        )

        expected_configuration = {

            "index_version": INDEX_VERSION,

            "index_type": "IndexFlatIP",

            "embedding_model": EMBEDDING_MODEL,

            "embedding_dimension":
                EMBEDDING_DIMENSION,

            "normalized_embeddings":
                NORMALIZE_EMBEDDINGS,

            "chunk_size": CHUNK_SIZE,

            "chunk_overlap": CHUNK_OVERLAP,
        }

        for key, expected in (
            expected_configuration.items()
        ):

            if manifest.get(key) != expected:

                raise RuntimeError(
                    f"Index configuration mismatch: {key}"
                )

        if (
            sha256_file(vectors_path)
            != manifest["vectors_sha256"]
        ):

            raise RuntimeError(
                "FAISS index integrity check failed"
            )

        if (
            sha256_file(chunks_path)
            != manifest["chunks_sha256"]
        ):

            raise RuntimeError(
                "Chunk metadata integrity check failed"
            )

        raw_chunks = json.loads(
            chunks_path.read_text(
                encoding="utf-8"
            )
        )

        chunks = [

            DocumentChunk.model_validate(record)

            for record in raw_chunks
        ]

        if (
            chunk_fingerprint(chunks)
            != manifest["corpus_sha256"]
        ):

            raise RuntimeError(
                "Corpus fingerprint mismatch"
            )

        if expected_chunks is not None:

            if (
                chunk_fingerprint(expected_chunks)
                != manifest["corpus_sha256"]
            ):

                raise RuntimeError(
                    "Stale retrieval index. Rebuild required."
                )

        # Load only trusted, locally generated indexes.

        faiss.omp_set_num_threads(CPU_THREADS)

        index = faiss.read_index(
            str(vectors_path)
        )

        store = cls(index, chunks)

        if (
            len(store.chunks)
            != manifest["total_chunks"]
            or store.index.ntotal
            != manifest["total_vectors"]
        ):

            raise RuntimeError(
                "Persisted index count mismatch"
            )

        return store