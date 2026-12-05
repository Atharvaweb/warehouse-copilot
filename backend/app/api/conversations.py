from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from backend.app.schemas.api import (
    ConversationCreateRequest,
    ConversationSummary,
    ConversationListResponse,
    ConversationDetail,
    ChatRequest,
    ChatResponse,
)

from backend.app.services.conversations import (
    ConversationNotFoundError,
    ConversationCapacityError,
    ConversationBusyError,
    InvestigationBusyError,
)


router = APIRouter(
    tags=["Conversations"],
)


def get_manager(request: Request):

    return request.app.state.conversation_manager


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
):

    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": getattr(
                    request.state,
                    "request_id",
                    None,
                ),
            },
        },
    )


@router.post(
    "/conversations",
    response_model=ConversationSummary,
    status_code=201,
)
def create_conversation(
    payload: ConversationCreateRequest,
    request: Request,
):

    manager = get_manager(request)

    try:

        return manager.create(
            title=payload.title
        )

    except ConversationCapacityError:

        return error_response(
            request,
            429,
            "CONVERSATION_CAPACITY_REACHED",
            "Maximum conversation capacity reached.",
        )


@router.get(
    "/conversations",
    response_model=ConversationListResponse,
)
def list_conversations(request: Request):

    manager = get_manager(request)

    conversations = manager.list()

    return {
        "conversations": conversations,
        "total": len(conversations),
    }


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetail,
)
def get_conversation(
    conversation_id: UUID,
    request: Request,
):

    manager = get_manager(request)

    try:

        return manager.get(conversation_id)

    except ConversationNotFoundError:

        return error_response(
            request,
            404,
            "CONVERSATION_NOT_FOUND",
            "Conversation not found.",
        )

    except ConversationBusyError:

        return error_response(
            request,
            409,
            "CONVERSATION_BUSY",
            "Conversation is currently processing.",
        )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=204,
    response_class=Response,
)
def delete_conversation(
    conversation_id: UUID,
    request: Request,
):

    manager = get_manager(request)

    try:

        manager.delete(conversation_id)

        return Response(status_code=204)

    except ConversationNotFoundError:

        return error_response(
            request,
            404,
            "CONVERSATION_NOT_FOUND",
            "Conversation not found.",
        )

    except ConversationBusyError:

        return error_response(
            request,
            409,
            "CONVERSATION_BUSY",
            "Cannot delete an active investigation.",
        )


@router.post(
    "/chat",
    response_model=ChatResponse,
    tags=["Chat"],
)
def chat(
    payload: ChatRequest,
    request: Request,
):

    manager = get_manager(request)

    try:

        result = manager.ask(
            conversation_id=payload.conversation_id,
            message=payload.message,
        )

    except ConversationNotFoundError:

        return error_response(
            request,
            404,
            "CONVERSATION_NOT_FOUND",
            "Conversation not found.",
        )

    except ConversationBusyError:

        return error_response(
            request,
            409,
            "CONVERSATION_BUSY",
            "This conversation is currently processing.",
        )

    except InvestigationBusyError:

        return error_response(
            request,
            503,
            "INVESTIGATION_BUSY",
            "Another investigation is currently running.",
        )

    state = result["state"]

    return ChatResponse(

        request_id=state["request_id"],

        conversation_id=result["conversation_id"],

        original_query=result["original_query"],

        resolved_query=result["resolved_query"],

        context_used=result["context_used"],

        answer=state["final_answer"],

        status=state["status"],

        evidence=state["evidence"],

        citations=state["citations"],

        tool_activity=state["tool_events"],

        warnings=state["warnings"],

        errors=state["errors"],

        tool_call_count=state["tool_call_count"],

        iteration_count=state["iteration_count"],

        execution_ms=state["execution_ms"],

        synthetic_data=True,
    )