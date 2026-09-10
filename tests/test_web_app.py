from __future__ import annotations

import asyncio
import importlib
import json
import os
from pathlib import Path
import time
import zlib

from fastapi.testclient import TestClient
import pytest

from stardew_save_tool.web.llm import LLMError
from stardew_save_tool.web.security import DEFAULT_SESSION_TTL, Session, SessionStore
from stardew_save_tool.web.settings import AgentConfig, ConfigStore
from stardew_save_tool.web.wiki import WikiSource


FIXTURE = Path(__file__).parent / "fixtures" / "sample_1_6.xml"
TEST_AGENT_ACCESS_KEY = "test-only-agent-access-key"
webapp = importlib.import_module("stardew_save_tool.web.app")


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("STARDEW_AGENT_ACCESS_KEY", TEST_AGENT_ACCESS_KEY)
    monkeypatch.setattr(webapp, "CONFIG_STORE", ConfigStore(tmp_path / "data" / "agent-config.json"))
    monkeypatch.setattr(webapp, "SESSIONS", SessionStore())
    monkeypatch.setattr(webapp, "CONTEXTS", webapp.ContextStore())
    with TestClient(webapp.app) as active:
        yield active


def login(client: TestClient) -> tuple[str, dict[str, str]]:
    response = client.post("/api/_agent/auth", json={"secret": TEST_AGENT_ACCESS_KEY})
    assert response.status_code == 200
    return response.json()["csrf_token"], {"X-CSRF-Token": response.json()["csrf_token"]}


def sse_events(response: object) -> list[tuple[str, dict[str, object]]]:
    text = getattr(response, "text")
    events: list[tuple[str, dict[str, object]]] = []
    for frame in text.strip().split("\n\n"):
        lines = frame.splitlines()
        event = next(line[7:] for line in lines if line.startswith("event: "))
        data = next(line[6:] for line in lines if line.startswith("data: "))
        events.append((event, json.loads(data)))
    return events


@pytest.mark.parametrize(
    ("question", "query"),
    [
        ("上古水果怎么处理？", "Ancient Fruit"),
        ("骷髅洞穴和矿井有什么区别？", "Skull Cavern"),
        ("阿比盖尔最喜欢什么礼物？", "Abigail"),
        ("Rainbow Trout 在哪个季节？", "Rainbow Trout"),
        ("结合 MD 看看我的社区中心还缺什么？", "Community Center"),
        ("PC 版铱矿石怎么刷？", "Iridium Ore"),
        ("1.6 NPC 好感怎么提升？", "Friendship"),
        ("API 不重要，古代种子怎么用？", "Ancient Seeds"),
        ("玛妮的牧场几点开门？", "Marnie's Ranch"),
        ("齐先生的核桃房怎么解锁？", "Qi's Walnut Room"),
        ("星之果实餐吧今天卖什么？", "The Stardrop Saloon"),
        ("这周优先做什么？", "Stardew Valley"),
    ],
)
def test_chinese_questions_map_to_english_wiki_queries(question: str, query: str) -> None:
    assert webapp._wiki_query(question) == query


def test_agent_wiki_uses_two_results_and_one_page_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, int]] = []

    async def fake_retrieve(query: str, *, limit: int, **kwargs: object) -> list[WikiSource]:
        calls.append((query, limit))
        if len(calls) == 1:
            return []
        return [WikiSource(title="Wiki", url="https://wiki.example/", text="fallback")]

    monkeypatch.setattr(webapp, "retrieve_wiki", fake_retrieve)
    sources = asyncio.run(webapp._wiki_for_question(
        "上古水果怎么处理？",
        AgentConfig(proxy_mode="off"),
    ))
    assert calls == [("Ancient Fruit", 2), ("Stardew Valley", 1)]
    assert len(sources) == 1


def test_selected_context_default_never_exceeds_fourteen_thousand_characters() -> None:
    markdown = "# 总览\n" + "A" * 10_000 + "\n## 完美度\n" + "B" * 10_000 + "\n## 库存\n" + "C" * 10_000
    selected = webapp._select_context(markdown, "库存和完美度")
    assert len(selected) <= 14_000
    assert "完美度" in selected


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("帮我看看动物情况", "ANIMAL-DETAIL"),
        ("接下来有哪些优先任务？", "QUEST-DETAIL"),
    ],
)
def test_selected_context_matches_short_words_inside_chinese_phrases(
    question: str,
    expected: str,
) -> None:
    markdown = (
        "# 存档总览\n" + "O" * 13_500
        + "\n### 建筑与动物\nANIMAL-DETAIL\n" + "A" * 2_000
        + "\n#### 当前任务\nQUEST-DETAIL\n" + "Q" * 2_000
    )
    selected = webapp._select_context(markdown, question)
    assert len(selected) <= 14_000
    assert expected in selected


def test_agent_context_defaults_to_24_hours_and_is_session_bound() -> None:
    assert webapp.CONTEXT_TTL == 24 * 60 * 60
    assert DEFAULT_SESSION_TTL == 24 * 60 * 60
    first = Session(token="first", csrf_token="csrf-1", created_at=1, expires_at=99999999999)
    second = Session(token="second", csrf_token="csrf-2", created_at=1, expires_at=99999999999)
    store = webapp.ContextStore(ttl=webapp.CONTEXT_TTL)

    before = time.time()
    context_id, value = store.put(first, "# save context", "Farm")
    assert before + webapp.CONTEXT_TTL <= value.expires_at <= time.time() + webapp.CONTEXT_TTL
    assert store.get(first, context_id) is not None
    assert store.get(second, context_id) is None
    second_id, _ = store.put(second, "# another player", "Other")
    replacement_id, _ = store.put(first, "# replacement", "New Farm")
    assert replacement_id != context_id
    assert store.get(first, context_id) is None
    assert store.get(first, replacement_id) is not None
    assert store.get(second, second_id) is not None
    assert store.remove_owner(first) == 1
    assert store.get(first, replacement_id) is None
    assert store.get(second, second_id) is not None


def test_pages_health_and_hidden_headers(client: TestClient) -> None:
    home = client.get("/")
    assert home.status_code == 200
    assert "榕林的星露谷小工具" in home.text
    assert "data-agent-entry" in home.text and "<svg" in home.text
    assert home.text.count("data-format=") == 3
    assert 'id="preview"' in home.text
    predictor = client.get("/predictor")
    assert predictor.status_code == 200
    assert "全程本地预测" in predictor.text
    predictor_csp = predictor.headers["content-security-policy"]
    assert "script-src 'self'" in predictor_csp
    assert "connect-src 'none'" in predictor_csp
    assert "frame-ancestors 'none'" in predictor_csp
    assert "'unsafe-inline'" not in predictor_csp.split("style-src", 1)[0]
    hidden = client.get("/_valley-agent")
    assert hidden.status_code == 200
    assert hidden.headers["x-robots-tag"] == "noindex, nofollow"
    assert hidden.headers["referrer-policy"] == "no-referrer"
    assert client.get("/api/health").json()["status"] == "ok"


def test_report_upload_is_memory_only_and_returns_three_formats(client: TestClient) -> None:
    response = client.post(
        "/api/reports?detail=summary&redact=true",
        content=FIXTURE.read_bytes(),
        headers={"Content-Type": "application/octet-stream", "X-Save-Filename": "..%2Fprivate%2FFarm_Save"},
    )
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"].startswith("no-store")
    value = response.json()
    assert value["summary"]["farm_name"] == "<已隐藏>"
    assert "<!doctype html>" in value["html"]
    assert "# 星露谷物语精简规划报告" in value["md"]
    assert json.loads(value["json"])["metadata"]["source"] == "<已隐藏>"


def test_report_rejects_invalid_and_declared_oversize(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    invalid = client.post("/api/reports", content=b"not xml")
    assert invalid.status_code == 400
    too_large = client.post(
        "/api/reports",
        content=b"x",
        headers={"Content-Length": str(webapp.REPORT_PARSE_LIMIT + 1)},
    )
    assert too_large.status_code == 413

    monkeypatch.setattr(webapp, "REPORT_PARSE_LIMIT", 1024)
    expanded_too_large = client.post("/api/reports", content=zlib.compress(b"x" * 1025))
    assert expanded_too_large.status_code == 413


def test_agent_auth_config_masking_context_and_logout(client: TestClient) -> None:
    assert client.get("/api/_agent/admin/config").status_code == 401
    assert client.post("/api/_agent/auth", json={"secret": "wrong"}).status_code == 401
    csrf, headers = login(client)
    session = client.get("/api/_agent/session")
    assert session.status_code == 200
    assert session.json()["csrf_token"] == csrf

    saved = client.patch(
        "/api/_agent/admin/config",
        headers=headers,
        json={
            "base_url": "https://cpa123456.vip/v1",
            "api_key": "sk-private-test",
            "model": "MODEL",
            "proxy_mode": "off",
        },
    )
    assert saved.status_code == 200, saved.text
    encoded = saved.text
    assert saved.json()["base_url_masked"] == "cpa******vip"
    assert saved.json()["model"] == "MODEL"
    assert "sk-private-test" not in encoded
    assert "cpa123456" not in encoded

    context = client.post(
        "/api/_agent/context",
        content=FIXTURE.read_bytes(),
        headers={**headers, "X-Save-Filename": "Farm_123"},
    )
    assert context.status_code == 200, context.text
    assert context.json()["context_id"]
    assert context.json()["characters"] > 1000
    assert context.json()["label"] == "青山 · 精简规划版"
    assert context.json()["expires_in"] == 24 * 60 * 60
    active_session = webapp.SESSIONS.get(client.cookies.get(webapp.SESSION_COOKIE))
    assert active_session is not None
    stored = webapp.CONTEXTS.get(active_session, context.json()["context_id"])
    assert stored is not None
    assert "# 星露谷物语精简规划报告" in stored.markdown
    assert "NPC 名册（完整）" not in stored.markdown

    assert client.delete("/api/_agent/session").status_code == 403
    assert client.delete("/api/_agent/session", headers=headers).status_code == 200
    assert client.get("/api/_agent/session").status_code == 401


def test_agent_context_delete_requires_csrf_and_removes_attachment(client: TestClient) -> None:
    assert client.delete("/api/_agent/context").status_code == 401
    _, headers = login(client)
    uploaded = client.post(
        "/api/_agent/context",
        content=b"# private save context",
        headers={**headers, "X-Save-Filename": "report.md"},
    )
    assert uploaded.status_code == 200
    context_id = uploaded.json()["context_id"]
    active_session = webapp.SESSIONS.get(client.cookies.get(webapp.SESSION_COOKIE))
    assert active_session is not None
    assert webapp.CONTEXTS.get(active_session, context_id) is not None

    assert client.delete("/api/_agent/context").status_code == 403
    removed = client.delete("/api/_agent/context", headers=headers)
    assert removed.status_code == 200
    assert removed.json() == {"ok": True, "removed": True}
    assert webapp.CONTEXTS.get(active_session, context_id) is None
    assert client.delete("/api/_agent/context", headers=headers).json()["removed"] is False


def test_agent_transport_change_never_reuses_stored_key(client: TestClient) -> None:
    _, headers = login(client)
    initial = client.patch(
        "/api/_agent/admin/config",
        headers=headers,
        json={
            "base_url": "https://provider.example/v1",
            "api_key": "old-private-key",
            "model": "MODEL",
        },
    )
    assert initial.status_code == 200
    assert initial.json()["api_key_configured"] is True

    moved = client.patch(
        "/api/_agent/admin/config",
        headers=headers,
        json={"base_url": "https://other.example/v1"},
    )
    assert moved.status_code == 200
    assert moved.json()["api_key_configured"] is False
    assert webapp.CONFIG_STORE.load().api_key == ""


def test_admin_models_requires_auth_csrf_and_returns_masked_logs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert client.post("/api/_agent/admin/models", json={}).status_code == 401
    _, headers = login(client)
    assert client.post("/api/_agent/admin/models", json={}).status_code == 403

    observed: dict[str, object] = {}

    async def fake_fetch(config: object, **kwargs: object) -> list[str]:
        observed["config"] = config
        observed["kwargs"] = kwargs
        return ["model-b", "model-a"]

    monkeypatch.setattr(webapp, "fetch_models", fake_fetch)
    response = client.post(
        "/api/_agent/admin/models",
        headers=headers,
        json={
            "base_url": "https://cpa.ronglin.vip/ronglin/v1",
            "api_key": "sk-browser-private",
            "proxy_mode": "off",
        },
    )
    assert response.status_code == 200, response.text
    value = response.json()
    assert value["ok"] is True
    assert value["models"] == ["model-b", "model-a"]
    encoded = response.text
    assert "cpa******vip" in encoded
    assert "sk-browser-private" not in encoded
    assert "cpa.ronglin.vip" not in encoded
    assert "/ronglin/v1" not in encoded
    config = observed["config"]
    assert getattr(config, "base_url") == "https://cpa.ronglin.vip/ronglin/v1"
    assert getattr(config, "api_key") == "sk-browser-private"


def test_admin_models_transport_change_does_not_send_stored_key(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, headers = login(client)
    saved = client.patch(
        "/api/_agent/admin/config",
        headers=headers,
        json={
            "base_url": "https://provider.example/v1",
            "api_key": "old-private-key",
            "model": "model-a",
        },
    )
    assert saved.status_code == 200
    called = False

    async def must_not_fetch(config: object, **kwargs: object) -> list[str]:
        nonlocal called
        called = True
        return []

    monkeypatch.setattr(webapp, "fetch_models", must_not_fetch)
    response = client.post(
        "/api/_agent/admin/models",
        headers=headers,
        json={"base_url": "https://other.example/custom/v1"},
    )
    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert response.json()["models"] == []
    assert called is False
    assert "old-private-key" not in response.text
    # Previewing must not mutate the stored, still-valid configuration either.
    assert webapp.CONFIG_STORE.load().api_key == "old-private-key"


def test_admin_models_http_400_log_is_diagnostic_and_secret_free(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, headers = login(client)

    async def rejected(config: object, **kwargs: object) -> list[str]:
        raise LLMError("模型列表接口返回 HTTP 400", status_code=400)

    monkeypatch.setattr(webapp, "fetch_models", rejected)
    response = client.post(
        "/api/_agent/admin/models",
        headers=headers,
        json={
            "base_url": "https://cpa.ronglin.vip/ronglin/v1",
            "api_key": "sk-never-log-this",
        },
    )
    assert response.status_code == 200
    value = response.json()
    assert value["ok"] is False and value["models"] == []
    assert "HTTP 400" in response.text
    assert "Base URL" in response.text and "/v1" in response.text
    assert "sk-never-log-this" not in response.text
    assert "cpa.ronglin.vip" not in response.text


def test_agent_chat_reads_wiki_and_uses_bound_context(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, headers = login(client)
    client.patch(
        "/api/_agent/admin/config",
        headers=headers,
        json={"base_url": "https://api.example.com/v1", "api_key": "secret", "model": "MODEL"},
    )
    context = client.post(
        "/api/_agent/context",
        content=b"# Detailed save\n\n## Inventory\nAncient Fruit x 20",
        headers={**headers, "X-Save-Filename": "report.md"},
    ).json()
    observed: dict[str, object] = {}

    async def fake_wiki(question: str, config: object) -> list[WikiSource]:
        observed["question"] = question
        return [WikiSource(title="上古水果", url="https://wiki.example/source", text="上古水果可用于酿酒。")]

    class FakeLLMClient:
        def __init__(self, config: object, **kwargs: object) -> None:
            observed["config"] = config
            observed["client_kwargs"] = kwargs

        async def __aenter__(self) -> "FakeLLMClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def stream_chat(
            self,
            messages: list[dict[str, str]],
            **kwargs: object,
        ):
            observed["messages"] = messages
            observed["stream_kwargs"] = kwargs
            yield "建议先酿制"
            yield "上古水果酒。[Wiki 1]"

    monkeypatch.setattr(webapp, "_wiki_for_question", fake_wiki)
    monkeypatch.setattr(webapp, "LLMClient", FakeLLMClient)
    response = client.post(
        "/api/_agent/chat",
        headers=headers,
        json={
            "message": "上古水果怎么处理？",
            "history": [],
            "include_context": True,
            "context_id": context["context_id"],
        },
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "no-store" in response.headers["cache-control"]
    assert response.headers["x-accel-buffering"] == "no"
    assert response.headers["connection"] == "keep-alive"
    events = sse_events(response)
    assert [event for event, _ in events] == ["meta", "meta", "delta", "delta", "done"]
    assert events[0][1]["phase"] == "wiki"
    assert events[1][1]["phase"] == "model"
    assert events[1][1]["context_used"] is True
    assert events[1][1]["sources"][0]["title"] == "上古水果"  # type: ignore[index]
    assert "".join(row["text"] for event, row in events if event == "delta") == "建议先酿制上古水果酒。[Wiki 1]"
    assert "answer" not in events[-1][1]
    assert "建议先酿制" in response.text
    system = observed["messages"][0]["content"]  # type: ignore[index]
    assert "<WIKI_DATA>" in system and "<SAVE_MARKDOWN>" in system
    assert "回答尽量精简，减少分点和层级" in system
    assert "不要过度展开、重复结论" in system


@pytest.mark.parametrize(
    ("mode", "expected_message", "expected_status"),
    [
        ("error", "模型服务请求超时", 504),
        ("gateway_504", "模型服务返回 HTTP 504", 504),
        ("empty", "模型返回了空响应", 502),
    ],
)
def test_agent_chat_stream_reports_llm_error_and_empty_response_as_sse(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    expected_message: str,
    expected_status: int,
) -> None:
    _, headers = login(client)
    client.patch(
        "/api/_agent/admin/config",
        headers=headers,
        json={"base_url": "https://api.example.com/v1", "api_key": "secret", "model": "MODEL"},
    )

    async def no_wiki(question: str, config: object) -> list[WikiSource]:
        return []

    class EmptyOrFailingClient:
        def __init__(self, config: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "EmptyOrFailingClient":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def stream_chat(self, messages: object, **kwargs: object):
            if mode == "error":
                raise LLMError("模型服务请求超时")
            if mode == "gateway_504":
                raise LLMError("模型服务返回 HTTP 504", status_code=504)
            if False:  # keep this an async generator for the empty case
                yield ""

    monkeypatch.setattr(webapp, "_wiki_for_question", no_wiki)
    monkeypatch.setattr(webapp, "LLMClient", EmptyOrFailingClient)
    response = client.post(
        "/api/_agent/chat",
        headers=headers,
        json={"message": "我下一步做什么？", "history": []},
    )
    assert response.status_code == 200
    events = sse_events(response)
    assert events[-1] == ("error", {"message": expected_message, "status": expected_status})
    assert all(event != "done" for event, _ in events)


def test_agent_chat_preflight_errors_remain_normal_http(client: TestClient) -> None:
    assert client.post("/api/_agent/chat", json={"message": "hello"}).status_code == 401
    _, headers = login(client)
    unconfigured = client.post(
        "/api/_agent/chat",
        headers=headers,
        json={"message": "hello"},
    )
    assert unconfigured.status_code == 409
    assert unconfigured.headers["content-type"].startswith("application/json")
    client.patch(
        "/api/_agent/admin/config",
        headers=headers,
        json={"base_url": "https://api.example.com/v1", "api_key": "secret", "model": "MODEL"},
    )
    missing_context = client.post(
        "/api/_agent/chat",
        headers=headers,
        json={"message": "hello", "include_context": True, "context_id": "missing"},
    )
    assert missing_context.status_code == 410
    assert missing_context.headers["content-type"].startswith("application/json")


def test_access_key_is_absent_from_browser_assets() -> None:
    static = Path(webapp.STATIC_DIR)
    for path in static.rglob("*"):
        if path.suffix in {".html", ".js", ".css"}:
            assert TEST_AGENT_ACCESS_KEY not in path.read_text(encoding="utf-8")


def test_predictor_escapes_url_and_save_derived_html() -> None:
    script = (Path(webapp.STATIC_DIR) / "predictor" / "predictor.js").read_text(encoding="utf-8")
    assert '$(xmlDoc).find(\'SaveGame > player > farmName\').html()' not in script
    assert '$(xmlDoc).find(\'SaveGame > player > name\').html()' not in script
    assert '"无效的存档编号：" +  $.QueryString[queryProp]' in script
    assert '$("#results-note").text(' in script
    assert "escapeHTML(save.farmName)" in script
    assert "save.names.map(escapeHTML)" in script


@pytest.mark.parametrize(('path', 'title'), [('/volcano', '火山地牢预测'), ('/crops', '作物利润计算')])
def test_new_tool_routes_and_resources(client: TestClient, path: str, title: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert title in response.text
    assert client.get(path + '/').status_code == 200
    csp = response.headers['content-security-policy']
    assert "script-src 'self'" in csp
    assert ("'wasm-unsafe-eval'" in csp) == (path == '/volcano')
    assert client.get('/static/common/save-file.js').status_code == 200
    wasm = client.get('/static/vendor/volcano/sdv_volcano_bg.wasm')
    assert wasm.status_code == 200
    assert wasm.content.startswith(b'\x00asm')
    assert wasm.headers['content-type'] == 'application/wasm'
