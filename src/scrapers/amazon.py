from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from src.scrapers.web_scraper import DEFAULT_HEADERS


def _fallback_title_from_url(amazon_url: str) -> str:
    path = urlparse(amazon_url).path
    slug = path.strip("/").split("/")[0] if path else ""
    if not slug:
        return "Unknown Book"
    slug = slug.replace("-", " ").replace("_", " ")
    slug = re.sub(r"\s+", " ", slug).strip()
    return slug.title() if slug else "Unknown Book"


def scrape_amazon_book(amazon_url: str, timeout: int = 18) -> dict[str, Any]:
    title = _fallback_title_from_url(amazon_url)
    description = None
    page_title = None

    try:
        response = requests.get(amazon_url, headers=DEFAULT_HEADERS, timeout=timeout)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        if soup.title and soup.title.string:
            page_title = soup.title.string.strip()
            cleaned = page_title.replace("Amazon.com:", "").replace(": Books", "").strip(" -")
            if cleaned:
                title = cleaned
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc and meta_desc.get("content"):
            description = meta_desc["content"].strip()
    except Exception:
        pass

    return {
        "title": title,
        "description": description,
        "amazon_url": amazon_url,
        "amazon_data": {
            "page_title": page_title,
            "description": description,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        },
    }
