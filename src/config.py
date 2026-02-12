from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "PIGMEU"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    mongodb_uri: str = Field(default="mongodb://localhost:27017/pigmeu", alias="MONGODB_URI")
    mongodb_db_name: str = Field(default="pigmeu", alias="MONGODB_DB_NAME")

    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")

    wordpress_url: str | None = Field(default=None, alias="WORDPRESS_URL")
    wordpress_username: str | None = Field(default=None, alias="WORDPRESS_USERNAME")
    wordpress_password: str | None = Field(default=None, alias="WORDPRESS_PASSWORD")

    credentials_encryption_key: str = Field(
        default="Qh4vC0rL5G5Vly2nJtQY4r6okM2F-Yxjijq0SHepnN0=", alias="CREDENTIALS_ENCRYPTION_KEY"
    )

    default_page_size: int = 20
    max_page_size: int = 100


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
