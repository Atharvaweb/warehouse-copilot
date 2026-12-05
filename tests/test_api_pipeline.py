from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app

from backend.app.core.api_config import (
    APISettings,
)

from backend.app.services.conversations import (
    ConversationManager,
    ConversationNotFoundError,
    ConversationCapacityError,
    ConversationBusyError,
    InvestigationBusyError,
)


# ==========================================
# API fixtures
# ==========================================


@pytest.fixture
def client():

    with TestClient(create_app()) as test_client:

        yield test_client


@pytest.fixture
def manager():

    return ConversationManager(
        settings=APISettings(
            max_conversations=2,
            conversation_ttl_minutes=5,
            max_concurrent_investigations=1,
        )
    )


# ==========================================
# System endpoints
# ==========================================


def test_health_endpoint(client):

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_root_endpoint(client):

    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["synthetic_data"] is True


def test_request_tracking(client):

    response = client.get("/health")

    assert response.headers.get("X-Request-ID")

    assert float(
        response.headers["X-Response-Time-Ms"]
    ) >= 0


def test_tools_endpoint(client):

    response = client.get("/api/v1/tools")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 6

    assert all(
        tool["read_only"]
        for tool in data["tools"]
    )


def test_system_information(client):

    response = client.get("/api/v1/system/info")

    assert response.status_code == 200

    data = response.json()

    assert data["dataset"]["synthetic"] is True

    assert data["agent"]["registered_tools"] == 6


# ==========================================
# Conversation endpoints
# ==========================================


def test_create_conversation(client):

    response = client.post(
        "/api/v1/conversations",
        json={"title": "Inventory investigation"},
    )

    assert response.status_code == 201

    data = response.json()

    assert data["title"] == "Inventory investigation"
    assert data["turn_count"] == 0


def test_list_conversations(client):

    client.post(
        "/api/v1/conversations",
        json={"title": "First"},
    )

    client.post(
        "/api/v1/conversations",
        json={"title": "Second"},
    )

    response = client.get(
        "/api/v1/conversations"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2


def test_get_conversation(client):

    created = client.post(
        "/api/v1/conversations",
        json={},
    ).json()

    identifier = created["conversation_id"]

    response = client.get(
        f"/api/v1/conversations/{identifier}"
    )

    assert response.status_code == 200
    assert response.json()["history"] == []


def test_delete_conversation(client):

    created = client.post(
        "/api/v1/conversations",
        json={},
    ).json()

    identifier = created["conversation_id"]

    response = client.delete(
        f"/api/v1/conversations/{identifier}"
    )

    assert response.status_code == 204
    assert response.content == b""

    response = client.get(
        f"/api/v1/conversations/{identifier}"
    )

    assert response.status_code == 404


def test_missing_conversation(client):

    response = client.get(
        f"/api/v1/conversations/{uuid4()}"
    )

    assert response.status_code == 404

    assert (
        response.json()["error"]["code"]
        == "CONVERSATION_NOT_FOUND"
    )


def test_missing_chat_conversation(client):

    response = client.post(
        "/api/v1/chat",
        json={
            "conversation_id": str(uuid4()),
            "message": "Show inventory",
        },
    )

    assert response.status_code == 404


# ==========================================
# API validation
# ==========================================


@pytest.mark.parametrize(
    "message",
    ["", "   ", "x" * 2001],
)
def test_invalid_message(client, message):

    response = client.post(
        "/api/v1/chat",
        json={
            "conversation_id": str(uuid4()),
            "message": message,
        },
    )

    assert response.status_code == 422

    assert (
        response.json()["error"]["code"]
        == "VALIDATION_ERROR"
    )


def test_invalid_uuid(client):

    response = client.post(
        "/api/v1/chat",
        json={
            "conversation_id": "invalid",
            "message": "Show inventory",
        },
    )

    assert response.status_code == 422


def test_unknown_request_field(client):

    response = client.post(
        "/api/v1/chat",
        json={
            "conversation_id": str(uuid4()),
            "message": "Show inventory",
            "unexpected": True,
        },
    )

    assert response.status_code == 422


def test_missing_message(client):

    response = client.post(
        "/api/v1/chat",
        json={
            "conversation_id": str(uuid4()),
        },
    )

    assert response.status_code == 422


def test_unknown_endpoint(client):

    response = client.get("/unknown-endpoint")

    assert response.status_code == 404

    assert (
        response.json()["error"]["code"]
        == "NOT_FOUND"
    )


def test_unsupported_http_method(client):

    response = client.post("/health")

    assert response.status_code == 405


# ==========================================
# CORS tests
# ==========================================


def test_allowed_cors_origin(client):

    response = client.options(
        "/api/v1/chat",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers":
                "content-type",
        },
    )

    assert response.status_code == 200

    assert (
        response.headers["access-control-allow-origin"]
        == "http://localhost:5173"
    )


def test_disallowed_cors_origin(client):

    response = client.options(
        "/api/v1/chat",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 400

    assert (
        "access-control-allow-origin"
        not in response.headers
    )


# ==========================================
# Conversation capacity and expiration
# ==========================================


def test_conversation_capacity(manager):

    manager.create("First")
    manager.create("Second")

    with pytest.raises(ConversationCapacityError):

        manager.create("Third")


def test_expired_conversation_removed(manager):

    created = manager.create()

    identifier = created["conversation_id"]

    manager._records[identifier].updated_at -= (
        timedelta(minutes=6)
    )

    assert manager.count() == 0

    with pytest.raises(ConversationNotFoundError):

        manager.get(identifier)


def test_expired_capacity_recovered(manager):

    first = manager.create()
    manager.create()

    identifier = first["conversation_id"]

    manager._records[identifier].updated_at -= (
        timedelta(minutes=6)
    )

    manager.create("Replacement")

    assert manager.count() == 2


# ==========================================
# Investigation concurrency
# ==========================================


def test_concurrent_investigation_protection(
    manager,
    monkeypatch,
):

    first = manager.create("First")
    second = manager.create("Second")

    first_id = first["conversation_id"]
    second_id = second["conversation_id"]

    started = Event()
    release = Event()

    def slow_investigation(message):

        started.set()

        if not release.wait(timeout=10):

            raise TimeoutError(
                "Test investigation timed out"
            )

        return {"status": "test_completed"}

    monkeypatch.setattr(
        manager._records[first_id].session,
        "ask",
        slow_investigation,
    )

    with ThreadPoolExecutor(
        max_workers=1
    ) as pool:

        future = pool.submit(
            manager.ask,
            first_id,
            "Test investigation",
        )

        try:

            assert started.wait(timeout=5)

            with pytest.raises(
                ConversationBusyError
            ):

                manager.ask(
                    first_id,
                    "Duplicate investigation",
                )

            with pytest.raises(
                InvestigationBusyError
            ):

                manager.ask(
                    second_id,
                    "Parallel investigation",
                )

            with pytest.raises(
                ConversationBusyError
            ):

                manager.delete(first_id)

            with pytest.raises(
                ConversationBusyError
            ):

                manager.get(first_id)

        finally:

            release.set()

        assert future.result(timeout=5) == {
            "status": "test_completed",
        }


def test_locks_released_after_failure(
    manager,
    monkeypatch,
):

    first = manager.create()
    second = manager.create()

    first_id = first["conversation_id"]
    second_id = second["conversation_id"]

    def failing_investigation(message):

        raise RuntimeError("Simulated failure")

    def successful_investigation(message):

        return {"status": "completed"}

    monkeypatch.setattr(
        manager._records[first_id].session,
        "ask",
        failing_investigation,
    )

    with pytest.raises(RuntimeError):

        manager.ask(first_id, "Test failure")

    monkeypatch.setattr(
        manager._records[second_id].session,
        "ask",
        successful_investigation,
    )

    result = manager.ask(
        second_id,
        "Test recovery",
    )

    assert result["status"] == "completed"

    manager.delete(first_id)


# ==========================================
# Actual operational integration
# ==========================================


def test_chat_and_followup(client):

    conversation = client.post(
        "/api/v1/conversations",
        json={},
    ).json()

    identifier = conversation["conversation_id"]

    first = client.post(
        "/api/v1/chat",
        json={
            "conversation_id": identifier,
            "message":
                "Show inventory for SYN-CT-00176.",
        },
    )

    assert first.status_code == 200

    data = first.json()

    assert data["status"] == "completed"
    assert data["tool_call_count"] == 1
    assert data["evidence"]
    assert data["citations"]
    assert data["tool_activity"]
    assert "158 EA" in data["answer"]

    second = client.post(
        "/api/v1/chat",
        json={
            "conversation_id": identifier,
            "message":
                "Show its movement history.",
        },
    )

    assert second.status_code == 200

    data = second.json()

    assert data["status"] == "completed"
    assert data["context_used"] is True
    assert data["tool_call_count"] == 1

    assert (
        "SYN-CT-00176"
        in data["resolved_query"]
    )

    history = client.get(
        f"/api/v1/conversations/{identifier}"
    ).json()

    assert history["turn_count"] == 2


def test_chat_clarification(client):

    conversation = client.post(
        "/api/v1/conversations",
        json={},
    ).json()

    response = client.post(
        "/api/v1/chat",
        json={
            "conversation_id":
                conversation["conversation_id"],
            "message":
                "Where is my customer order?",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "clarification_required"
    assert data["tool_call_count"] == 0
    assert not data["evidence"]

# ==========================================
# Dependency readiness
# ==========================================


def mock_available_dependencies(monkeypatch):

    from backend.app.services import readiness

    def available():

        return "Test dependency available"

    for name in [

        "check_database",

        "check_agent_tools",

        "check_ml_artifact",

        "check_rag_artifacts",

        "check_ollama",
    ]:

        monkeypatch.setattr(
            readiness,
            name,
            available,
        )


def test_readiness_all_available(
    client,
    monkeypatch,
):

    mock_available_dependencies(monkeypatch)

    response = client.get("/ready")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ready"

    assert len(data["dependencies"]) == 5

    assert all(

        dependency["status"] == "available"

        for dependency in data["dependencies"]
    )


def test_readiness_optional_failure(
    client,
    monkeypatch,
):

    from backend.app.services import readiness

    mock_available_dependencies(monkeypatch)

    def unavailable():

        raise RuntimeError(
            "Simulated Ollama failure"
        )

    monkeypatch.setattr(
        readiness,
        "check_ollama",
        unavailable,
    )

    response = client.get("/ready")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "degraded"

    ollama = next(

        dependency

        for dependency in data["dependencies"]

        if dependency["name"] == "ollama"
    )

    assert ollama["status"] == "unavailable"

    assert ollama["required"] is False


def test_readiness_required_failure(
    client,
    monkeypatch,
):

    from backend.app.services import readiness

    mock_available_dependencies(monkeypatch)

    def unavailable():

        raise RuntimeError(
            "Simulated database failure"
        )

    monkeypatch.setattr(
        readiness,
        "check_database",
        unavailable,
    )

    response = client.get("/ready")

    assert response.status_code == 503

    data = response.json()

    assert data["status"] == "not_ready"


def test_readiness_hides_internal_errors(
    client,
    monkeypatch,
):

    from backend.app.services import readiness

    mock_available_dependencies(monkeypatch)

    def unavailable():

        raise RuntimeError(
            "SENSITIVE_INTERNAL_TEST_VALUE"
        )

    monkeypatch.setattr(
        readiness,
        "check_database",
        unavailable,
    )

    response = client.get("/ready")

    assert response.status_code == 503

    assert (
        "SENSITIVE_INTERNAL_TEST_VALUE"
        not in response.text
    )


def test_health_independent_of_readiness(
    client,
    monkeypatch,
):

    from backend.app.services import readiness

    mock_available_dependencies(monkeypatch)

    def unavailable():

        raise RuntimeError(
            "Simulated database failure"
        )

    monkeypatch.setattr(
        readiness,
        "check_database",
        unavailable,
    )

    assert client.get("/ready").status_code == 503

    assert client.get("/health").status_code == 200