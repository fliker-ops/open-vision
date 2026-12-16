"""Web search without API keys (DuckDuckGo HTML endpoint) and page reading."""

from __future__ import annotations

import html
import re
from typing import TYPE_CHECKING

import httpx

from openvision.safety.permissions import Risk
from openvision.tools.base import ToolError, ToolRegistry

if TYPE_CHECKING:
    from openvision.context import ToolContext

UA = {"User-Agent": "Mozilla/5.0 (compatible; OpenVision/0.1)"}
_RESULT = re.compile(
    r'<a[^>]+class="result__a"[^>]+href="(?P<url>[^"]+)"[^>]*>(?P<title>.*?)</a>.*?'
    r'class="result__snippet"[^>]*>(?P<snippet>.*?)</a>', re.S)
_TAGS = re.compile(r"<[^>]+>")


def strip_html(text: str) -> str:
    text = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(_TAGS.sub(" ", text))).strip()


def parse_ddg(page: str, limit: int = 5) -> list[dict[str, str]]:
    results = []
    for m in _RESULT.finditer(page):
        results.append({"title": strip_html(m["title"]), "url": html.unescape(m["url"]),
                        "snippet": strip_html(m["snippet"])})
        if len(results) >= limit:
            break
    return results


def register(reg: ToolRegistry) -> None:
    @reg.tool(risk=Risk.SAFE)
    def web_search(ctx: ToolContext, query: str, max_results: int = 5) -> str:
        """Search the web for current information.

        Args:
            query: Search terms.
            max_results: How many results to return (1-10).
        """
        try:
            r = httpx.post("https://html.duckduckgo.com/html/", data={"q": query}, headers=UA,
                           timeout=15, follow_redirects=True)
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise ToolError(f"Search failed: {exc}") from exc
        results = parse_ddg(r.text, max(1, min(max_results, 10)))
        return "\n\n".join(f"{x['title']}\n{x['url']}\n{x['snippet']}" for x in results) \
            or "No results."

    @reg.tool(risk=Risk.SAFE)
    def read_web_page(ctx: ToolContext, url: str) -> str:
        """Download a web page and return its readable text.

        Args:
            url: http(s) URL.
        """
        if not url.startswith(("http://", "https://")):
            raise ToolError("Only http(s) URLs")
        try:
            r = httpx.get(url, headers=UA, timeout=20, follow_redirects=True)
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise ToolError(f"Fetch failed: {exc}") from exc
        return strip_html(r.text)[:20000]
