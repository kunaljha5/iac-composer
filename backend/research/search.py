"""Keyless web search (DuckDuckGo) + scrape (httpx + BeautifulSoup).

Replaces the Firecrawl SDK so research needs no API key. DuckDuckGo turns each query
(biased toward AWS docs/blogs by the caller) into result URLs; each page is then fetched
and reduced to readable text. Failures degrade to empty content rather than raising, so
one bad page never sinks a whole research job.
"""
import logging

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# A browser-ish UA; some docs/blog hosts return 403 to obvious bots.
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
}

# Page chrome that carries no useful content for IaC research.
_STRIP_TAGS = ("script", "style", "noscript", "nav", "header", "footer", "aside", "form")


def is_configured() -> bool:
    """Keyless backend; just confirm the DuckDuckGo search library is importable."""
    try:
        import ddgs  # noqa: F401

        return True
    except ImportError:
        return False


def _search_urls(query: str, limit: int) -> list[dict]:
    """Return up to `limit` [{title, url}] hits from DuckDuckGo for `query`."""
    from ddgs import DDGS

    hits: list[dict] = []
    try:
        with DDGS() as ddgs:
            for item in ddgs.text(query, max_results=limit):
                url = item.get("href") or item.get("link") or item.get("url")
                if url:
                    hits.append({"url": url, "title": str(item.get("title") or url)[:300]})
    except Exception as exc:  # noqa: BLE001 - search is best-effort; degrade to no hits
        logger.warning("DuckDuckGo search failed for %r: %s", query, exc)
    return hits


def _scrape(url: str) -> str:
    """Fetch `url` and extract readable text. Returns '' on any failure or non-HTML body."""
    try:
        resp = httpx.get(url, headers=_HEADERS, timeout=20.0, follow_redirects=True)
        resp.raise_for_status()
    except Exception as exc:  # noqa: BLE001 - one bad page shouldn't fail the job
        logger.warning("Scrape failed for %s: %s", url, exc)
        return ""

    if "html" not in resp.headers.get("content-type", "").lower():
        return ""

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(_STRIP_TAGS):
        tag.decompose()
    # Prefer the main content region; fall back to the whole document.
    root = soup.find("main") or soup.find("article") or soup.body or soup
    text = root.get_text("\n", strip=True)
    # Collapse the blank-line noise get_text leaves behind.
    return "\n".join(line for line in (ln.strip() for ln in text.splitlines()) if line)


def search_and_scrape(query: str, limit: int) -> list[dict]:
    """Search the web for `query` and return [{title, url, content}] with page text."""
    results = []
    for hit in _search_urls(query, limit):
        results.append(
            {"title": hit["title"], "url": hit["url"], "content": _scrape(hit["url"])}
        )
    return results