from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = "postgresql+asyncpg://researchos:researchos@localhost:5432/researchos"
    redis_url: str = "redis://localhost:6379/0"
    openai_api_key: str = ""
    tier_extraction: str = "gpt-5.6-terra"
    tier_reasoning: str = "gpt-5.6-sol"
    tier_fast: str = "gpt-5.6-luna"
    embed_model: str = "text-embedding-3-large"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
