from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import httpx
import pytest

from stardew_save_tool.web.llm import (
    LLMClient,
    LLMError,
    build_chat_url,
    build_models_url,
    fetch_models,
    test_llm_connection as run_llm_connection_test,
)
from stardew_save_tool.web.security import (
    AGENT_ACCESS_KEY_ENV,
    DEFAULT_AGENT_ACCESS_KEY,
    AuthenticationError,
    RateLimitError,
    SessionStore,
    check_access_key,
)
from stardew_save_tool.web.settings import AgentConfig, ConfigStore, mask_url, merge_config, validate_url
from stardew_save_tool.web.wiki import html_to_text, retrieve_wiki, sources_to_context


def test_mask_url_removes_all_but_expected_hostname_parts() -> None:
    assert mask_url("https://cpa123456.vip/v1/chat") == "cpa******vip"
    assert mask_url("https://api.example.com:8443/openai/v1?token=hidden") == "api******com"
    assert mask_url("http://localhost:11434/v1") == "loc******ost"
    assert mask_url("not a url") == ""


def test_validate_url_and_merge_blank_draft() -> None:
    assert validate_url(" HTTPS://Example.COM/v1/ ") == "https://example.com/v1"
    with pytest.raises(ValueError):
        validate_url("https://user:password@example.com/v1")
    with pytest.raises(ValueError):
        validate_url("https://example.com/v1?key=secret")

    current = AgentConfig(
        base_url="https://cpa123456.vip/v1",
        api_key="secret-token",
        model="model-a",
        proxy_mode="off",
    ).validate(require_complete=True)
    merged = merge_config(current, {"base_url": "", "api_key": "", "model": "model-b"})
    assert merged.base_url == current.base_url
    assert merged.api_key == current.api_key
    assert merged.model == "model-b"

    moved = merge_config(current, {"base_url": "https://new.example/v1"})
    assert moved.base_url == "https://new.example/v1"
    assert moved.api_key == ""

    moved_with_key = merge_config(current, {
        "base_url": "https://new.example/v1",
        "api_key": "replacement-token",
    })
    assert moved_with_key.api_key == "replacement-token"

    proxied = merge_config(current, {
        "proxy_mode": "custom",
        "proxy_url": "http://127.0.0.1:7890",
    })
    assert proxied.api_key == ""


def test_config_store_is_atomic_private_and_public_view_has_no_secrets(tmp_path: Path) -> None:
    path = tmp_path / "private" / "agent-config.json"
    store = ConfigStore(path)
    saved = store.save(AgentConfig(
        base_url="https://cpa123456.vip/v1",
        api_key="sk-super-secret",
        model="test-model",
        proxy_mode="custom",
        proxy_url="http://proxy-user:proxy-password@proxy.example.com:8080",
    ))
    loaded = store.load()
    assert loaded == saved
    assert loaded.api_key == "sk-super-secret"
    if os.name == "posix":
        assert path.stat().st_mode & 0o777 == 0o600

    public = loaded.to_public_dict()
    encoded = json.dumps(public, ensure_ascii=False)
    assert public["base_url_masked"] == "cpa******vip"
    assert public["api_key_configured"] is True
    assert "sk-super-secret" not in encoded
    assert "cpa123456" not in encoded
    assert "proxy-password" not in encoded
    assert "sk-super-secret" not in repr(loaded)
    assert "cpa123456" not in repr(loaded)
    assert not list(path.parent.glob("*.tmp"))


def test_agent_access_key_uses_environment_with_documented_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(AGENT_ACCESS_KEY_ENV, raising=False)
    assert DEFAULT_AGENT_ACCESS_KEY == "admin"
    assert check_access_key("admin") is True
    assert check_access_key("wrong") is False

    monkeypatch.setenv(AGENT_ACCESS_KEY_ENV, "test-custom-agent-key")
    assert check_access_key("test-custom-agent-key") is True
    assert check_access_key("admin") is False

    monkeypatch.setenv(AGENT_ACCESS_KEY_ENV, "")
    assert check_access_key("admin") is True


def test_session_auth_csrf_expiry_and_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    access_key = "test-session-access-key"
    monkeypatch.setenv(AGENT_ACCESS_KEY_ENV, access_key)
    store = SessionStore(session_ttl=8 * 60 * 60, max_failures=2, failure_window=60, block_for=30)
    with pytest.raises(AuthenticationError):
        store.login("wrong", "127.0.0.1", now=100)
    with pytest.raises(AuthenticationError):
        store.login("wrong", "127.0.0.1", now=101)
    with pytest.raises(RateLimitError) as blocked:
        store.login(access_key, "127.0.0.1", now=102)
    assert blocked.value.retry_after == 29

    session = store.login(access_key, "127.0.0.2", now=200)
    assert store.validate(session.token, now=201) == session
    assert store.validate(session.token, csrf_token="bad", require_csrf=True, now=201) is None
    assert store.validate(
        session.token,
        csrf_token=session.csrf_token,
        require_csrf=True,
        now=201,
    ) == session
    assert store.get(session.token, now=200 + 8 * 60 * 60) is None


def test_html_cleaner_and_wiki_retrieval() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        assert request.url.host == "stardewvalleywiki.com"
        assert request.url.path == "/mediawiki/api.php"
        if params.get("action") == "query":
            return httpx.Response(200, json={
                "query": {
                    "search": [
                        {
                            "title": "Ancient Fruit Seeds",
                            "pageid": 12900,
                            "snippet": "A related result",
                        },
                        {
                            "title": "Ancient fruit",
                            "pageid": 12899,
                            "snippet": "An <span class='searchmatch'>ancient</span> crop",
                        },
                    ]
                }
            })
        assert params.get("action") == "parse"
        assert params.get("redirects") == "1"
        return httpx.Response(200, json={
            "parse": {
                "title": "Ancient Fruit",
                "pageid": 393,
                "displaytitle": "<b>Ancient Fruit</b>",
                "text": "<h2>Description</h2><p>This is the article.</p><script>leak()</script><p>Next.</p>",
            }
        })

    sources = asyncio.run(retrieve_wiki(
        "Ancient Fruit",
        limit=1,
        transport=httpx.MockTransport(handler),
    ))
    assert len(sources) == 1
    assert sources[0].title == "Ancient Fruit"
    assert sources[0].url.endswith("Ancient_Fruit")
    assert sources[0].page_id == 393
    assert "This is the article" in sources[0].text
    assert "leak" not in sources[0].text
    assert "[Wiki 1]" in sources_to_context(sources)
    assert html_to_text("<p>A&nbsp;B</p>") == "A B"


def test_llm_chat_and_connection_logs_do_not_leak_secrets() -> None:
    seen_authorization: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_authorization.append(request.headers["Authorization"])
        assert request.url == httpx.URL("https://cpa123456.vip/v1/chat/completions")
        body = json.loads(request.content)
        assert body["model"] == "model-a"
        return httpx.Response(200, json={
            "model": "model-a",
            "choices": [{"message": {"content": "OK"}}],
            "usage": {"total_tokens": 3},
        })

    config = AgentConfig(
        base_url="https://cpa123456.vip/v1",
        api_key="sk-super-secret",
        model="model-a",
    )

    async def exercise() -> tuple[str, dict[str, object]]:
        transport = httpx.MockTransport(handler)
        async with LLMClient(config, transport=transport) as client:
            result = await client.chat([{"role": "user", "content": "test"}])
        tested = await run_llm_connection_test(config, transport=transport)
        return result.text, tested.public_dict()

    text, public = asyncio.run(exercise())
    assert text == "OK"
    assert seen_authorization == ["Bearer sk-super-secret", "Bearer sk-super-secret"]
    encoded = json.dumps(public, ensure_ascii=False)
    assert public["ok"] is True
    assert "cpa******vip" in encoded
    assert "cpa123456" not in encoded
    assert "sk-super-secret" not in encoded


def test_llm_failure_is_sanitized() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="bad key sk-super-secret at cpa123456.vip")

    config = AgentConfig(
        base_url="https://cpa123456.vip/v1",
        api_key="sk-super-secret",
        model="model-a",
    )

    async def exercise() -> str:
        async with LLMClient(config, transport=httpx.MockTransport(handler)) as client:
            try:
                await client.chat([{"role": "user", "content": "test"}])
            except LLMError as exc:
                return str(exc)
        raise AssertionError("expected LLMError")

    message = asyncio.run(exercise())
    assert message == "模型服务返回 HTTP 401"
    assert "secret" not in message
    assert build_chat_url("https://example.com/v1/") == "https://example.com/v1/chat/completions"


@pytest.mark.parametrize(
    ("base_url", "chat_url", "models_url"),
    [
        (
            "https://api.example.com",
            "https://api.example.com/v1/chat/completions",
            "https://api.example.com/v1/models",
        ),
        (
            "https://api.example.com/v1/",
            "https://api.example.com/v1/chat/completions",
            "https://api.example.com/v1/models",
        ),
        (
            "https://api.example.com/custom/v1",
            "https://api.example.com/custom/v1/chat/completions",
            "https://api.example.com/custom/v1/models",
        ),
        (
            "https://cpa.ronglin.vip/ronglin/v1",
            "https://cpa.ronglin.vip/ronglin/v1/chat/completions",
            "https://cpa.ronglin.vip/ronglin/v1/models",
        ),
        (
            "https://api.example.com/v1/chat/completions",
            "https://api.example.com/v1/chat/completions",
            "https://api.example.com/v1/models",
        ),
    ],
)
def test_openai_endpoint_builders_preserve_explicit_api_paths(
    base_url: str,
    chat_url: str,
    models_url: str,
) -> None:
    assert build_chat_url(base_url) == chat_url
    assert build_models_url(base_url) == models_url


def test_fetch_models_is_get_limited_and_deduplicated() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url == httpx.URL("https://cpa.ronglin.vip/ronglin/v1/models")
        assert request.headers["Authorization"] == "Bearer sk-model-secret"
        return httpx.Response(200, json={"data": [
            {"id": "model-b"},
            {"id": "model-a"},
            {"id": "model-b"},
            {"id": " bad\nmodel "},
            {"object": "model"},
            None,
        ]})

    config = AgentConfig(
        base_url="https://cpa.ronglin.vip/ronglin/v1",
        api_key="sk-model-secret",
        model="",
    )
    models = asyncio.run(fetch_models(config, transport=httpx.MockTransport(handler)))
    assert models == ["model-b", "model-a"]


def test_fetch_models_rejects_oversized_and_does_not_echo_400_body() -> None:
    config = AgentConfig(
        base_url="https://api.example.com/v1",
        api_key="sk-private-model-key",
        model="",
    )

    async def exercise(handler: object) -> LLMError:
        with pytest.raises(LLMError) as caught:
            await fetch_models(config, transport=httpx.MockTransport(handler))  # type: ignore[arg-type]
        return caught.value

    too_large = asyncio.run(exercise(
        lambda request: httpx.Response(200, content=b"x" * (1024 * 1024 + 1)),
    ))
    assert str(too_large) == "模型列表响应超过大小限制"

    rejected = asyncio.run(exercise(
        lambda request: httpx.Response(
            400,
            text="bad sk-private-model-key at api.example.com private response",
        ),
    ))
    assert rejected.status_code == 400
    assert str(rejected) == "模型列表接口返回 HTTP 400"
    assert "private" not in str(rejected)


def test_connection_400_log_has_safe_diagnostic_hint() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            text="invalid key sk-diagnostic-secret at cpa.ronglin.vip/ronglin/v1",
        )

    config = AgentConfig(
        base_url="https://cpa.ronglin.vip/ronglin/v1",
        api_key="sk-diagnostic-secret",
        model="model-a",
    )
    result = asyncio.run(run_llm_connection_test(
        config,
        transport=httpx.MockTransport(handler),
    )).public_dict()
    encoded = json.dumps(result, ensure_ascii=False)
    assert result["ok"] is False
    assert "HTTP 400" in encoded
    assert "Base URL" in encoded and "/v1" in encoded
    assert "sk-diagnostic-secret" not in encoded
    assert "cpa.ronglin.vip" not in encoded


def test_llm_rejects_oversized_provider_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x" * (2 * 1024 * 1024 + 1))

    config = AgentConfig(
        base_url="https://example.com/v1",
        api_key="secret",
        model="model-a",
    )

    async def exercise() -> str:
        async with LLMClient(config, transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(LLMError) as caught:
                await client.chat([{"role": "user", "content": "test"}])
        return str(caught.value)

    assert asyncio.run(exercise()) == "模型服务响应超过大小限制"


def test_llm_streaming_openai_events() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["accept"] == "text/event-stream"
        body = (
            'data: {"choices":[{"delta":{"content":"春"}}]}\n\n'
            'data: {"choices":[{"delta":{"content":"天"}}]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, text=body, headers={"Content-Type": "text/event-stream"})

    config = AgentConfig(
        base_url="https://example.com/v1",
        api_key="secret",
        model="model-a",
    )

    async def exercise() -> str:
        async with LLMClient(config, transport=httpx.MockTransport(handler)) as client:
            pieces = [piece async for piece in client.stream_chat([
                {"role": "user", "content": "test"},
            ])]
        return "".join(pieces)

    assert asyncio.run(exercise()) == "春天"


def test_llm_streaming_accepts_nonstream_json_fallback() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["stream"] is True
        return httpx.Response(200, json={
            "model": "model-a",
            "choices": [{"message": {"content": "兼容返回"}}],
        })

    config = AgentConfig(
        base_url="https://example.com/v1",
        api_key="secret",
        model="model-a",
    )

    async def exercise() -> str:
        async with LLMClient(config, transport=httpx.MockTransport(handler)) as client:
            return "".join([piece async for piece in client.stream_chat([
                {"role": "user", "content": "test"},
            ])])

    assert asyncio.run(exercise()) == "兼容返回"
