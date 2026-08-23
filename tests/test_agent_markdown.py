from pathlib import Path


MARKDOWN_JS = (
    Path(__file__).parents[1]
    / "src"
    / "stardew_save_tool"
    / "web"
    / "static"
    / "agent"
    / "markdown.js"
)


def test_markdown_renderer_is_local_and_uses_safe_dom_sinks() -> None:
    script = MARKDOWN_JS.read_text(encoding="utf-8")
    assert "window.ValleyMarkdown = Object.freeze({render})" in script
    assert "createElement" in script
    assert "createTextNode" in script
    assert "textContent" in script
    assert "fetch(" not in script
    assert "import(" not in script

    forbidden_sinks = (
        "inner" + "HTML",
        "outer" + "HTML",
        "insertAdjacent" + "HTML",
        "document.write",
        "DOMParser",
        "eval(",
        "new Function",
    )
    assert all(sink not in script for sink in forbidden_sinks)


def test_markdown_links_are_limited_to_http_and_https() -> None:
    script = MARKDOWN_JS.read_text(encoding="utf-8")
    assert "url.protocol !== 'http:' && url.protocol !== 'https:'" in script
    assert "anchor.setAttribute('target', '_blank')" in script
    assert "anchor.setAttribute('rel', 'noreferrer')" in script
    assert "plain += link.source" in script


def test_markdown_renderer_covers_expected_block_and_inline_elements() -> None:
    script = MARKDOWN_JS.read_text(encoding="utf-8")
    for element in (
        "`h${heading.level}`",
        "'p'",
        "'pre'",
        "'code'",
        "'strong'",
        "'em'",
        "'del'",
        "'a'",
        "'blockquote'",
        "'hr'",
        "'table'",
        "'thead'",
        "'tbody'",
        "'th'",
        "'td'",
    ):
        assert f"createElement({element})" in script

    assert "createElement(firstItem.ordered ? 'ol' : 'ul')" in script

    # Rendering has a plain-text fallback, so partial streaming syntax remains
    # visible instead of failing the conversation UI.
    assert "fallback.textContent = source" in script
