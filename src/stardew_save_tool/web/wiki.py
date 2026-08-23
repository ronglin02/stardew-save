"""Small, allow-listed MediaWiki reader for the Stardew Valley wiki."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from html.parser import HTMLParser
import json
import re
from typing import Any, Iterable
from urllib.parse import quote

import httpx


WIKI_API_URL = "https://stardewvalleywiki.com/mediawiki/api.php"
WIKI_PAGE_BASE = "https://stardewvalleywiki.com/"
DEFAULT_MAX_RESPONSE_BYTES = 1 * 1024 * 1024
DEFAULT_MAX_PAGE_CHARS = 6_000


class WikiError(Exception):
    """A sanitized wiki retrieval error suitable for the web layer."""


class _TextExtractor(HTMLParser):
    _SKIP_TAGS = {"script", "style", "noscript", "svg"}
    _BLOCK_TAGS = {
        "address", "article", "aside", "blockquote", "br", "div", "dl", "dt", "dd",
        "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6",
        "header", "hr", "li", "main", "nav", "ol", "p", "pre", "section", "table",
        "tbody", "td", "tfoot", "th", "thead", "tr", "ul",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._pieces: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lowered = tag.lower()
        classes = {part for key, value in attrs if key == "class" and value for part in value.split()}
        if self._skip_depth or lowered in self._SKIP_TAGS or "mw-editsection" in classes:
            self._skip_depth += 1
            return
        if lowered in self._BLOCK_TAGS:
            self._pieces.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if self._skip_depth:
            self._skip_depth -= 1
            return
        if tag.lower() in self._BLOCK_TAGS:
            self._pieces.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip_depth and data:
            self._pieces.append(data)

    def text(self) -> str:
        raw = "".join(self._pieces).replace("\xa0", " ")
        lines = [re.sub(r"[ \t\f\v]+", " ", line).strip() for line in raw.splitlines()]
        return "\n".join(line for line in lines if line)


def html_to_text(value: str) -> str:
    parser = _TextExtractor()
    parser.feed(value or "")
    parser.close()
    return parser.text()


@dataclass(frozen=True)
class WikiSearchResult:
    title: str
    page_id: int | None = None
    snippet: str = ""


@dataclass(frozen=True)
class WikiSource:
    title: str
    url: str
    text: str
    page_id: int | None = None

    def public_dict(self, *, include_text: bool = False) -> dict[str, Any]:
        result: dict[str, Any] = {"title": self.title, "url": self.url}
        if self.page_id is not None:
            result["page_id"] = self.page_id
        if include_text:
            result["text"] = self.text
        return result


def _client_options(proxy_mode: str, proxy_url: str, timeout: float) -> dict[str, Any]:
    options: dict[str, Any] = {
        "timeout": httpx.Timeout(timeout, connect=min(timeout, 10.0)),
        "follow_redirects": False,
        "headers": {"User-Agent": "StardewSaveTool/0.4 (personal web reader)"},
    }
    if proxy_mode == "off":
        options["trust_env"] = False
    elif proxy_mode == "environment":
        options["trust_env"] = True
    elif proxy_mode == "custom":
        if not proxy_url:
            raise ValueError("custom 代理模式需要代理 URL")
        options["trust_env"] = False
        options["proxy"] = proxy_url
    else:
        raise ValueError("未知代理模式")
    return options


class WikiClient:
    """Async reader for search results and parsed page text."""

    def __init__(
        self,
        *,
        proxy_mode: str = "off",
        proxy_url: str = "",
        timeout: float = 15.0,
        max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
        max_page_chars: int = DEFAULT_MAX_PAGE_CHARS,
        client: httpx.AsyncClient | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if max_response_bytes <= 0 or max_page_chars <= 0:
            raise ValueError("Wiki 响应上限必须大于零")
        self.max_response_bytes = max_response_bytes
        self.max_page_chars = max_page_chars
        self._owns_client = client is None
        if client is None:
            try:
                options = _client_options(proxy_mode, proxy_url, timeout)
                if transport is not None:
                    options["transport"] = transport
                client = httpx.AsyncClient(**options)
            except (TypeError, ValueError) as exc:
                raise WikiError("Wiki 代理配置无效") from exc
        self._client = client

    async def __aenter__(self) -> "WikiClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def _get_json(self, params: dict[str, Any]) -> dict[str, Any]:
        try:
            async with self._client.stream("GET", WIKI_API_URL, params=params) as response:
                if response.status_code != 200:
                    raise WikiError(f"Wiki 返回 HTTP {response.status_code}")
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > self.max_response_bytes:
                        raise WikiError("Wiki 响应超过大小限制")
        except WikiError:
            raise
        except httpx.TimeoutException as exc:
            raise WikiError("Wiki 请求超时") from exc
        except httpx.HTTPError as exc:
            raise WikiError("Wiki 连接失败") from exc
        try:
            value = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise WikiError("Wiki 返回了无效数据") from exc
        if not isinstance(value, dict):
            raise WikiError("Wiki 返回了无效数据")
        if "error" in value:
            raise WikiError("Wiki 页面读取失败")
        return value

    async def search(self, query: str, *, limit: int = 3) -> list[WikiSearchResult]:
        query = str(query or "").strip()[:200]
        if not query:
            return []
        limit = max(1, min(int(limit), 5))
        search_limit = max(3, limit)
        value = await self._get_json({
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srnamespace": 0,
            "srlimit": search_limit,
            "utf8": 1,
            "format": "json",
            "formatversion": 2,
        })
        rows = value.get("query", {}).get("search", [])
        results: list[WikiSearchResult] = []
        if not isinstance(rows, list):
            return results
        for row in rows[:search_limit]:
            if not isinstance(row, dict) or not str(row.get("title") or "").strip():
                continue
            page_id = row.get("pageid")
            results.append(WikiSearchResult(
                title=str(row["title"]).strip(),
                page_id=int(page_id) if isinstance(page_id, int) else None,
                snippet=html_to_text(str(row.get("snippet") or "")),
            ))
        # MediaWiki's full-text rank can put a related page before the exact
        # title (for example “Abigail's Bow” before “Abigail”).  Topic mapping
        # intentionally emits canonical English titles, so prefer an exact
        # case-insensitive match while preserving rank for the remaining rows.
        results.sort(key=lambda result: result.title.casefold() != query.casefold())
        return results[:limit]

    async def fetch_page(self, result: WikiSearchResult | str) -> WikiSource:
        if isinstance(result, WikiSearchResult):
            title, page_id = result.title, result.page_id
        else:
            title, page_id = str(result).strip(), None
        if not title:
            raise WikiError("Wiki 页面标题为空")
        value = await self._get_json({
            "action": "parse",
            "page": title,
            "prop": "text|displaytitle",
            "disableeditsection": 1,
            "redirects": 1,
            "format": "json",
            "formatversion": 2,
        })
        parsed = value.get("parse")
        if not isinstance(parsed, dict):
            raise WikiError("Wiki 页面读取失败")
        html_value = parsed.get("text", "")
        if isinstance(html_value, dict):  # MediaWiki formatversion=1 compatibility.
            html_value = html_value.get("*", "")
        text = html_to_text(str(html_value))[: self.max_page_chars]
        canonical_title = str(parsed.get("title") or title).strip() or title
        display_title = html_to_text(str(parsed.get("displaytitle") or canonical_title)) or canonical_title
        parsed_page_id = parsed.get("pageid")
        if isinstance(parsed_page_id, int):
            page_id = parsed_page_id
        url = WIKI_PAGE_BASE + quote(canonical_title.replace(" ", "_"), safe="")
        return WikiSource(title=display_title, url=url, text=text, page_id=page_id)

    async def retrieve(self, query: str, *, limit: int = 3) -> list[WikiSource]:
        results = await self.search(query, limit=limit)
        if not results:
            return []
        fetched = await asyncio.gather(
            *(self.fetch_page(result) for result in results),
            return_exceptions=True,
        )
        return [source for source in fetched if isinstance(source, WikiSource)]


async def retrieve_wiki(
    query: str,
    *,
    limit: int = 3,
    proxy_mode: str = "off",
    proxy_url: str = "",
    timeout: float = 15.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[WikiSource]:
    async with WikiClient(
        proxy_mode=proxy_mode,
        proxy_url=proxy_url,
        timeout=timeout,
        transport=transport,
    ) as client:
        return await client.retrieve(query, limit=limit)


def sources_to_context(sources: Iterable[WikiSource]) -> str:
    blocks = []
    for index, source in enumerate(sources, 1):
        blocks.append(f"[Wiki {index}] {source.title}\nURL: {source.url}\n{source.text}")
    return "\n\n".join(blocks)


__all__ = [
    "WikiClient",
    "WikiError",
    "WikiSearchResult",
    "WikiSource",
    "html_to_text",
    "retrieve_wiki",
    "sources_to_context",
]
