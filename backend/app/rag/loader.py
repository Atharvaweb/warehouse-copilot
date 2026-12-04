import hashlib
import json
import re

from pathlib import Path

from pypdf import PdfReader

from backend.app.rag.config import (
    SOP_DIR,
    SUPPORTED_EXTENSIONS,
)

from backend.app.rag.document import (
    DocumentMetadata,
    DocumentSection,
    SOPDocument,
)


SECTION_PATTERN = re.compile(
    r"^##\s+(\d+)\.\s+(.+?)\s*$",
    re.MULTILINE,
)


def calculate_sha256(payload):

    return hashlib.sha256(payload).hexdigest()


def load_markdown(path: Path):

    payload = path.read_bytes()

    content = payload.decode("utf-8")

    parts = content.split("\n---\n", maxsplit=1)

    if (
        not content.startswith("---\n")
        or len(parts) != 2
    ):

        raise ValueError(
            f"Missing document metadata: {path.name}"
        )

    metadata_text = parts[0][4:]

    body = parts[1]

    metadata = DocumentMetadata.model_validate_json(
        metadata_text
    )

    title_pattern = re.compile(
        r"^#\s+(.+?)\s*$",
        re.MULTILINE,
    )

    title_match = title_pattern.search(body)

    if (
        title_match is None
        or title_match.group(1) != metadata.title
    ):

        raise ValueError(
            f"Document title mismatch: {path.name}"
        )

    matches = list(
        SECTION_PATTERN.finditer(body)
    )

    if not matches:

        raise ValueError(
            f"No numbered sections: {path.name}"
        )

    sections = []

    for index, match in enumerate(matches):

        start = match.end()

        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(body)
        )

        section_text = body[start:end].strip()

        if not section_text:

            raise ValueError(
                f"Empty document section: {path.name}"
            )

        sections.append(
            DocumentSection(
                section_number=match.group(1),
                heading=match.group(2),
                text=section_text,
            )
        )

    numbers = [
        section.section_number
        for section in sections
    ]

    if numbers != [
        str(index)
        for index in range(1, len(sections) + 1)
    ]:

        raise ValueError(
            f"Invalid section numbering: {path.name}"
        )

    if path.stem != metadata.document_id:

        raise ValueError(
            f"Filename and document ID mismatch: {path.name}"
        )

    return SOPDocument(
        metadata=metadata,
        source=f"data/sops/{path.name}",
        source_format="markdown",
        sha256=calculate_sha256(payload),
        sections=tuple(sections),
    )


def load_pdf(path: Path):

    # PDFs use a separate metadata JSON file.
    # Example: SOP-INV-004.metadata.json

    metadata_path = path.with_suffix(
        ".metadata.json"
    )

    if not metadata_path.is_file():

        raise ValueError(
            f"Missing PDF metadata: {path.name}"
        )

    metadata = DocumentMetadata.model_validate_json(
        metadata_path.read_text(encoding="utf-8")
    )

    if metadata.document_id != path.stem:

        raise ValueError(
            f"PDF document ID mismatch: {path.name}"
        )

    reader = PdfReader(path)

    if reader.is_encrypted:

        raise ValueError(
            f"Encrypted PDF unsupported: {path.name}"
        )

    sections = []

    for page_number, page in enumerate(
        reader.pages,
        start=1,
    ):

        page_text = (
            page.extract_text() or ""
        ).strip()

        if not page_text:
            continue

        sections.append(
            DocumentSection(
                section_number=str(page_number),
                heading=f"Page {page_number}",
                page_number=page_number,
                text=page_text,
            )
        )

    if not sections:

        raise ValueError(
            f"No extractable PDF text: {path.name}"
        )

    return SOPDocument(
        metadata=metadata,
        source=f"data/sops/{path.name}",
        source_format="pdf",
        sha256=calculate_sha256(
            path.read_bytes()
        ),
        sections=tuple(sections),
    )


def load_document(path: Path):

    suffix = path.suffix.lower()

    if suffix == ".md":

        return load_markdown(path)

    if suffix == ".pdf":

        return load_pdf(path)

    raise ValueError(
        f"Unsupported document format: {suffix}"
    )


def load_knowledge_base(directory: Path = SOP_DIR):

    manifest_path = directory / "manifest.json"

    if not manifest_path.is_file():

        raise FileNotFoundError(
            "SOP manifest not found"
        )

    manifest = json.loads(
        manifest_path.read_text(
            encoding="utf-8"
        )
    )

    if not isinstance(manifest, list) or not manifest:

        raise ValueError(
            "Manifest must contain document entries"
        )

    documents = []

    registered_files = set()

    identities = set()

    for entry in manifest:

        filename = entry["filename"]

        if (
            Path(filename).name != filename
            or "/" in filename
            or "\\" in filename
        ):

            raise ValueError(
                "Invalid manifest filename"
            )

        if filename in registered_files:

            raise ValueError(
                f"Duplicate manifest file: {filename}"
            )

        registered_files.add(filename)

        path = directory / filename

        if not path.is_file():

            raise FileNotFoundError(
                f"Registered SOP missing: {filename}"
            )

        if path.resolve().parent != directory.resolve():

            raise ValueError(
                f"Document escapes knowledge base: {filename}"
            )

        payload = path.read_bytes()

        actual_hash = calculate_sha256(payload)

        if actual_hash != entry["sha256"]:

            raise ValueError(
                f"Document integrity check failed: {filename}"
            )

        if path.suffix.lower() == ".md":

            if (
                len(payload.decode("utf-8"))
                != entry["characters"]
            ):

                raise ValueError(
                    f"Document character count mismatch: {filename}"
                )

        if path.suffix.lower() == ".pdf":

            sidecar = path.with_suffix(
                ".metadata.json"
            )

            if not sidecar.is_file():

                raise ValueError(
                    f"Missing PDF metadata: {filename}"
                )

            if sidecar.resolve().parent != directory.resolve():

                raise ValueError(
                    "PDF metadata escapes knowledge base"
                )

            if (
                calculate_sha256(sidecar.read_bytes())
                != entry.get("metadata_sha256")
            ):

                raise ValueError(
                    f"PDF metadata integrity check failed: {filename}"
                )

        document = load_document(path)

        metadata = document.metadata

        if document.sha256 != actual_hash:

            raise ValueError(
                f"Document changed during loading: {filename}"
            )

        if (
            metadata.document_id != entry["document_id"]
            or metadata.title != entry["title"]
            or metadata.version != entry["version"]
            or entry.get("synthetic") is not True
        ):

            raise ValueError(
                f"Manifest metadata mismatch: {filename}"
            )

        identity = (
            metadata.document_id,
            metadata.version,
        )

        if identity in identities:

            raise ValueError(
                f"Duplicate document identity: {identity}"
            )

        identities.add(identity)

        documents.append(document)

    actual_files = {

        path.name

        for path in directory.iterdir()

        if (
            path.is_file()
            and path.suffix.lower()
            in SUPPORTED_EXTENSIONS
        )
    }

    if actual_files != registered_files:

        raise ValueError(
            "Unregistered knowledge base documents: "
            f"{actual_files - registered_files}"
        )

    return sorted(
        documents,
        key=lambda document: (
            document.metadata.document_id,
            document.metadata.version,
        ),
    )