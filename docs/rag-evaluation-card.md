# Warehouse SOP Intelligence — RAG Evaluation Card

## 1. System Overview

- Project: Agentic Warehouse Intelligence & Operations Copilot
- Component: Warehouse SOP Retrieval
- Retrieval policy version: 1.0
- Evaluation date: 4 December 2026
- Execution environment: Windows, Python 3.12.16, CPU-only
- Knowledge base: Entirely synthetic warehouse operating procedures
- Deployment maturity: Functional portfolio prototype with measured retrieval limitations

The system retrieves operational evidence to support warehouse inventory investigations, material allocation, inbound receiving, quality management, outbound fulfilment and order delay escalation.

The retrieval component does not independently generate or verify final answers and does not authorise operational actions.

## 2. Knowledge Base

The knowledge base contains 15 synthetic SOP documents across six operational domains:

| Domain | Documents | Chunks |
|---|---:|---:|
| Inbound operations | 2 | 10 |
| Inventory control | 3 | 15 |
| Operational management | 2 | 10 |
| Outbound operations | 4 | 20 |
| Quality management | 2 | 10 |
| Storage and handling | 2 | 10 |
| Total | 15 | 75 |

Total source characters: 30,036.

All 75 numbered document sections are represented in the retrieval index. Chunk lengths range from 84 to 794 characters, with a mean of 261.97 characters.

Documents contain versioned metadata, ownership information, operational procedures, exception handling and required records.

Document integrity is verified against a SHA-256 manifest. Deterministic chunk identifiers preserve source traceability.

No confidential employer or customer documents were used.

## 3. Retrieval Architecture

- Embedding model: sentence-transformers/all-MiniLM-L6-v2
- Embedding dimension: 384
- Embedding normalization: Enabled
- Vector index: FAISS IndexFlatIP
- Keyword retrieval: BM25Okapi
- Fusion algorithm: Reciprocal Rank Fusion
- Reranker: cross-encoder/ms-marco-MiniLM-L-6-v2
- Dense retrieval candidates: 15
- BM25 retrieval candidates: 15
- Reranking candidates: 12
- Default returned passages: 5
- RRF constant: 60
- Dense and BM25 weights: 1.0 each
- Query-level relevance threshold: -4.8166797161102295
- CPU threads: 2
- Embedding batch size: 8
- Reranking batch size: 4

Exact vector search was selected because the corpus is small. Approximate nearest-neighbour indexing would introduce unnecessary complexity for the current workload.

Four retrieval modes are supported: dense, BM25, hybrid and hybrid with cross-encoder reranking.

## 4. Benchmark Methodology

The benchmark contains 48 manually authored questions.

| Partition | Answerable | Unsupported | Total |
|---|---:|---:|---:|
| Development | 16 | 8 | 24 |
| Held-out test | 16 | 8 | 24 |
| Total | 32 | 16 | 48 |

Answerable questions have section-level binary relevance labels mapped to deterministic chunk identifiers.

Unsupported questions include both unrelated requests and warehouse-related questions whose requested information is absent from the knowledge base.

Architecture selection, candidate expansion and relevance threshold selection were performed using development questions only.

The final configuration was locked before executing the held-out evaluation.

## 5. Development Results

| Metric | Dense | BM25 | Hybrid | Hybrid + Rerank |
|---|---:|---:|---:|---:|
| Precision@5 | 0.2750 | 0.2625 | 0.2750 | 0.3000 |
| Recall@5 | 0.8125 | 0.7812 | 0.8125 | 0.8750 |
| Hit Rate@5 | 0.8750 | 0.8750 | 0.8750 | 0.9375 |
| MRR@10 | 0.6615 | 0.4969 | 0.6600 | 0.7573 |
| nDCG@5 | 0.6714 | 0.5495 | 0.6643 | 0.7757 |

The selected reranked configuration accepted all 16 answerable development questions and rejected all eight unsupported development questions.

These results were used for configuration selection and do not represent independent generalisation performance.

## 6. Candidate Expansion Experiments

| Retrieval K | Reranking K | Candidate Recall | Final Recall@5 | MRR@10 | p95 ms |
|---:|---:|---:|---:|---:|---:|
| 15 | 12 | 0.8750 | 0.8750 | 0.7573 | 555.64 |
| 20 | 16 | 0.8750 | 0.8438 | 0.7552 | 441.38 |
| 25 | 20 | 0.9375 | 0.8438 | 0.7641 | 766.15 |
| 30 | 25 | 0.9375 | 0.8438 | 0.7641 | 970.14 |

Increasing candidate breadth improved maximum candidate coverage but reduced final Recall@5.

The original 15-to-12 configuration was retained because it achieved the strongest Recall@5, Precision@5 and nDCG@5.

## 7. Held-Out Retrieval Results

| Metric | Dense | BM25 | Hybrid | Hybrid + Rerank |
|---|---:|---:|---:|---:|
| Precision@5 | 0.1750 | 0.1375 | 0.1625 | 0.2125 |
| Recall@5 | 0.6875 | 0.5312 | 0.6562 | 0.8125 |
| Hit Rate@5 | 0.8125 | 0.5625 | 0.6875 | 0.8750 |
| MRR@10 | 0.4500 | 0.4354 | 0.5007 | 0.5990 |
| nDCG@5 | 0.4900 | 0.4133 | 0.5230 | 0.6215 |
| Mean latency (ms) | 42.14 | 0.93 | 27.53 | 373.99 |
| p95 latency (ms) | 53.57 | 1.28 | 51.73 | 512.30 |

Hybrid reranking outperformed all three baseline methods across every measured retrieval-quality metric.

Compared with dense retrieval, Recall@5 improved by 12.5 percentage points and MRR@10 improved by approximately 33.1% relative.

## 8. Operational Relevance Gate

| Metric | Held-out result |
|---|---:|
| Answerable acceptance | 81.25% |
| Unsupported rejection | 87.50% |
| Balanced accuracy | 84.375% |
| Overall decision accuracy | 83.33% |
| Gated Recall@5 | 65.625% |
| Gated evidence hit rate | 68.75% |
| Mean execution latency | 362.90 ms |
| p95 execution latency | 481.35 ms |

Confusion matrix:

| Actual class | Rejected | Accepted |
|---|---:|---:|
| Unsupported | 7 | 1 |
| Answerable | 3 | 13 |

The relevance gate evaluates the highest reranker score for the retrieved evidence set. It is not an individual passage verification mechanism or a calibrated probability of answerability.

## 9. Target Assessment

| Metric | Target | Actual | Result |
|---|---:|---:|---|
| Recall@5 | 0.90 | 0.8125 | Not met |
| MRR@10 | 0.80 | 0.5990 | Not met |
| Answerable acceptance | 0.90 | 0.8125 | Not met |
| Unsupported rejection | 0.90 | 0.8750 | Not met |

Targets achieved: 0 of 4.

The selected configuration remains a functional, measured baseline rather than a production-qualified retrieval system.

## 10. Failure Analysis

- TEST-P002: False rejection of unidentified inbound material guidance.
- TEST-P005: False rejection of inactive storage location guidance.
- TEST-P009: Accepted stock correction records question without labelled relevant evidence.
- TEST-P010: Accepted cancelled order quantity question without labelled relevant evidence.
- TEST-P011: False rejection of double-allocation prevention guidance.
- TEST-N008: False acceptance of a contractual financial penalty question whose answer is absent from the corpus.

The financial penalty example demonstrates that topical similarity does not establish actual answerability.

The perfect development relevance classification did not generalise to the held-out test set.

## 11. Performance and Resource Constraints

The embedding model and reranker successfully operate together on a CPU-based laptop with approximately 7.75 GB physical RAM.

Observed cold-start operational latency: 2,732.368 ms.

The persisted FAISS index and metadata occupy 165,381 bytes, excluding neural model weights.

The corpus embedding matrix contains 75 by 384 float32 values and occupies 115,200 bytes.

Peak process memory, concurrent request throughput and sustained production latency have not been measured.

## 12. Automated Testing

68 automated tests passed in the initial RAG regression run.

Coverage includes document integrity, malformed corpus handling, deterministic chunking, vector validation, corrupted and stale indexes, keyword tokenization, rank fusion, relevance policy boundaries, evaluation metrics, input validation and operational integration.

Automated regression checks are distinct from held-out retrieval quality evaluation.

## 13. Limitations

- Small, manually authored synthetic document corpus.
- Small development and held-out evaluation partitions.
- Relevance labels may omit valid alternative evidence passages.
- Evaluation questions are not independently authored.
- Query-level relevance filtering does not verify factual support.
- Cross-encoder scores are not calibrated probabilities.
- Document-level metadata may dominate passage-level retrieval.
- Model repository revisions are not yet pinned.
- PDF ingestion has been implemented but not verified against actual PDF fixtures.
- OCR and scanned document processing are unsupported.
- Concurrent inference and peak memory usage are unverified.
- Corpus and index hashes detect inconsistencies but do not establish authenticity.
- The index persistence operation is not fully transactional across multiple files.
- End-to-end generated answer correctness and citation faithfulness remain unevaluated.

## 14. Future Improvements

- Domain-specific query expansion and acronym normalization.
- Improved passage representation and candidate diversity.
- Alternative domain-adapted reranking models.
- More comprehensive relevance annotations.
- Independent answerability and evidence-entailment verification.
- Larger, independently authored evaluation datasets.
- Fresh held-out evaluation for subsequent system versions.
- Model revision pinning and reproducible deployment configuration.

The evaluated test partition must not be reused as an untouched benchmark after further tuning.

## 15. Operational Tool Interface

Callable tool: `warehouse_sop_retrieval`

The tool accepts a natural-language query, optional domain, optional document identifier and result limit.

It returns versioned source citations, source text, retrieval scores, document hashes, evidence acceptance status and latency metadata.

All results are explicitly synthetic. Retrieved procedures do not authorise actual workplace activities.

## 16. Conclusion

The project implements and evaluates a modular, CPU-based hybrid retrieval system that integrates structured warehouse intelligence with unstructured operational knowledge.

The selected architecture demonstrates measurable improvements over dense and keyword retrieval baselines, while the held-out results expose remaining limitations in candidate coverage, relevance ranking and answerability detection.

Version 1.0 is retained as an auditable baseline. No retrieval parameters were adjusted after the held-out evaluation.