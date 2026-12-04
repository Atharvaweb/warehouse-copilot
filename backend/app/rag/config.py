from pathlib import Path


# --------------------------------------------------
# Project directories
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

SOP_DIR = PROJECT_ROOT / "data" / "sops"

EVALUATION_DIR = (
    PROJECT_ROOT / "data" / "evaluation"
)

ARTIFACT_DIR = PROJECT_ROOT / "artifacts" / "rag"

INDEX_DIR = ARTIFACT_DIR / "index"

REPORT_DIR = ARTIFACT_DIR / "reports"


# --------------------------------------------------
# Model configuration
# --------------------------------------------------

EMBEDDING_MODEL = (
    "sentence-transformers/all-MiniLM-L6-v2"
)

RERANKER_MODEL = (
    "cross-encoder/ms-marco-MiniLM-L-6-v2"
)

EMBEDDING_DIMENSION = 384

DEVICE = "cpu"

CPU_THREADS = 2

EMBEDDING_BATCH_SIZE = 8

RERANKER_BATCH_SIZE = 4

NORMALIZE_EMBEDDINGS = True


# --------------------------------------------------
# Document processing
# --------------------------------------------------

SUPPORTED_EXTENSIONS = {
    ".md",
    ".pdf",
}

CHUNK_SIZE = 900

CHUNK_OVERLAP = 120

MIN_CHUNK_LENGTH = 80

DOCUMENT_SCHEMA_VERSION = "1.0"

INDEX_VERSION = "1.0"


# --------------------------------------------------
# Retrieval configuration
# --------------------------------------------------

DENSE_TOP_K = 15

BM25_TOP_K = 15

HYBRID_TOP_K = 12

FINAL_TOP_K = 5

RRF_K = 60

DENSE_WEIGHT = 1.0

BM25_WEIGHT = 1.0

MAX_QUERY_LENGTH = 2000

MAX_RETURNED_CHUNKS = 10


# --------------------------------------------------
# Evaluation targets
# --------------------------------------------------

TARGET_RECALL_AT_5 = 0.90

TARGET_MRR_AT_10 = 0.80

TARGET_EVIDENCE_SUPPORT = 0.90

RANDOM_SEED = 42

DATASET_IS_SYNTHETIC = True


# --------------------------------------------------
# Supported document domains
# --------------------------------------------------

DOCUMENT_DOMAINS = {

    "INB": "Inbound Operations",

    "QUA": "Quality Management",

    "STO": "Storage and Handling",

    "INV": "Inventory Control",

    "OUT": "Outbound Operations",

    "OPS": "Operational Management",
}


def ensure_rag_directories():

    for directory in (

        SOP_DIR,

        EVALUATION_DIR,

        INDEX_DIR,

        REPORT_DIR,

    ):

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

    # --------------------------------------------------
# Selected retrieval policy
# Selected using development benchmark only
# --------------------------------------------------

DEFAULT_RETRIEVAL_MODE = "hybrid_rerank"

RERANKER_RELEVANCE_THRESHOLD = -4.8166797161102295

RETRIEVAL_POLICY_VERSION = "1.0"

TARGET_ANSWERABLE_ACCEPTANCE = 0.90

TARGET_UNSUPPORTED_REJECTION = 0.90