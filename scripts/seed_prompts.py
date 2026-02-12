from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.db.connection import connect_to_mongo, disconnect_from_mongo, get_db

SEED_PROMPTS = [
    {
        "name": "Metadata Extraction",
        "purpose": "metadata",
        "short_description": "Extracts structured metadata from raw source text.",
        "system_prompt": "You extract key metadata from editorial content and return concise structured text.",
        "user_prompt": "Extract title, author profile, key themes, target audience and editorial angle.",
        "model_id": "gpt-4o-mini",
        "temperature": 0.2,
        "max_tokens": 1200,
        "version": 1,
        "active": True,
    },
    {
        "name": "Context Generator",
        "purpose": "context",
        "short_description": "Builds a markdown context base for article generation.",
        "system_prompt": (
            "You are an editorial assistant. Build markdown context with sections for book overview, "
            "audience, key takeaways and review guidance."
        ),
        "user_prompt": "Generate context markdown for a book review article using provided sources.",
        "model_id": "gpt-4o-mini",
        "temperature": 0.4,
        "max_tokens": 2200,
        "version": 1,
        "active": True,
    },
    {
        "name": "Topic Extractor",
        "purpose": "topics",
        "short_description": "Extracts dynamic article topics from context.",
        "system_prompt": "You define concise and practical editorial topics.",
        "user_prompt": "Generate three high-value H2 topics for a review article.",
        "model_id": "gpt-4o-mini",
        "temperature": 0.3,
        "max_tokens": 800,
        "version": 1,
        "active": True,
    },
    {
        "name": "SEO Article Writer",
        "purpose": "article",
        "short_description": "Generates SEO-oriented markdown article for book review.",
        "system_prompt": (
            "You are an SEO content writer. Produce article markdown with exactly one H1 and multiple H2/H3 "
            "headings, objective tone, practical insights and conclusion."
        ),
        "user_prompt": "Write a complete review article using provided context and topics.",
        "model_id": "gpt-4o-mini",
        "temperature": 0.7,
        "max_tokens": 3200,
        "version": 1,
        "active": True,
    },
    {
        "name": "Link Summarizer",
        "purpose": "link_summary",
        "short_description": "Summarizes additional source links in concise format.",
        "system_prompt": "You summarize external pages into objective editorial notes.",
        "user_prompt": "Summarize provided links with focus on relevance to the reviewed book.",
        "model_id": "gpt-4o-mini",
        "temperature": 0.3,
        "max_tokens": 1000,
        "version": 1,
        "active": True,
    },
]


async def _main() -> None:
    await connect_to_mongo()
    db = await get_db()
    now = datetime.now(timezone.utc)
    collection = db["prompts"]

    upserted = 0
    updated = 0
    for prompt in SEED_PROMPTS:
        query = {"name": prompt["name"], "purpose": prompt["purpose"], "deleted_at": None}
        payload = {**prompt, "updated_at": now}
        exists = await collection.find_one(query, {"_id": 1})
        if exists:
            await collection.update_one(query, {"$set": payload})
            updated += 1
        else:
            await collection.insert_one({**payload, "created_at": now, "deleted_at": None, "deleted_by": None})
            upserted += 1

    print({"status": "ok", "inserted": upserted, "updated": updated})
    await disconnect_from_mongo()


if __name__ == "__main__":
    asyncio.run(_main())
