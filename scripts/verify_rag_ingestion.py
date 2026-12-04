import json

from collections import Counter
from time import perf_counter

from backend.app.rag.config import (
    REPORT_DIR,
    CHUNK_SIZE,
    ensure_rag_directories,
)

from backend.app.rag.loader import (
    load_knowledge_base,
)

from backend.app.rag.chunker import (
    chunk_knowledge_base,
    profile_chunks,
)


def main():

    started = perf_counter()

    ensure_rag_directories()

    documents = load_knowledge_base()

    chunks = chunk_knowledge_base(documents)

    profile = profile_chunks(chunks)

    print("\n========== CHUNK PROFILE ==========")

    for key, value in profile.items():

        print(key, ":", value)

    print("\n========== CHUNKS BY DOMAIN ==========")

    for domain, count in sorted(
        Counter(
            chunk.domain
            for chunk in chunks
        ).items()
    ):

        print(domain, ":", count)

    print("\n========== CHUNKS BY DOCUMENT ==========")

    for document_id, count in sorted(
        Counter(
            chunk.document_id
            for chunk in chunks
        ).items()
    ):

        print(document_id, ":", count)

    section_identities = {

        (
            document.metadata.document_id,
            document.metadata.version,
            section.section_number,
        )

        for document in documents

        for section in document.sections
    }

    chunk_section_identities = {

        (
            chunk.document_id,
            chunk.version,
            chunk.section_number,
        )

        for chunk in chunks
    }

    section_lookup = {

        (
            document.metadata.document_id,
            document.metadata.version,
            section.section_number,
        ): section.text

        for document in documents

        for section in document.sections
    }

    checks = {

        "documents_loaded":
            len(documents) == 15,

        "all_sections_represented":
            section_identities == chunk_section_identities,

        "unique_chunk_ids":
            len(chunks) == len({
                c.chunk_id for c in chunks
            }),

        "maximum_chunk_size":
            all(
                len(c.text) <= CHUNK_SIZE
                for c in chunks
            ),

        "no_empty_chunks":
            all(c.text.strip() for c in chunks),

        "deterministic_chunks":
            chunks == chunk_knowledge_base(documents),

        "source_traceability":
            all(
                c.source
                and c.document_sha256
                for c in chunks
            ),

        "synthetic_only":
            all(c.synthetic for c in chunks),

        "citation_available":
            all(c.citation for c in chunks),

        "source_text_preserved":
            all(
                c.text in section_lookup[(
                    c.document_id,
                    c.version,
                    c.section_number,
                )]
                for c in chunks
            ),
    }

    print("\n========== VALIDATION ==========")

    for name, passed in checks.items():

        print(
            name,
            ":",
            "PASSED" if passed else "FAILED",
        )

    print(
        "\nChecks:",
        sum(bool(value) for value in checks.values()),
        "/",
        len(checks),
    )

    if not all(checks.values()):

        raise RuntimeError(
            "RAG ingestion validation failed"
        )

    print("\n========== SAMPLE EVIDENCE ==========")

    sample = next(

        chunk

        for chunk in chunks

        if (
            chunk.document_id == "SOP-INV-002"
            and chunk.section_number == "3"
        )
    )

    print("Chunk ID:", sample.chunk_id)

    print("Citation:", sample.citation)

    print("Source:", sample.source)

    print("Characters:", len(sample.text))

    print("\n", sample.retrieval_text)

    report = {

        "documents": len(documents),

        "sections": len(section_identities),

        "chunk_profile": profile,

        "validation": checks,

        "runtime_seconds": round(
            perf_counter() - started,
            4,
        ),
    }

    report_path = (
        REPORT_DIR / "ingestion_report.json"
    )

    report_path.write_text(

        json.dumps(report, indent=4),

        encoding="utf-8",
    )

    print("\nReport:", report_path)

    print(
        "Runtime:",
        report["runtime_seconds"],
        "seconds",
    )

    print("\nRAG INGESTION AND CHUNKING VERIFIED")


if __name__ == "__main__":

    main()