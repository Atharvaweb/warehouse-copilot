import json

from time import perf_counter

import numpy as np

from backend.app.rag.config import (
    INDEX_DIR,
    REPORT_DIR,
    EMBEDDING_DIMENSION,
    ensure_rag_directories,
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


def main():

    started = perf_counter()

    ensure_rag_directories()

    documents = load_knowledge_base()

    chunks = chunk_knowledge_base(documents)

    print("\n========== INDEX BUILD ==========")

    print("Documents:", len(documents))

    print("Chunks:", len(chunks))

    engine = get_embedding_engine()

    embedding_started = perf_counter()

    embeddings = engine.embed_documents(chunks)

    embedding_seconds = (
        perf_counter() - embedding_started
    )

    print("\n========== EMBEDDING MATRIX ==========")

    print("Shape:", embeddings.shape)

    print("Data type:", embeddings.dtype)

    print("Memory bytes:", embeddings.nbytes)

    print(
        "Model load seconds:",
        round(engine.load_seconds, 4),
    )

    print(
        "Embedding seconds:",
        round(embedding_seconds, 4),
    )

    print(
        "Minimum vector norm:",
        float(
            np.linalg.norm(
                embeddings,
                axis=1,
            ).min()
        ),
    )

    print(
        "Maximum vector norm:",
        float(
            np.linalg.norm(
                embeddings,
                axis=1,
            ).max()
        ),
    )

    build_started = perf_counter()

    store = FaissVectorStore.build(
        chunks,
        embeddings,
    )

    manifest = store.save()

    build_seconds = (
        perf_counter() - build_started
    )

    restored = FaissVectorStore.load(
        expected_chunks=chunks,
    )

    print("\n========== PERSISTENCE VERIFICATION ==========")

    print("Index type:", type(restored.index).__name__)

    print("Dimension:", restored.index.d)

    print("Total vectors:", restored.index.ntotal)

    print("Total chunks:", len(restored.chunks))

    queries = [

        "How do I investigate a stock discrepancy?",

        "Can quality held materials be allocated?",

        "What should I do when a customer order is at risk of delay?",

        "How should accepted and rejected delivery quantities be recorded?",
    ]

    print("\n========== SEMANTIC SEARCH ==========")

    search_checks = []

    for query in queries:

        query_started = perf_counter()

        query_embedding = engine.embed_query(query)

        original_results = store.search(
            query_embedding,
            top_k=5,
        )

        restored_results = restored.search(
            query_embedding,
            top_k=5,
        )

        original_ids = [

            result["chunk"].chunk_id

            for result in original_results
        ]

        restored_ids = [

            result["chunk"].chunk_id

            for result in restored_results
        ]

        assert original_ids == restored_ids

        assert np.allclose(

            [
                r["dense_score"]
                for r in original_results
            ],

            [
                r["dense_score"]
                for r in restored_results
            ],

            atol=1e-6,
        )

        latency_ms = (
            perf_counter() - query_started
        ) * 1000

        print("\nQuery:", query)

        for rank, result in enumerate(
            restored_results,
            start=1,
        ):

            chunk = result["chunk"]

            print(
                rank,
                "| Score:",
                round(result["dense_score"], 4),
                "|",
                chunk.citation,
            )

        print(
            "Verification latency:",
            round(latency_ms, 3),
            "ms",
        )

        search_checks.append({

            "query": query,

            "persistence_match": True,

            "top_results": [

                {

                    "chunk_id":
                        r["chunk"].chunk_id,

                    "citation":
                        r["chunk"].citation,

                    "dense_score":
                        r["dense_score"],
                }

                for r in restored_results
            ],

            "verification_latency_ms":
                latency_ms,
        })

    print("\n========== METADATA FILTERING ==========")

    query_embedding = engine.embed_query(
        "How do I investigate inventory discrepancies?"
    )

    filtered = restored.search(
        query_embedding,
        top_k=5,
        domain="INV",
    )

    assert len(filtered) == 5

    assert all(
        r["chunk"].domain == "INV"
        for r in filtered
    )

    print("Domain filter: PASSED")

    document_filtered = restored.search(
        query_embedding,
        top_k=5,
        document_id="SOP-INV-002",
    )

    assert len(document_filtered) == 5

    assert all(

        r["chunk"].document_id == "SOP-INV-002"

        for r in document_filtered
    )

    print("Document filter: PASSED")

    assert restored.index.ntotal == len(chunks)

    assert restored.index.d == EMBEDDING_DIMENSION

    report = {

        "documents": len(documents),

        "chunks": len(chunks),

        "embedding_shape":
            list(embeddings.shape),

        "embedding_memory_bytes":
            embeddings.nbytes,

        "model_load_seconds":
            engine.load_seconds,

        "embedding_seconds":
            embedding_seconds,

        "index_build_seconds":
            build_seconds,

        "index_manifest": manifest,

        "search_verification":
            search_checks,

        "metadata_filtering_passed": True,

        "total_runtime_seconds":
            perf_counter() - started,
    }

    report_path = (
        REPORT_DIR / "index_build_report.json"
    )

    report_path.write_text(

        json.dumps(report, indent=4),

        encoding="utf-8",
    )

    print("\n========== INDEX ARTIFACTS ==========")

    for path in sorted(INDEX_DIR.iterdir()):

        if path.is_file():

            print(
                path.name,
                "|",
                path.stat().st_size,
                "bytes",
            )

    print("\nReport:", report_path)

    print(
        "Total runtime:",
        round(
            report["total_runtime_seconds"],
            3,
        ),
        "seconds",
    )

    print("\nFAISS INDEX BUILD AND VERIFICATION PASSED")


if __name__ == "__main__":

    main()