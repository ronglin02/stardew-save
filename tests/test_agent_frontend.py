from pathlib import Path


STATIC = Path(__file__).parents[1] / "src" / "stardew_save_tool" / "web" / "static"


def test_context_picker_and_page_lifetime_copy() -> None:
    page = (STATIC / "agent.html").read_text(encoding="utf-8")
    assert 'id="context-file" type="file"' in page
    assert 'id="context-file" type="file" accept=' not in page
    assert "精简存档上下文" in page
    assert "离开本页即删除" in page
    assert "24 小时仅作为异常退出时的兜底期限" in page


def test_chat_frontend_streams_and_bounds_browser_history() -> None:
    page = (STATIC / "agent.html").read_text(encoding="utf-8")
    script = (STATIC / "agent" / "chat.js").read_text(encoding="utf-8")
    assert page.index('/static/agent/markdown.js') < page.index('/static/agent/chat.js')
    assert "window.ValleyMarkdown.render(container, markdown)" in script
    assert "classList.add('markdown-rendered')" in script
    assert "'Accept': 'text/event-stream'" in script
    for event_name in ("meta", "delta", "done", "error"):
        assert f"eventName === '{event_name}'" in script
    assert "history.slice(-6)" in script
    assert ".slice(0, 4000)" in script
    assert "window.addEventListener('pagehide'" in script
    assert "keepalive: true" in script
    assert "method: 'DELETE'" in script
    assert "contextId = previousContextId" in script


def test_stream_following_pauses_when_the_user_scrolls_up() -> None:
    script = (STATIC / "agent" / "chat.js").read_text(encoding="utf-8")
    assert "let followOutput = true" in script
    assert "const pauseFollowing" in script
    assert "if (event.deltaY < 0) pauseFollowing()" in script
    assert "messagesEl.addEventListener('touchmove'" in script
    assert "if (isNearBottom()) followOutput = true" in script
    assert "scrollToLatest(forceScroll)" in script
    assert "addMessage('user', message, [], '', true)" in script
    assert "new ResizeObserver(() => scrollToLatest()).observe(messagesEl)" in script


def test_fetched_models_use_a_separate_explicit_selector() -> None:
    page = (STATIC / "admin.html").read_text(encoding="utf-8")
    script = (STATIC / "agent" / "admin.js").read_text(encoding="utf-8")
    assert 'id="available-models"' in page
    assert '<datalist' not in page
    assert "availableModels.addEventListener('change'" in script
    assert "modelInput.value = availableModels.value" in script
    assert "modelInput.value = models[0]" not in script


def test_github_project_link_is_visible_in_tool_pages() -> None:
    repository = "https://github.com/ronglin02/stardew"
    for name in ("index.html", "predictor.html", "agent.html"):
        page = (STATIC / name).read_text(encoding="utf-8")
        assert repository in page
        assert 'rel="noreferrer"' in page
