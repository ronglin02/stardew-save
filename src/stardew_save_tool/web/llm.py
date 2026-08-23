"""OpenAI-compatible model client with secret-safe diagnostics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
import time
from typing import Any, AsyncIterator, Mapping, Sequence
from urllib.parse import urlsplit, urlunsplit

import httpx

from .settings import AgentConfig, mask_url, validate_url


MAX_LLM_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_MODELS_RESPONSE_BYTES = 1024 * 1024
MAX_LLM_OUTPUT_CHARS = 128_000
MAX_MODEL_COUNT = 1_000
MAX_MODEL_ID_CHARS = 200


class LLMError(Exception):
    """A sanitized model error that is safe to show in the browser."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class ChatResponse:
    text: str
    model: str
    usage: dict[str, Any]


@dataclass(frozen=True)
class TestLog:
    time: str
    level: str
    message: str

    def public_dict(self) -> dict[str, str]:
        return {"time": self.time, "level": self.level, "message": self.message}


@dataclass(frozen=True)
class ConnectionTestResult:
    ok: bool
    logs: tuple[TestLog, ...]
    latency_ms: int | None = None

    def public_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "latency_ms": self.latency_ms,
            "logs": [entry.public_dict() for entry in self.logs],
        }


def _api_base_url(base_url: str) -> str:
    """Normalize a configured API root without dropping a custom path prefix.

    A hostname-only URL gets the conventional ``/v1`` prefix.  Any explicit
    path is treated as intentional, so roots such as ``/custom/v1`` and
    ``/ronglin/v1`` remain intact.  Accepting a full endpoint is useful when
    correcting older saved configurations.
    """

    base = validate_url(str(base_url or ""), field_name="Base URL")
    parsed = urlsplit(base)
    path = parsed.path.rstrip("/")
    for suffix in ("/chat/completions", "/models"):
        if path.endswith(suffix):
            path = path[: -len(suffix)].rstrip("/")
            break
    if not path:
        path = "/v1"
    return urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))


def build_chat_url(base_url: str) -> str:
    return _api_base_url(base_url) + "/chat/completions"


def build_models_url(base_url: str) -> str:
    return _api_base_url(base_url) + "/models"


def _client_options(config: AgentConfig, timeout: float) -> dict[str, Any]:
    options: dict[str, Any] = {
        "timeout": httpx.Timeout(timeout, connect=min(timeout, 10.0)),
        "follow_redirects": False,
        "headers": {
            "Authorization": f"Bearer {config.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Accept-Encoding": "identity",
            "User-Agent": "StardewSaveTool/0.4",
        },
    }
    if config.proxy_mode == "off":
        options["trust_env"] = False
    elif config.proxy_mode == "environment":
        options["trust_env"] = True
    elif config.proxy_mode == "custom":
        if not config.proxy_url:
            raise ValueError("custom 代理模式需要代理 URL")
        options["trust_env"] = False
        options["proxy"] = config.proxy_url
    else:
        raise ValueError("未知代理模式")
    return options


def _content_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return ""


async def _read_limited_response(
    response: httpx.Response,
    maximum: int = MAX_LLM_RESPONSE_BYTES,
    *,
    too_large_message: str = "模型服务响应超过大小限制",
) -> bytes:
    """Read a provider response without allowing an unbounded body allocation."""

    declared = response.headers.get("content-length")
    if declared:
        try:
            if int(declared) > maximum:
                raise LLMError(too_large_message)
        except ValueError:
            # A malformed upstream length is not trusted; the streaming counter
            # below remains authoritative and bounded.
            pass
    body = bytearray()
    async for chunk in response.aiter_bytes():
        if len(body) + len(chunk) > maximum:
            body.clear()
            raise LLMError(too_large_message)
        body.extend(chunk)
    return bytes(body)


def _public_usage(value: object) -> dict[str, int | float]:
    """Keep only the standard numeric counters returned by compatible APIs."""

    if not isinstance(value, Mapping):
        return {}
    result: dict[str, int | float] = {}
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        item = value.get(key)
        if isinstance(item, (int, float)) and not isinstance(item, bool):
            result[key] = item
    return result


def _parse_chat_response(body: bytes, fallback_model: str) -> ChatResponse:
    try:
        value = json.loads(body)
        choice = value["choices"][0]
        text = _content_text(choice["message"]["content"])
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, KeyError, IndexError) as exc:
        raise LLMError("模型服务返回了无效响应") from exc
    if len(text) > MAX_LLM_OUTPUT_CHARS:
        raise LLMError("模型服务返回的文本超过大小限制")
    returned_model = str(value.get("model") or fallback_model)[:200]
    return ChatResponse(text=text, model=returned_model, usage=_public_usage(value.get("usage")))


class LLMClient:
    """Reusable async client for one validated Agent configuration snapshot."""

    def __init__(
        self,
        config: AgentConfig,
        *,
        timeout: float = 90.0,
        client: httpx.AsyncClient | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.config = config.validate(require_complete=True)
        self.chat_url = build_chat_url(self.config.base_url)
        self._owns_client = client is None
        if client is None:
            try:
                options = _client_options(self.config, timeout)
                if transport is not None:
                    options["transport"] = transport
                client = httpx.AsyncClient(**options)
            except (TypeError, ValueError) as exc:
                raise LLMError("模型客户端配置无效") from exc
        self._client = client

    async def __aenter__(self) -> "LLMClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    @staticmethod
    def _payload(
        model: str,
        messages: Sequence[Mapping[str, Any]],
        *,
        max_tokens: int,
        temperature: float,
        stream: bool,
    ) -> dict[str, Any]:
        if not messages:
            raise ValueError("消息列表不能为空")
        if max_tokens <= 0 or max_tokens > 32_768:
            raise ValueError("max_tokens 超出允许范围")
        return {
            "model": model,
            "messages": [dict(message) for message in messages],
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
            "stream": stream,
        }

    @staticmethod
    def _raise_for_status(response: httpx.Response, *, service: str = "模型服务") -> None:
        if response.status_code < 200 or response.status_code >= 300:
            raise LLMError(
                f"{service}返回 HTTP {response.status_code}",
                status_code=response.status_code,
            )

    async def chat(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        max_tokens: int = 2048,
        temperature: float = 0.3,
    ) -> ChatResponse:
        payload = self._payload(
            self.config.model,
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=False,
        )
        try:
            async with self._client.stream("POST", self.chat_url, json=payload) as response:
                self._raise_for_status(response)
                body = await _read_limited_response(response)
        except LLMError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMError("模型服务请求超时") from exc
        except httpx.HTTPError as exc:
            raise LLMError("模型服务连接失败") from exc
        return _parse_chat_response(body, self.config.model)

    async def stream_chat(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        max_tokens: int = 2048,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        payload = self._payload(
            self.config.model,
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=True,
        )
        try:
            async with self._client.stream(
                "POST",
                self.chat_url,
                json=payload,
                headers={"Accept": "text/event-stream"},
            ) as response:
                self._raise_for_status(response)
                # A few compatible gateways accept ``stream: true`` but still
                # return one ordinary Chat Completions JSON document.  Treat
                # that as a one-chunk stream instead of leaving the UI blank.
                content_type = response.headers.get("content-type", "").lower()
                if "application/json" in content_type:
                    body = await _read_limited_response(response)
                    result = _parse_chat_response(body, self.config.model)
                    if result.text:
                        yield result.text
                    return
                received = 0
                emitted = 0
                buffer = bytearray()
                raw_body = bytearray()
                done = False
                async for chunk in response.aiter_bytes():
                    if received + len(chunk) > MAX_LLM_RESPONSE_BYTES:
                        raise LLMError("模型服务响应超过大小限制")
                    received += len(chunk)
                    buffer.extend(chunk)
                    raw_body.extend(chunk)
                    while b"\n" in buffer:
                        raw_line, _, remainder = buffer.partition(b"\n")
                        buffer = bytearray(remainder)
                        line = raw_line.rstrip(b"\r")
                        if not line.startswith(b"data:"):
                            continue
                        try:
                            data = line[5:].strip().decode("utf-8")
                        except UnicodeDecodeError:
                            continue
                        if data == "[DONE]":
                            done = True
                            break
                        try:
                            value = json.loads(data)
                            delta = value["choices"][0].get("delta", {})
                            text = _content_text(delta.get("content"))
                        except (json.JSONDecodeError, TypeError, KeyError, IndexError):
                            continue
                        if text:
                            emitted += len(text)
                            if emitted > MAX_LLM_OUTPUT_CHARS:
                                raise LLMError("模型服务返回的文本超过大小限制")
                            yield text
                    if done:
                        break
                if not emitted and raw_body:
                    # Content-Type is not always accurate on small self-hosted
                    # gateways, so make one bounded JSON fallback attempt.
                    try:
                        result = _parse_chat_response(bytes(raw_body), self.config.model)
                    except LLMError:
                        return
                    if result.text:
                        yield result.text
        except LLMError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMError("模型服务请求超时") from exc
        except httpx.HTTPError as exc:
            raise LLMError("模型服务连接失败") from exc


def _models_config(config: AgentConfig) -> AgentConfig:
    checked = config.validate(require_complete=False)
    if not checked.base_url or not checked.api_key:
        raise ValueError("请先配置 Base URL 和 API Key")
    return checked


def _parse_models_response(body: bytes) -> list[str]:
    try:
        value = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LLMError("模型列表接口返回了无效 JSON") from exc
    if not isinstance(value, Mapping) or not isinstance(value.get("data"), list):
        raise LLMError("模型列表接口缺少 data 数组")

    models: list[str] = []
    seen: set[str] = set()
    for row in value["data"]:
        if not isinstance(row, Mapping):
            continue
        identifier = row.get("id")
        if not isinstance(identifier, str):
            continue
        identifier = identifier.strip()
        if (
            not identifier
            or len(identifier) > MAX_MODEL_ID_CHARS
            or not identifier.isprintable()
        ):
            continue
        if identifier in seen:
            continue
        if len(models) >= MAX_MODEL_COUNT:
            raise LLMError("模型列表条目过多")
        seen.add(identifier)
        models.append(identifier)
    return models


async def fetch_models(
    config: AgentConfig,
    *,
    timeout: float = 30.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[str]:
    """Fetch an OpenAI-compatible model list without exposing error bodies."""

    checked = _models_config(config)
    try:
        options = _client_options(checked, timeout)
        if transport is not None:
            options["transport"] = transport
        client = httpx.AsyncClient(**options)
    except (TypeError, ValueError) as exc:
        raise LLMError("模型客户端配置无效") from exc

    try:
        async with client:
            async with client.stream("GET", build_models_url(checked.base_url)) as response:
                LLMClient._raise_for_status(response, service="模型列表接口")
                body = await _read_limited_response(
                    response,
                    MAX_MODELS_RESPONSE_BYTES,
                    too_large_message="模型列表响应超过大小限制",
                )
    except LLMError:
        raise
    except httpx.TimeoutException as exc:
        raise LLMError("模型列表请求超时") from exc
    except httpx.HTTPError as exc:
        raise LLMError("模型列表连接失败") from exc
    return _parse_models_response(body)


def _test_log(level: str, message: str) -> TestLog:
    return TestLog(time=datetime.now().astimezone().strftime("%H:%M:%S"), level=level, message=message)


def _safe_log_value(value: object, limit: int = 200) -> str:
    """Keep configured display values from injecting extra log lines."""

    text = " ".join(str(value).split())
    return text[:limit]


def provider_error_hint(error: LLMError) -> str | None:
    """Return a status-only troubleshooting hint safe for browser logs."""

    status = error.status_code
    if status == 400:
        return "请求已到达服务，但参数被拒绝；请核对 Base URL 路径（通常以 /v1 结尾）、模型名称与 OpenAI 兼容性"
    if status in {401, 403}:
        return "服务已响应但拒绝授权；请重新填写 API Key 并确认其模型权限"
    if status == 404:
        return "服务未找到兼容接口；请核对 Base URL 的路径前缀与 /v1"
    if status == 429:
        return "服务正在限流或额度不足，请稍后重试"
    if status is not None and status >= 500:
        return "上游模型服务暂时异常，请稍后重试"
    return None


async def test_llm_connection(
    config: AgentConfig,
    *,
    timeout: float = 30.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> ConnectionTestResult:
    """Run a minimal completion test and return only allow-listed log fields."""

    logs: list[TestLog] = []
    try:
        checked = config.validate(require_complete=True)
    except ValueError as exc:
        logs.append(_test_log("error", str(exc)))
        return ConnectionTestResult(ok=False, logs=tuple(logs))

    logs.append(_test_log("info", "配置检查通过"))
    logs.append(_test_log("info", f"连接 {mask_url(checked.base_url)}"))
    logs.append(_test_log("info", f"代理模式：{checked.proxy_mode}"))
    started = time.perf_counter()
    try:
        async with LLMClient(checked, timeout=timeout, transport=transport) as client:
            response = await client.chat(
                [{"role": "user", "content": "连接测试：请只回复 OK"}],
                max_tokens=8,
                temperature=0.0,
            )
    except LLMError as exc:
        latency = int((time.perf_counter() - started) * 1000)
        # LLMError and validation messages are deliberately constructed without
        # request URLs, response bodies, keys or proxy credentials.
        logs.append(_test_log("error", str(exc)))
        hint = provider_error_hint(exc)
        if hint:
            logs.append(_test_log("info", hint))
        return ConnectionTestResult(ok=False, logs=tuple(logs), latency_ms=latency)
    except ValueError:
        latency = int((time.perf_counter() - started) * 1000)
        logs.append(_test_log("error", "模型客户端配置无效"))
        return ConnectionTestResult(ok=False, logs=tuple(logs), latency_ms=latency)

    latency = int((time.perf_counter() - started) * 1000)
    logs.append(_test_log(
        "success",
        f"模型 {_safe_log_value(checked.model)} 响应正常，耗时 {latency} ms",
    ))
    return ConnectionTestResult(ok=True, logs=tuple(logs), latency_ms=latency)


# Pytest otherwise treats a directly imported public helper as a test function.
test_llm_connection.__test__ = False


async def chat_completion(
    config: AgentConfig,
    messages: Sequence[Mapping[str, Any]],
    *,
    max_tokens: int = 2048,
    temperature: float = 0.3,
    timeout: float = 90.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> ChatResponse:
    async with LLMClient(config, timeout=timeout, transport=transport) as client:
        return await client.chat(messages, max_tokens=max_tokens, temperature=temperature)


__all__ = [
    "ChatResponse",
    "ConnectionTestResult",
    "LLMClient",
    "LLMError",
    "TestLog",
    "build_chat_url",
    "build_models_url",
    "chat_completion",
    "fetch_models",
    "provider_error_hint",
    "test_llm_connection",
]
