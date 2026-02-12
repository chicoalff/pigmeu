from __future__ import annotations

import re
from typing import Any

import requests
from bs4 import BeautifulSoup

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
}


def scrape_web_text(url: str, timeout: int = 15) -> dict[str, Any]:
    response = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    title = soup.title.string.strip() if soup.title and soup.title.string else url

    for tag in soup(["script", "style", "noscript"]):
        tag.extract()

    raw_text = soup.get_text(separator=" ", strip=True)
    text = re.sub(r"\s+", " ", raw_text).strip()

    return {"url": url, "title": title, "text": text}
