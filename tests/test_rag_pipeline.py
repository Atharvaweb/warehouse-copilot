import json
import shutil

import numpy as np
import pytest

from pydantic import ValidationError

from backend.app.rag.config import (
    SOP_DIR,
    CHUNK_SIZE,
    EMBEDDING_DIMENSION,
    RERANKER_RELEVANCE_THRESHOLD,
)

from backend.app.rag.loader import (
    load_knowledge_base,
)

from backend.app.rag.chunker import (
    chunk_knowledge_base,
    split_section,
)

from backend.app.rag.vector_store import (
    FaissVectorStore,
)

from backend.app.rag.keyword_index import (
    BM25KeywordIndex,
    tokenize,
)

from backend.app.rag.hybrid import (
    reciprocal_rank_fusion,
)

from backend.app.rag.relevance import (
    apply_relevance_gate,
)

from backend.app.rag.evaluation import (
    evaluate_ranking,
)

from backend.app.schemas.rag import (
    SOPRetrievalInput,
)

from backend.app.tools.sop import (
    warehouse_sop_retrieval,
)


@pytest.fixture(scope="module")
def documents():

    return load_knowledge_base()


@pytest.fixture(scope="module")
def chunks(documents):

    return chunk_knowledge_base(documents)


@pytest.fixture(scope="module")
def vector_store(chunks):

    return FaissVectorStore.load(
        expected_chunks=chunks
    )


@pytest.fixture(scope="module")
def keyword_index(chunks):

    return BM25KeywordIndex(chunks)


@pytest.fixture
def copied_knowledge_base(tmp_path):

    destination = tmp_path / "sops"

    shutil.copytree(
        SOP_DIR,
        destination,
    )

    return destination


# --------------------------------------------------
# Document ingestion
# --------------------------------------------------

class TestDocumentIngestion:

    def test_document_count(self, documents):

        assert len(documents) == 15

    def test_section_count(self, documents):

        assert sum(
            len(d.sections)
            for d in documents
        ) == 75

    def test_synthetic_documents(self, documents):

        assert all(
            d.metadata.synthetic
            for d in documents
        )

    def test_unique_document_ids(self, documents):

        ids = [
            d.metadata.document_id
            for d in documents
        ]

        assert len(ids) == len(set(ids))

    def test_six_domains(self, documents):

        assert len({
            d.metadata.domain
            for d in documents
        }) == 6

    def test_document_tampering_rejected(
        self,
        copied_knowledge_base,
    ):

        path = (
            copied_knowledge_base
            / "SOP-INV-002.md"
        )

        path.write_bytes(
            path.read_bytes() + b"\nModified content"
        )

        with pytest.raises(
            ValueError,
            match="integrity",
        ):

            load_knowledge_base(
                copied_knowledge_base
            )

    def test_missing_document_rejected(
        self,
        copied_knowledge_base,
    ):

        (
            copied_knowledge_base
            / "SOP-INV-002.md"
        ).unlink()

        with pytest.raises(FileNotFoundError):

            load_knowledge_base(
                copied_knowledge_base
            )

    def test_unregistered_document_rejected(
        self,
        copied_knowledge_base,
    ):

        (
            copied_knowledge_base
            / "unregistered.md"
        ).write_text(
            "Unregistered content",
            encoding="utf-8",
        )

        with pytest.raises(
            ValueError,
            match="Unregistered",
        ):

            load_knowledge_base(
                copied_knowledge_base
            )


# --------------------------------------------------
# Chunking
# --------------------------------------------------

class TestChunking:

    def test_chunk_count(self, chunks):

        assert len(chunks) == 75

    def test_unique_chunk_ids(self, chunks):

        assert len(chunks) == len({
            c.chunk_id
            for c in chunks
        })

    def test_maximum_chunk_size(self, chunks):

        assert all(
            len(c.text) <= CHUNK_SIZE
            for c in chunks
        )

    def test_no_empty_chunks(self, chunks):

        assert all(
            c.text.strip()
            for c in chunks
        )

    def test_deterministic_chunking(
        self,
        documents,
        chunks,
    ):

        assert chunks == chunk_knowledge_base(
            documents
        )

    def test_section_text_preserved(
        self,
        documents,
        chunks,
    ):

        lookup = {

            (
                c.document_id,
                c.section_number,
            ): c.text

            for c in chunks
        }

        for document in documents:

            for section in document.sections:

                assert lookup[(
                    document.metadata.document_id,
                    section.section_number,
                )] == section.text

    def test_citation_metadata(self, chunks):

        assert all(
            c.document_id in c.citation
            and c.version in c.citation
            and c.section_number in c.citation
            for c in chunks
        )

    def test_oversized_section(self):

        text = (
            "Inventory reconciliation requires "
            "verified operational evidence. "
        ) * 50

        result = split_section(
            text,
            chunk_size=200,
            overlap=30,
        )

        assert len(result) > 1

        assert all(
            0 < len(chunk) <= 200
            for chunk in result
        )

    @pytest.mark.parametrize(
        "size,overlap",
        [
            (0, 0),
            (-1, 0),
            (100, 100),
            (100, -1),
        ],
    )
    def test_invalid_chunk_configuration(
        self,
        size,
        overlap,
    ):

        with pytest.raises(ValueError):

            split_section(
                "Warehouse procedure",
                chunk_size=size,
                overlap=overlap,
            )


# --------------------------------------------------
# Vector store
# --------------------------------------------------

class TestVectorStore:

    def test_index_dimension(self, vector_store):

        assert (
            vector_store.index.d
            == EMBEDDING_DIMENSION
        )

    def test_index_count(self, vector_store):

        assert vector_store.index.ntotal == 75

    def test_invalid_query_shape(
        self,
        vector_store,
    ):

        with pytest.raises(ValueError):

            vector_store.search(
                np.zeros((1, 10))
            )

    def test_invalid_query_norm(
        self,
        vector_store,
    ):

        with pytest.raises(ValueError):

            vector_store.search(
                np.zeros(
                    (1, EMBEDDING_DIMENSION)
                )
            )

    def test_domain_filter(
        self,
        vector_store,
    ):

        query = np.zeros(
            (1, EMBEDDING_DIMENSION),
            dtype=np.float32,
        )

        query[0, 0] = 1

        results = vector_store.search(
            query,
            domain="INV",
            top_k=5,
        )

        assert len(results) == 5

        assert all(
            r["chunk"].domain == "INV"
            for r in results
        )

    def test_document_filter(
        self,
        vector_store,
    ):

        query = np.zeros(
            (1, EMBEDDING_DIMENSION),
            dtype=np.float32,
        )

        query[0, 0] = 1

        results = vector_store.search(
            query,
            document_id="SOP-INV-002",
            top_k=5,
        )

        assert len(results) == 5

        assert all(
            r["chunk"].document_id
            == "SOP-INV-002"
            for r in results
        )

    def test_corrupted_index_rejected(
        self,
        vector_store,
        tmp_path,
    ):

        vector_store.save(tmp_path)

        path = tmp_path / "vectors.faiss"

        path.write_bytes(
            path.read_bytes() + b"corruption"
        )

        with pytest.raises(
            RuntimeError,
            match="integrity",
        ):

            FaissVectorStore.load(tmp_path)

    def test_stale_index_rejected(
        self,
        vector_store,
        chunks,
        tmp_path,
    ):

        vector_store.save(tmp_path)

        with pytest.raises(
            RuntimeError,
            match="Stale",
        ):

            FaissVectorStore.load(
                tmp_path,
                expected_chunks=chunks[:-1],
            )


# --------------------------------------------------
# Keyword retrieval and fusion
# --------------------------------------------------

class TestKeywordAndFusion:

    def test_identifier_tokenization(self):

        tokens = tokenize(
            "SOP-INV-002 QUALITY_HOLD ASN"
        )

        assert "sop-inv-002" in tokens
        assert "quality_hold" in tokens
        assert "asn" in tokens
        assert "quality" in tokens
        assert "hold" in tokens

    def test_unknown_keyword(
        self,
        keyword_index,
    ):

        assert keyword_index.search(
            "xyznonexistentkeyword987"
        ) == []

    def test_keyword_domain_filter(
        self,
        keyword_index,
    ):

        results = keyword_index.search(
            "stock discrepancy",
            domain="INV",
        )

        assert results

        assert all(
            r["chunk"].domain == "INV"
            for r in results
        )

    def test_empty_fusion(self):

        assert reciprocal_rank_fusion(
            [],
            [],
        ) == []

    def test_rrf_exact_score(self, chunks):

        dense = [{
            "chunk": chunks[0],
            "dense_score": 0.8,
        }]

        bm25 = [{
            "chunk": chunks[0],
            "bm25_score": 5.0,
        }]

        result = reciprocal_rank_fusion(
            dense,
            bm25,
        )

        assert len(result) == 1

        assert result[0]["rrf_score"] == (
            pytest.approx(2 / 61)
        )

    def test_duplicate_candidates_rejected(
        self,
        chunks,
    ):

        candidate = {
            "chunk": chunks[0],
            "dense_score": 0.8,
        }

        with pytest.raises(ValueError):

            reciprocal_rank_fusion(
                [candidate, candidate],
                [],
            )


# --------------------------------------------------
# Relevance policy
# --------------------------------------------------

def make_retrieval_result(score=None):

    evidence = []

    if score is not None:

        evidence.append({

            "chunk_id": "test-chunk",

            "scores": {
                "reranker_score": score,
            },
        })

    return {

        "mode": "hybrid_rerank",

        "status":
            "success" if evidence else "no_results",

        "result_count": len(evidence),

        "evidence": evidence,
    }


class TestRelevancePolicy:

    @pytest.mark.parametrize(
        "score,expected",
        [
            (8.0, True),
            (0.0, True),
            (
                RERANKER_RELEVANCE_THRESHOLD,
                True,
            ),
            (
                RERANKER_RELEVANCE_THRESHOLD - 0.01,
                False,
            ),
            (-11.0, False),
        ],
    )
    def test_threshold_boundary(
        self,
        score,
        expected,
    ):

        result = apply_relevance_gate(
            make_retrieval_result(score)
        )

        assert (
            result["relevance_gate"]["accepted"]
            is expected
        )

    def test_missing_evidence(self):

        result = apply_relevance_gate(
            make_retrieval_result()
        )

        assert result["status"] == "no_results"

        assert not result[
            "relevance_gate"
        ]["accepted"]

    def test_rejected_evidence_removed(self):

        result = apply_relevance_gate(
            make_retrieval_result(-11.0)
        )

        assert result["evidence"] == []

        assert result["result_count"] == 0

    def test_original_result_not_modified(self):

        original = make_retrieval_result(-11.0)

        apply_relevance_gate(original)

        assert original["result_count"] == 1

        assert len(original["evidence"]) == 1

    def test_invalid_score_rejected(self):

        with pytest.raises(RuntimeError):

            apply_relevance_gate(
                make_retrieval_result(float("nan"))
            )


# --------------------------------------------------
# Evaluation metrics
# --------------------------------------------------

class TestEvaluationMetrics:

    def test_perfect_retrieval(self):

        result = evaluate_ranking(
            ["a", "b", "c", "d", "e"],
            ["a", "b", "c", "d", "e"],
        )

        assert all(
            value == pytest.approx(1.0)
            for value in result.values()
        )

    def test_no_relevant_results(self):

        result = evaluate_ranking(
            ["a", "b"],
            ["z"],
        )

        assert all(
            value == 0
            for value in result.values()
        )

    def test_partial_recall(self):

        result = evaluate_ranking(
            ["a", "x", "y", "z", "w"],
            ["a", "b"],
        )

        assert result["recall_at_5"] == 0.5

        assert result["precision_at_5"] == 0.2

    def test_reciprocal_rank(self):

        result = evaluate_ranking(
            ["x", "a", "b"],
            ["a"],
        )

        assert result["mrr_at_10"] == 0.5

    def test_duplicate_results_rejected(self):

        with pytest.raises(ValueError):

            evaluate_ranking(
                ["a", "a"],
                ["a"],
            )

    def test_empty_relevance_labels(self):

        with pytest.raises(ValueError):

            evaluate_ranking(
                ["a"],
                [],
            )


# --------------------------------------------------
# Input validation
# --------------------------------------------------

class TestSOPInputSchema:

    @pytest.mark.parametrize(
        "arguments",
        [
            {"query": ""},
            {"query": "   "},
            {"query": "x" * 2001},
            {"query": "stock", "top_k": 0},
            {"query": "stock", "top_k": 11},
            {"query": "stock", "top_k": True},
            {"query": "stock", "domain": "XYZ"},
            {
                "query": "stock",
                "document_id": "invalid",
            },
            {
                "query": "stock",
                "unexpected_field": True,
            },
        ],
    )
    def test_invalid_input(self, arguments):

        with pytest.raises(ValidationError):

            SOPRetrievalInput(**arguments)

    def test_identifier_normalization(self):

        request = SOPRetrievalInput(
            query="stock discrepancy",
            domain="inv",
            document_id="sop-inv-002",
        )

        assert request.domain == "INV"

        assert (
            request.document_id == "SOP-INV-002"
        )


# --------------------------------------------------
# Operational integration tests
# --------------------------------------------------

class TestSOPTool:

    @pytest.fixture(scope="class")
    @classmethod
    def discrepancy_result(cls):

        return warehouse_sop_retrieval(
        "How do I investigate a stock discrepancy?"
    )

    def test_successful_retrieval(
        self,
        discrepancy_result,
    ):

        assert (
            discrepancy_result["status"]
            == "success"
        )

        assert (
            discrepancy_result["result_count"]
            > 0
        )

    def test_expected_procedure(
        self,
        discrepancy_result,
    ):

        assert any(

            item["document_id"] == "SOP-INV-002"

            and item["section_number"] == "3"

            for item in
            discrepancy_result["evidence"]
        )

    def test_evidence_provenance(
        self,
        discrepancy_result,
    ):

        assert all(

            item["citation"]

            and item["source"]

            and len(
                item["document_sha256"]
            ) == 64

            and item["synthetic"]

            for item in
            discrepancy_result["evidence"]
        )

    def test_json_serialization(
        self,
        discrepancy_result,
    ):

        json.dumps(
            discrepancy_result,
            allow_nan=False,
        )

    def test_explicit_sop_filter(self):

        result = warehouse_sop_retrieval(
            "Explain SOP-INV-002"
        )

        assert result["evidence"]

        assert all(

            item["document_id"] == "SOP-INV-002"

            for item in result["evidence"]
        )

    def test_unknown_sop(self):

        result = warehouse_sop_retrieval(
            "Explain SOP-INV-999"
        )

        assert result["status"] == "no_results"

        assert result["evidence"] == []

    def test_unsupported_question(self):

        result = warehouse_sop_retrieval(
            "How do I submit an annual leave request?"
        )

        assert (
            result["status"]
            == "insufficient_evidence"
        )

        assert result["evidence"] == []

    def test_requested_result_limit(self):

        result = warehouse_sop_retrieval(
            "How do I investigate a stock discrepancy?",
            top_k=2,
        )

        assert result["result_count"] == 2

    def test_domain_filter(self):

        result = warehouse_sop_retrieval(
            "How do I investigate a stock discrepancy?",
            domain="INV",
        )

        assert result["evidence"]

        assert all(

            item["domain"] == "INV"

            for item in result["evidence"]
        )