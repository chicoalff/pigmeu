from __future__ import annotations

from typing import Any

from src.scrapers.web_scraper import scrape_web_text


def _compress_text(text: str, limit_words: int = 120) -> str:
    words = text.split()
    if len(words) <= limit_words:
        return text
    return " ".join(words[:limit_words]).strip() + "..."


def scrape_and_summarize_link(url: str) -> dict[str, Any]:
    try:
        page = scrape_web_text(url)
        summary = _compress_text(page.get("text", ""))
        return {"url": url, "title": page.get("title"), "summary": summary, "status": "ok"}
    except Exception as exc:
        return {"url": url, "title": url, "summary": f"Failed to scrape link: {exc}", "status": "error"}


def summarize_links(urls: list[str], max_links: int = 5) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for url in urls[:max_links]:
        output.append(scrape_and_summarize_link(url))
    return output
