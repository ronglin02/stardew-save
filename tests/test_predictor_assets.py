from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import re


STATIC = Path(__file__).parents[1] / "src" / "stardew_save_tool" / "web" / "static"


class _PredictorMarkup(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tabs: list[dict[str, str | None]] = []
        self.panels: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "input" and values.get("name") == "tabset":
            self.tabs.append(values)
        if tag == "section" and "tab-panel" in (values.get("class") or "").split():
            self.panels.append(values.get("id") or "")


def test_predictor_has_one_default_and_matching_tabs() -> None:
    parser = _PredictorMarkup()
    parser.feed((STATIC / "predictor.html").read_text(encoding="utf-8"))

    assert len(parser.tabs) == 22
    assert len(parser.panels) == 22
    assert [row["id"] for row in parser.tabs if "checked" in row] == ["tab-book"]
    assert [row["id"].replace("tab-", "sec-") for row in parser.tabs] == parser.panels


def test_predictor_keeps_dependencies_local_and_in_order() -> None:
    html = (STATIC / "predictor.html").read_text(encoding="utf-8")
    scripts = re.findall(r'<script\s+src="([^"]+)"', html)
    assert scripts == [
        "/static/common/secret-entry.js",
        "/static/predictor/jquery-3.2.1.min.js",
        "/static/predictor/predictor-preload.js",
        "/static/vendor/pako/pako.min.js",
        "/static/common/save-file.js",
        "/static/predictor/predictor.js",
    ]
    for resource in scripts:
        assert (STATIC / resource.removeprefix("/static/")).is_file()


def test_predictor_upload_boundaries_and_untrusted_text_are_hardened() -> None:
    source = (STATIC / "predictor" / "predictor.js").read_text(encoding="utf-8")

    shared = (STATIC / "common" / "save-file.js").read_text(encoding="utf-8")
    assert "function inflateLimited(bytes, raw, maxBytes)" in shared
    assert "total > maxBytes" in shared
    assert "inflateLimited(bytes, false, MAX_BYTES)" in shared
    assert "inflateLimited(bytes, true, MAX_BYTES)" in shared
    assert "SaveFile.readXML(file)" in source
    assert "function escapeHTML(value)" in source
    assert ".find('SaveGame > player > farmName').first().text()" in source
    assert ".find('SaveGame > player > name').first().text()" in source
    assert ".find('SaveGame > player > farmName').html()" not in source
    assert '.html("无效的存档编号："' not in source
    assert '$("#results-note").text("无效的存档编号："' in source


def test_predictor_links_only_to_the_english_official_wiki() -> None:
    html = (STATIC / "predictor.html").read_text(encoding="utf-8")
    source = (STATIC / "predictor" / "predictor.js").read_text(encoding="utf-8")
    combined = html + source

    assert "https://stardewvalleywiki.com/" in combined
    assert "wiki.biligame.com" not in combined
    assert "zh.stardewvalleywiki.com" not in combined
    assert '"Dried Fruit", true' in source
    assert '"Juice", true' in source
    assert "englishWikiItemAliases" in source


def test_predictor_uses_compact_tool_layout_and_puts_about_last() -> None:
    html = (STATIC / "predictor.html").read_text(encoding="utf-8")

    assert "把未来写进日历" not in html
    assert 'class="hero compact"' not in html
    assert 'class="card-title"' in html
    assert 'class="predictor-file-picker"' in html
    assert html.index('id="output-container"') < html.index('id="header"')
    assert html.index('id="header"') < html.index('class="predictor-footer"')


def test_predictor_tabs_have_explicit_high_contrast_states() -> None:
    css = (STATIC / "predictor" / "predictor.css").read_text(encoding="utf-8")

    normal = re.search(r"\.tabset > label \{(?P<body>.*?)\n\}", css, re.S)
    checked = re.search(r"\.tabset > input:checked \+ label \{(?P<body>.*?)\n\}", css, re.S)
    assert normal is not None
    assert checked is not None
    assert "background-color: #edf4e7" in normal.group("body")
    assert "color: #2d583b" in normal.group("body")
    assert "background-color: #356a48" in checked.group("body")
    assert "color: #ffffff" in checked.group("body")
    assert ".tabset > input:focus-visible + label" in css
