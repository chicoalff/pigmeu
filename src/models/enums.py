from enum import Enum


class SubmissionStatus(str, Enum):
    PENDING_SCRAPE = "pending_scrape"
    SCRAPING_AMAZON = "scraping_amazon"
    SCRAPING_GOODREADS = "scraping_goodreads"
    CONTEXT_GENERATION = "context_generation"
    CONTEXT_GENERATED = "context_generated"
    PENDING_ARTICLE = "pending_article"
    ARTICLE_GENERATED = "article_generated"
    READY_FOR_REVIEW = "ready_for_review"
    APPROVED = "approved"
    PUBLISHED = "published"
    SCRAPING_FAILED = "scraping_failed"


class ArticleStatus(str, Enum):
    DRAFT = "draft"
    READY_FOR_REVIEW = "ready_for_review"
    APPROVED = "approved"
    PUBLISHED = "published"


class CredentialService(str, Enum):
    OPENAI = "openai"
    MISTRAL = "mistral"
    GROQ = "groq"
    WORDPRESS = "wordpress"
    CUSTOM = "custom"


class SortOrder(str, Enum):
    ASC = "asc"
    DESC = "desc"
