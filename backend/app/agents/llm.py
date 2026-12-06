import logging

from functools import lru_cache

from langchain_core.language_models.chat_models import (
    BaseChatModel,
)

from langchain_ollama import ChatOllama

from backend.app.agents.config import (
    LLM_PROVIDER,
    LLM_MODEL,
    OLLAMA_BASE_URL,
    LLM_TEMPERATURE,
    LLM_CONTEXT_WINDOW,
    LLM_MAX_OUTPUT_TOKENS,
    LLM_KEEP_ALIVE,
    LLM_TIMEOUT_SECONDS,
    LLM_CPU_THREADS,
)

from backend.app.agents.tool_registry import (
    get_registered_tools,
)


logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_llm() -> BaseChatModel:

    provider = LLM_PROVIDER.strip().lower()

    if provider != "ollama":

        raise ValueError(
            f"Unsupported LLM provider: {provider}"
        )

    logger.info(
        "Initializing LLM client | provider=%s | model=%s",
        provider,
        LLM_MODEL,
    )

    return ChatOllama(

        model=LLM_MODEL,

        base_url=OLLAMA_BASE_URL,

        temperature=LLM_TEMPERATURE,

        num_ctx=LLM_CONTEXT_WINDOW,

        num_predict=LLM_MAX_OUTPUT_TOKENS,

        num_thread=LLM_CPU_THREADS,

        keep_alive=LLM_KEEP_ALIVE,

        client_kwargs={
            "timeout": LLM_TIMEOUT_SECONDS,
        },
    )


@lru_cache(maxsize=64)
def get_tool_calling_llm(
    candidate_tools: tuple[str, ...] | None = None,
):

    registered = {

        tool.name: tool

        for tool in get_registered_tools()
    }

    if candidate_tools is None:

        selected_names = tuple(
            registered
        )

    else:

        selected_names = tuple(
            dict.fromkeys(candidate_tools)
        )

    if not selected_names:

        raise ValueError(
            "At least one tool is required"
        )

    unknown = (
        set(selected_names)
        - set(registered)
    )

    if unknown:

        raise ValueError(
            "Unknown or unauthorised "
            "candidate tools"
        )

    selected_tools = [

        registered[name]

        for name in selected_names
    ]

    logger.info(

        "Binding focused LLM tools | "
        "count=%s | tools=%s",

        len(selected_tools),

        selected_names,
    )

    llm = get_llm()

    return llm.bind_tools(
        selected_tools
    )