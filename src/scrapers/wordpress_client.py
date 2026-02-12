from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import requests
from requests.auth import HTTPBasicAuth


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9\s-]", "", value).strip().lower()
    slug = re.sub(r"[\s_-]+", "-", slug)
    return slug or "post"


class WordPressClient:
    def __init__(self, base_url: str | None, username: str | None, password: str | None):
        self.base_url = (base_url or "").rstrip("/")
        self.username = username
        self.password = password

    def _mock_publish(self, title: str) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        fake_id = int(now.timestamp())
        slug = _slugify(title)
        return {
            "id": fake_id,
            "url": f"https://example.local/wordpress/{slug}-{fake_id}",
            "status": "mock",
        }

    def publish_post(
        self,
        *,
        title: str,
        content_html: str,
        categories: list[str] | None = None,
        status: str = "draft",
    ) -> dict[str, Any]:
        if not self.base_url or not self.username or not self.password:
            return self._mock_publish(title)

        endpoint = f"{self.base_url}/wp-json/wp/v2/posts"
        payload: dict[str, Any] = {
            "title": title,
            "content": content_html,
            "status": status,
        }
        if categories:
            payload["categories"] = categories

        response = requests.post(
            endpoint,
            json=payload,
            auth=HTTPBasicAuth(self.username, self.password),
            timeout=25,
        )
        response.raise_for_status()
        data = response.json()
        return {"id": data["id"], "url": data.get("link"), "status": data.get("status", status)}
