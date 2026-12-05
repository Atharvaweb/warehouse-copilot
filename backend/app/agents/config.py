import os

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]

AGENT_ARTIFACT_DIR = PROJECT_ROOT / "artifacts" / "agent"

AGENT_REPORT_DIR = AGENT_ARTIFACT_DIR / "reports"

AGENT_EVALUATION_DIR = PROJECT_ROOT / "data" / "evaluation"


# --------------------------------------------------
# Model configuration
# --------------------------------------------------

LLM_PROVIDER = os.getenv(
    "WAREHOUSE_LLM_PROVIDER",
    "ollama",
)

LLM_MODEL = os.getenv(
    "WAREHOUSE_LLM_MODEL",
    "llama3.2:3b",
)

OLLAMA_BASE_URL = os.getenv(
    "WAREHOUSE_OLLAMA_URL",
    "http://localhost:11434",
)

LLM_TEMPERATURE = 0.0

LLM_CONTEXT_WINDOW = 4096

LLM_MAX_OUTPUT_TOKENS = 160

LLM_KEEP_ALIVE = "5m"

LLM_TIMEOUT_SECONDS = 120

LLM_CPU_THREADS = 4


# --------------------------------------------------
# Execution limits
# --------------------------------------------------

MAX_AGENT_ITERATIONS = 4

MAX_TOOL_CALLS = 6

MAX_TOOL_CALLS_PER_ITERATION = 3

MAX_CONVERSATION_MESSAGES = 12

MAX_USER_QUERY_LENGTH = 2000

MAX_TOOL_RESULT_CHARACTERS = 3000

GRAPH_RECURSION_LIMIT = 20


# --------------------------------------------------
# Evaluation targets
# --------------------------------------------------

TARGET_TOOL_SELECTION_ACCURACY = 0.90

TARGET_EVIDENCE_SUPPORT = 0.90

TARGET_ANSWER_CORRECTNESS = 0.90

TARGET_P95_LATENCY_SECONDS = 5.0

BENCHMARK_SCENARIO_COUNT = 100

RANDOM_SEED = 42


# --------------------------------------------------
# Versioning and safety
# --------------------------------------------------

AGENT_VERSION = "1.0.0"

DATASET_IS_SYNTHETIC = True

READ_ONLY_OPERATION = True


def ensure_agent_directories():

    AGENT_ARTIFACT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    AGENT_REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    AGENT_EVALUATION_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )