from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    sky_jwt_user_secret_key: SecretStr
    java_base_url: str = "http://localhost:8080"
    java_token_header: str = "authentication"
    java_timeout: float = Field(default=5, gt=0)
    java_read_retries: int = Field(default=1, ge=0, le=3)
    checkpoint_url: SecretStr = SecretStr("postgresql://app:app@localhost:5432/customer_service")
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "sky_knowledge_bge_zh_v1"
    embedding_model: str = "BAAI/bge-small-zh-v1.5"
    llm_api_key: SecretStr | None = None
    llm_base_url: str | None = None
    llm_model: str = "gpt-4o-mini"
    llm_timeout: float = Field(default=20, gt=0)
    confirmation_ttl: int = Field(default=300, gt=0)
    reminder_cooldown: int = Field(default=60, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
