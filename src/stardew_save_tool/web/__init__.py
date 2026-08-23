"""Framework-neutral helpers used by the optional personal web server."""

from .llm import (
    ChatResponse,
    ConnectionTestResult,
    LLMClient,
    LLMError,
    build_chat_url,
    build_models_url,
    chat_completion,
    fetch_models,
    provider_error_hint,
    test_llm_connection,
)
from .security import (
    AuthenticationError,
    RateLimitError,
    Session,
    SessionStore,
    check_access_key,
)
from .settings import AgentConfig, ConfigStore, mask_url, merge_config, validate_url
from .wiki import WikiClient, WikiError, WikiSource, retrieve_wiki, sources_to_context

__all__ = [
    "AgentConfig",
    "AuthenticationError",
    "ChatResponse",
    "ConfigStore",
    "ConnectionTestResult",
    "LLMClient",
    "LLMError",
    "RateLimitError",
    "Session",
    "SessionStore",
    "WikiClient",
    "WikiError",
    "WikiSource",
    "build_chat_url",
    "build_models_url",
    "chat_completion",
    "check_access_key",
    "fetch_models",
    "mask_url",
    "merge_config",
    "provider_error_hint",
    "retrieve_wiki",
    "sources_to_context",
    "test_llm_connection",
    "validate_url",
]
