from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from cryptography.fernet import Fernet

from src.config import settings
from src.models.enums import SubmissionStatus


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def to_object_id(value: str | ObjectId) -> ObjectId:
    if isinstance(value, ObjectId):
        return value
    return ObjectId(value)


def serialize_id(document: dict[str, Any]) -> dict[str, Any]:
    if not document:
        return document
    cloned = dict(document)
    if "_id" in cloned:
        cloned["_id"] = str(cloned["_id"])
    return cloned


class BaseRepository:
    collection_name: str

    def __init__(self, db):
        self.db = db
        self.collection = db[self.collection_name]

    @staticmethod
    def not_deleted_filter(extra: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = {"deleted_at": None}
        if extra:
            payload.update(extra)
        return payload


class SubmissionRepository(BaseRepository):
    collection_name = "submissions"

    async def create(self, payload: dict[str, Any]) -> str:
        now = utcnow()
        doc = {
            **payload,
            "status": payload.get("status", SubmissionStatus.PENDING_SCRAPE.value),
            "current_step": payload.get("current_step"),
            "attempts": payload.get("attempts", {}),
            "errors": payload.get("errors", []),
            "created_at": now,
            "updated_at": now,
            "deleted_at": None,
            "deleted_by": None,
        }
        result = await self.collection.insert_one(doc)
        return str(result.inserted_id)

    async def check_duplicate(self, amazon_url: str) -> str | None:
        query = self.not_deleted_filter({"amazon_url": amazon_url})
        doc = await self.collection.find_one(query, {"_id": 1})
        return str(doc["_id"]) if doc else None

    async def get_by_id(self, submission_id: str | ObjectId) -> dict[str, Any] | None:
        query = self.not_deleted_filter({"_id": to_object_id(submission_id)})
        return await self.collection.find_one(query)

    async def list_all(
        self,
        skip: int,
        limit: int,
        status: str | None = None,
        query_text: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = self.not_deleted_filter()
        if status:
            query["status"] = status
        if query_text:
            query["$or"] = [
                {"title": {"$regex": query_text, "$options": "i"}},
                {"author_name": {"$regex": query_text, "$options": "i"}},
            ]

        total = await self.collection.count_documents(query)
        cursor = (
            self.collection.find(query)
            .sort("created_at", -1)
            .skip(skip)
            .limit(limit)
        )
        items = [doc async for doc in cursor]
        return items, total

    async def update_fields(self, submission_id: str, payload: dict[str, Any]) -> bool:
        if not payload:
            return False
        updates = {**payload, "updated_at": utcnow()}
        query = self.not_deleted_filter({"_id": to_object_id(submission_id)})
        result = await self.collection.update_one(query, {"$set": updates})
        return result.modified_count > 0

    async def update_status(
        self,
        submission_id: str,
        status: str,
        current_step: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> bool:
        payload: dict[str, Any] = {"status": status, "updated_at": utcnow()}
        if current_step is not None:
            payload["current_step"] = current_step
        if extra:
            payload.update(extra)
        query = self.not_deleted_filter({"_id": to_object_id(submission_id)})
        result = await self.collection.update_one(query, {"$set": payload})
        return result.modified_count > 0

    async def increment_attempt(self, submission_id: str, step: str) -> None:
        query = self.not_deleted_filter({"_id": to_object_id(submission_id)})
        await self.collection.update_one(
            query,
            {
                "$inc": {f"attempts.{step}": 1},
                "$set": {"updated_at": utcnow()},
            },
        )

    async def add_error(self, submission_id: str, step: str, message: str) -> None:
        query = self.not_deleted_filter({"_id": to_object_id(submission_id)})
        await self.collection.update_one(
            query,
            {
                "$push": {
                    "errors": {
                        "step": step,
                        "message": message,
                        "timestamp": utcnow(),
                    }
                },
                "$set": {"updated_at": utcnow()},
            },
        )

    async def soft_delete(self, submission_id: str, deleted_by: str | None = None) -> bool:
        query = self.not_deleted_filter({"_id": to_object_id(submission_id)})
        result = await self.collection.update_one(
            query,
            {
                "$set": {
                    "deleted_at": utcnow(),
                    "deleted_by": deleted_by,
                    "updated_at": utcnow(),
                }
            },
        )
        return result.modified_count > 0

    async def stats(self) -> dict[str, Any]:
        query = self.not_deleted_filter()
        pipeline = [
            {"$match": query},
            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
        ]
        grouped = [doc async for doc in self.collection.aggregate(pipeline)]
        totals_by_status = {doc["_id"]: doc["count"] for doc in grouped}
        total_submissions = sum(totals_by_status.values())

        failures_by_step: dict[str, int] = {}
        error_pipeline = [
            {"$match": query},
            {"$unwind": {"path": "$errors", "preserveNullAndEmptyArrays": False}},
            {"$group": {"_id": "$errors.step", "count": {"$sum": 1}}},
        ]
        errors = [doc async for doc in self.collection.aggregate(error_pipeline)]
        failures_by_step = {doc["_id"]: doc["count"] for doc in errors if doc.get("_id")}

        avg_pipeline = [
            {"$match": query},
            {
                "$project": {
                    "duration_seconds": {
                        "$cond": [
                            {"$and": [{"$ifNull": ["$created_at", False]}, {"$ifNull": ["$updated_at", False]}]},
                            {"$divide": [{"$subtract": ["$updated_at", "$created_at"]}, 1000]},
                            None,
                        ]
                    }
                }
            },
            {"$match": {"duration_seconds": {"$ne": None}}},
            {"$group": {"_id": None, "avg": {"$avg": "$duration_seconds"}}},
        ]
        avg_docs = [doc async for doc in self.collection.aggregate(avg_pipeline)]
        avg_seconds = avg_docs[0]["avg"] if avg_docs else None

        return {
            "totals_by_status": totals_by_status,
            "total_submissions": total_submissions,
            "average_processing_seconds": avg_seconds,
            "failures_by_step": failures_by_step,
        }


class BookRepository(BaseRepository):
    collection_name = "books"

    async def create_or_update(self, submission_id: str, data: dict[str, Any]) -> str:
        now = utcnow()
        query = self.not_deleted_filter({"submission_id": submission_id})
        existing = await self.collection.find_one(query, {"_id": 1})
        if existing:
            await self.collection.update_one(
                {"_id": existing["_id"]},
                {"$set": {**data, "updated_at": now}},
            )
            return str(existing["_id"])

        doc = {
            "submission_id": submission_id,
            **data,
            "created_at": now,
            "updated_at": now,
            "deleted_at": None,
            "deleted_by": None,
        }
        result = await self.collection.insert_one(doc)
        return str(result.inserted_id)

    async def get_by_submission(self, submission_id: str) -> dict[str, Any] | None:
        return await self.collection.find_one(self.not_deleted_filter({"submission_id": submission_id}))


class KnowledgeBaseRepository(BaseRepository):
    collection_name = "knowledge_base"

    async def create_or_update(
        self,
        submission_id: str,
        book_id: str | None,
        markdown_content: str,
        topics_index: list[str] | None = None,
    ) -> str:
        now = utcnow()
        query = self.not_deleted_filter({"submission_id": submission_id})
        existing = await self.collection.find_one(query, {"_id": 1})
        payload = {
            "book_id": book_id,
            "markdown_content": markdown_content,
            "topics_index": topics_index or [],
            "updated_at": now,
        }

        if existing:
            await self.collection.update_one({"_id": existing["_id"]}, {"$set": payload})
            return str(existing["_id"])

        result = await self.collection.insert_one(
            {
                "submission_id": submission_id,
                **payload,
                "created_at": now,
                "deleted_at": None,
                "deleted_by": None,
            }
        )
        return str(result.inserted_id)

    async def get_by_submission(self, submission_id: str) -> dict[str, Any] | None:
        return await self.collection.find_one(self.not_deleted_filter({"submission_id": submission_id}))


class ArticleRepository(BaseRepository):
    collection_name = "articles"

    async def create_or_update(
        self,
        submission_id: str,
        book_id: str | None,
        title: str,
        content_markdown: str,
        content_html: str | None = None,
        status: str = SubmissionStatus.ARTICLE_GENERATED.value,
        validation_report: dict[str, Any] | None = None,
    ) -> str:
        now = utcnow()
        query = self.not_deleted_filter({"submission_id": submission_id})
        existing = await self.collection.find_one(query, {"_id": 1})
        payload = {
            "book_id": book_id,
            "title": title,
            "content_markdown": content_markdown,
            "content_html": content_html,
            "status": status,
            "validation_report": validation_report or {},
            "word_count": len(content_markdown.split()),
            "updated_at": now,
        }

        if existing:
            await self.collection.update_one({"_id": existing["_id"]}, {"$set": payload})
            return str(existing["_id"])

        result = await self.collection.insert_one(
            {
                "submission_id": submission_id,
                **payload,
                "wordpress_post_id": None,
                "wordpress_url": None,
                "created_at": now,
                "deleted_at": None,
                "deleted_by": None,
            }
        )
        return str(result.inserted_id)

    async def get_by_submission(self, submission_id: str) -> dict[str, Any] | None:
        return await self.collection.find_one(self.not_deleted_filter({"submission_id": submission_id}))

    async def update_fields(self, submission_id: str, payload: dict[str, Any]) -> bool:
        if not payload:
            return False
        query = self.not_deleted_filter({"submission_id": submission_id})
        result = await self.collection.update_one(
            query,
            {
                "$set": {
                    **payload,
                    "updated_at": utcnow(),
                }
            },
        )
        return result.modified_count > 0

    async def update_publish_data(self, submission_id: str, wordpress_post_id: int, wordpress_url: str) -> bool:
        query = self.not_deleted_filter({"submission_id": submission_id})
        result = await self.collection.update_one(
            query,
            {
                "$set": {
                    "wordpress_post_id": wordpress_post_id,
                    "wordpress_url": wordpress_url,
                    "status": SubmissionStatus.PUBLISHED.value,
                    "updated_at": utcnow(),
                }
            },
        )
        return result.modified_count > 0


class PromptRepository(BaseRepository):
    collection_name = "prompts"

    async def create(self, payload: dict[str, Any]) -> str:
        now = utcnow()
        doc = {**payload, "created_at": now, "updated_at": now, "deleted_at": None, "deleted_by": None}
        result = await self.collection.insert_one(doc)
        return str(result.inserted_id)

    async def list_all(
        self,
        skip: int,
        limit: int,
        active: bool | None = None,
        purpose: str | None = None,
        query_text: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        query = self.not_deleted_filter()
        if active is not None:
            query["active"] = active
        if purpose:
            query["purpose"] = purpose
        if query_text:
            query["name"] = {"$regex": query_text, "$options": "i"}

        total = await self.collection.count_documents(query)
        cursor = self.collection.find(query).sort("updated_at", -1).skip(skip).limit(limit)
        items = [doc async for doc in cursor]
        return items, total

    async def get_by_id(self, prompt_id: str) -> dict[str, Any] | None:
        query = self.not_deleted_filter({"_id": to_object_id(prompt_id)})
        return await self.collection.find_one(query)

    async def get_active_by_purpose(self, purpose: str) -> dict[str, Any] | None:
        query = self.not_deleted_filter({"purpose": purpose, "active": True})
        return await self.collection.find_one(query, sort=[("version", -1), ("updated_at", -1)])

    async def update(self, prompt_id: str, payload: dict[str, Any]) -> bool:
        if not payload:
            return False
        updates = {**payload, "updated_at": utcnow()}
        query = self.not_deleted_filter({"_id": to_object_id(prompt_id)})
        result = await self.collection.update_one(query, {"$set": updates})
        return result.modified_count > 0

    async def soft_delete(self, prompt_id: str, deleted_by: str | None = None) -> bool:
        query = self.not_deleted_filter({"_id": to_object_id(prompt_id)})
        result = await self.collection.update_one(
            query,
            {
                "$set": {
                    "deleted_at": utcnow(),
                    "deleted_by": deleted_by,
                    "updated_at": utcnow(),
                }
            },
        )
        return result.modified_count > 0


class CredentialRepository(BaseRepository):
    collection_name = "credentials"

    def __init__(self, db):
        super().__init__(db)
        self.fernet = Fernet(settings.credentials_encryption_key.encode("utf-8"))

    def _encrypt_secret(self, secret: str) -> str:
        return self.fernet.encrypt(secret.encode("utf-8")).decode("utf-8")

    def _decrypt_secret(self, encrypted_secret: str) -> str:
        return self.fernet.decrypt(encrypted_secret.encode("utf-8")).decode("utf-8")

    async def create(self, payload: dict[str, Any]) -> str:
        now = utcnow()
        encrypted_secret = self._encrypt_secret(payload["secret"])
        doc = {
            **payload,
            "secret": encrypted_secret,
            "created_at": now,
            "updated_at": now,
            "last_used_at": None,
            "deleted_at": None,
            "deleted_by": None,
        }
        result = await self.collection.insert_one(doc)
        return str(result.inserted_id)

    async def list_all(
        self,
        skip: int,
        limit: int,
        service: str | None = None,
        active: bool | None = None,
        query_text: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        query = self.not_deleted_filter()
        if service:
            query["service"] = service
        if active is not None:
            query["active"] = active
        if query_text:
            query["name"] = {"$regex": query_text, "$options": "i"}

        total = await self.collection.count_documents(query)
        cursor = self.collection.find(query).sort("updated_at", -1).skip(skip).limit(limit)
        items = [doc async for doc in cursor]
        return items, total

    async def get_by_id(self, credential_id: str) -> dict[str, Any] | None:
        query = self.not_deleted_filter({"_id": to_object_id(credential_id)})
        return await self.collection.find_one(query)

    async def get_active_by_service(self, service: str) -> dict[str, Any] | None:
        query = self.not_deleted_filter({"service": service, "active": True})
        return await self.collection.find_one(query, sort=[("updated_at", -1)])

    async def get_decrypted_secret(self, credential_id: str) -> str | None:
        doc = await self.get_by_id(credential_id)
        if not doc:
            return None
        return self._decrypt_secret(doc["secret"])

    async def update(self, credential_id: str, payload: dict[str, Any]) -> bool:
        if not payload:
            return False

        updates = dict(payload)
        if "secret" in updates and updates["secret"]:
            updates["secret"] = self._encrypt_secret(updates["secret"])

        updates["updated_at"] = utcnow()
        query = self.not_deleted_filter({"_id": to_object_id(credential_id)})
        result = await self.collection.update_one(query, {"$set": updates})
        return result.modified_count > 0

    async def mark_used(self, credential_id: str) -> None:
        query = self.not_deleted_filter({"_id": to_object_id(credential_id)})
        await self.collection.update_one(query, {"$set": {"last_used_at": utcnow(), "updated_at": utcnow()}})

    async def soft_delete(self, credential_id: str, deleted_by: str | None = None) -> bool:
        query = self.not_deleted_filter({"_id": to_object_id(credential_id)})
        result = await self.collection.update_one(
            query,
            {
                "$set": {
                    "deleted_at": utcnow(),
                    "deleted_by": deleted_by,
                    "updated_at": utcnow(),
                }
            },
        )
        return result.modified_count > 0


class SummaryRepository(BaseRepository):
    collection_name = "summaries"

    async def create_many(self, submission_id: str, summaries: list[dict[str, Any]]) -> int:
        now = utcnow()
        docs = [
            {
                "submission_id": submission_id,
                **item,
                "created_at": now,
                "updated_at": now,
                "deleted_at": None,
                "deleted_by": None,
            }
            for item in summaries
        ]
        if not docs:
            return 0
        result = await self.collection.insert_many(docs)
        return len(result.inserted_ids)


def sanitize_credential_document(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    if not doc:
        return doc
    output = dict(doc)
    output.pop("secret", None)
    return output
