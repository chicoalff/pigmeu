from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests
from bs4 import BeautifulSoup

from src.scrapers.web_scraper import DEFAULT_HEADERS


def scrape_goodreads_book(goodreads_url: str, timeout: int = 18) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "goodreads_url": goodreads_url,
        "rating": None,
        "ratings_count": None,
        "description": None,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        response = requests.get(goodreads_url, headers=DEFAULT_HEADERS, timeout=timeout)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        rating_tag = soup.select_one("[data-testid='ratingValue']")
        if rating_tag:
            payload["rating"] = rating_tag.get_text(strip=True)

        ratings_count_tag = soup.select_one("[data-testid='ratingsCount']")
        if ratings_count_tag:
            payload["ratings_count"] = ratings_count_tag.get_text(strip=True)

        desc_tag = soup.select_one("[data-testid='description'] span")
        if desc_tag:
            payload["description"] = desc_tag.get_text(" ", strip=True)
    except Exception:
        return payload

    return payload
