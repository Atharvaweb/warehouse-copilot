import logging

from time import perf_counter
from urllib.request import urlopen
import json

from sqlalchemy import text

from backend.app.db.readonly import (
    readonly_connection,
)

from backend.app.ml.config import MODEL_DIR

from backend.app.rag.config import INDEX_DIR

from backend.app.agents.config import LLM_MODEL

from backend.app.agents.tool_registry import (
    get_tool_registry,
)


logger = logging.getLogger(
    "warehouse.readiness"
)


EXPECTED_TOOLS = {
    "inventory_lookup",
    "stock_movement_analysis",
    "discrepancy_investigation",
    "order_status_investigation",
    "order_delay_risk_prediction",
    "warehouse_sop_retrieval",
}


def check_database():

    with readonly_connection(
        statement_timeout_ms=2000
    ) as connection:

        result = connection.execute(
            text("SELECT 1")
        ).scalar_one()

    if result != 1:

        raise RuntimeError(
            "Database validation failed"
        )

    return "Read-only database connection available."


def check_ml_artifact():

    artifact = (
        MODEL_DIR / "delay_model_candidate.joblib"
    )

    if (
        not artifact.is_file()
        or artifact.stat().st_size == 0
    ):

        raise RuntimeError(
            "Model artifact unavailable"
        )

    return (
        "Delay prediction model artifact present."
    )


def check_rag_artifacts():

    required_files = [

        "chunks.json",

        "manifest.json",

        "vectors.faiss",
    ]

    for filename in required_files:

        artifact = INDEX_DIR / filename

        if (
            not artifact.is_file()
            or artifact.stat().st_size == 0
        ):

            raise RuntimeError(
                "Required RAG artifact unavailable"
            )

    return (
        "All three required RAG index files present."
    )


def check_ollama():

    import os

    base_url = os.getenv(
        "WAREHOUSE_OLLAMA_URL",
        "http://127.0.0.1:11434",
    ).rstrip("/")

    with urlopen(
        f"{base_url}/api/tags",
        timeout=2,
    ) as response:

        payload = json.load(response)

    installed_models = {

        model.get("name")

        for model in payload.get("models", [])
    }

    if LLM_MODEL not in installed_models:

        raise RuntimeError(
            "Configured LLM model unavailable"
        )

    return (
        f"Ollama available with model {LLM_MODEL}."
    )


def check_agent_tools():

    registry = get_tool_registry()

    if set(registry) != EXPECTED_TOOLS:

        raise RuntimeError(
            "Agent tool registry incomplete"
        )

    return "All six intelligence tools registered."


def run_dependency_check(
    name,
    checker,
    required,
):

    started = perf_counter()

    try:

        message = checker()

        status = "available"

    except Exception as exc:

        status = "unavailable"

        message = (
            "Dependency verification failed."
        )

        logger.warning(
            "Readiness dependency unavailable",
            extra={
                "event": "dependency_unavailable",
            },
        )

    return {

        "name": name,

        "status": status,

        "required": required,

        "message": message,

        "execution_ms": round(
            (perf_counter() - started) * 1000,
            3,
        ),
    }


def get_readiness():

    started = perf_counter()

    definitions = [

        ("postgresql", check_database, True),

        ("agent_tools", check_agent_tools, True),

        ("ml_artifact", check_ml_artifact, False),

        ("rag_artifacts", check_rag_artifacts, False),

        ("ollama", check_ollama, False),
    ]

    dependencies = [

        run_dependency_check(
            name,
            checker,
            required,
        )

        for name, checker, required
        in definitions
    ]

    required_failure = any(

        dependency["required"]

        and dependency["status"] == "unavailable"

        for dependency in dependencies
    )

    optional_failure = any(

        not dependency["required"]

        and dependency["status"] == "unavailable"

        for dependency in dependencies
    )

    if required_failure:

        status = "not_ready"

    elif optional_failure:

        status = "degraded"

    else:

        status = "ready"

    return {

        "status": status,

        "dependencies": dependencies,

        "execution_ms": round(
            (perf_counter() - started) * 1000,
            3,
        ),

        "synthetic_data": True,

        "check_type": "lightweight_readiness",

        "limitations": [

            "Artifact checks verify file presence, "
            "not model integrity or inference.",

            "Ollama availability does not guarantee "
            "successful model inference.",

            "Database connectivity does not verify "
            "every operational query.",
        ],
    }