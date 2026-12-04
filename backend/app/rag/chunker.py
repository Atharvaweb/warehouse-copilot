import hashlib

from backend.app.rag.config import (
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    MIN_CHUNK_LENGTH,
)

from backend.app.rag.document import (
    SOPDocument,
    DocumentChunk,
)


def split_section(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
):

    if chunk_size <= 0:

        raise ValueError(
            "Chunk size must be positive"
        )

    if not 0 <= overlap < chunk_size:

        raise ValueError(
            "Invalid chunk overlap"
        )

    text = text.strip()

    if not text:

        return []

    if len(text) <= chunk_size:

        return [text]

    chunks = []

    start = 0

    while start < len(text):

        end = min(
            start + chunk_size,
            len(text),
        )

        if end < len(text):

            minimum_boundary = (
                start + max(
                    chunk_size // 2,
                    overlap + 1,
                )
            )

            # Prefer complete lines, sentences,
            # and then word boundaries.

            for separator in ("\n", ". ", " "):

                boundary = text.rfind(
                    separator,
                    minimum_boundary,
                    end,
                )

                if boundary != -1:

                    end = boundary + len(separator)

                    break

        chunk = text[start:end].strip()

        if chunk:

            chunks.append(chunk)

        if end >= len(text):

            break

        next_start = max(
            start + 1,
            end - overlap,
        )

        # Try to begin the overlapping chunk
        # at a word boundary.

        if overlap > 0:

            boundary = text.find(
                " ",
                next_start,
                end,
            )

            if boundary != -1:

                next_start = boundary + 1

        start = next_start

    return chunks


def generate_chunk_id(
    document,
    section,
    chunk_index,
    text,
):

    identity = "|".join([

        document.metadata.document_id,

        document.metadata.version,

        document.sha256,

        section.section_number,

        str(section.page_number),

        str(chunk_index),

        text,
    ])

    digest = hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()[:16]

    return (
        f"{document.metadata.document_id}"
        f"-S{section.section_number}"
        f"-C{chunk_index:03d}"
        f"-{digest}"
    )


def chunk_document(
    document: SOPDocument,
):

    chunks = []

    for section in document.sections:

        section_chunks = split_section(
            section.text
        )

        for index, text in enumerate(
            section_chunks,
            start=1,
        ):

            chunk = DocumentChunk(

                chunk_id=generate_chunk_id(
                    document,
                    section,
                    index,
                    text,
                ),

                document_id=(
                    document.metadata.document_id
                ),

                title=document.metadata.title,

                version=document.metadata.version,

                domain=document.metadata.domain,

                section_number=section.section_number,

                section_heading=section.heading,

                page_number=section.page_number,

                chunk_index=index,

                text=text,

                source=document.source,

                document_sha256=document.sha256,

                synthetic=document.metadata.synthetic,
            )

            chunks.append(chunk)

    return chunks


def chunk_knowledge_base(documents):

    chunks = [

        chunk

        for document in documents

        for chunk in chunk_document(document)
    ]

    identifiers = [
        chunk.chunk_id
        for chunk in chunks
    ]

    if len(identifiers) != len(set(identifiers)):

        raise ValueError(
            "Duplicate chunk identities"
        )

    return chunks


def profile_chunks(chunks):

    if not chunks:

        raise ValueError(
            "Cannot profile empty chunk collection"
        )

    lengths = [
        len(chunk.text)
        for chunk in chunks
    ]

    return {

        "total_chunks": len(chunks),

        "unique_documents": len({
            chunk.document_id
            for chunk in chunks
        }),

        "minimum_characters": min(lengths),

        "maximum_characters": max(lengths),

        "mean_characters": round(
            sum(lengths) / len(lengths),
            2,
        ),

        "short_chunks": sum(
            length < MIN_CHUNK_LENGTH
            for length in lengths
        ),

        "oversized_chunks": sum(
            length > CHUNK_SIZE
            for length in lengths
        ),
    }