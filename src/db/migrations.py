from __future__ import annotations

from pymongo import ASCENDING, DESCENDING
from pymongo.errors import OperationFailure

from src.db.connection import get_db


async def _ensure_index(collection, keys, *, name: str, **kwargs) -> None:
    try:
        await collection.create_index(keys, name=name, **kwargs)
    except OperationFailure as exc:
        # Reconcile legacy/conflicting index definitions by key pattern.
        if exc.code == 85 or "already exists" in str(exc):
            key_pattern = list(keys)
            current_indexes = await collection.index_information()
            for existing_name, meta in current_indexes.items():
                existing_keys = meta.get("key")
                if existing_keys == key_pattern and existing_name != name:
                    await collection.drop_index(existing_name)
            try:
                await collection.drop_index(name)
            except Exception:
                pass
            await collection.create_index(keys, name=name, **kwargs)
            return
        raise


async def run_migrations() -> dict[str, str]:
    db = await get_db()

    await _ensure_index(
        db.submissions,
        [("amazon_url", ASCENDING)],
        name="idx_submissions_amazon_unique_active",
        unique=True,
        partialFilterExpression={"deleted_at": None, "amazon_url": {"$exists": True}},
    )
    await _ensure_index(db.submissions, [("status", ASCENDING)], name="idx_submissions_status")
    await _ensure_index(db.submissions, [("created_at", DESCENDING)], name="idx_submissions_created_at")

    await _ensure_index(db.books, [("submission_id", ASCENDING)], name="idx_books_submission")
    await _ensure_index(db.books, [("created_at", DESCENDING)], name="idx_books_created_at")

    await _ensure_index(db.knowledge_base, [("submission_id", ASCENDING)], name="idx_kb_submission")
    await _ensure_index(db.knowledge_base, [("book_id", ASCENDING)], name="idx_kb_book")

    await _ensure_index(db.articles, [("submission_id", ASCENDING)], name="idx_articles_submission")
    await _ensure_index(db.articles, [("status", ASCENDING)], name="idx_articles_status")

    await _ensure_index(db.prompts, [("purpose", ASCENDING)], name="idx_prompts_purpose")
    await _ensure_index(db.prompts, [("active", ASCENDING)], name="idx_prompts_active")
    await _ensure_index(db.prompts, [("version", DESCENDING)], name="idx_prompts_version")

    await _ensure_index(db.credentials, [("service", ASCENDING)], name="idx_credentials_service")
    await _ensure_index(db.credentials, [("active", ASCENDING)], name="idx_credentials_active")

    await _ensure_index(db.summaries, [("submission_id", ASCENDING)], name="idx_summaries_submission")

    return {"status": "ok", "message": "migrations applied"}
