from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://stonebreaker:stonebreaker@localhost:5433/stonebreaker"
    SYNC_DATABASE_URL: str = "postgresql+psycopg://stonebreaker:stonebreaker@localhost:5433/stonebreaker"
    REDIS_URL: str = "redis://localhost:6379/0"
    FL_BASE_URL: str = "https://forgottenlanguages-full.forgottenlanguages.org"
    SCRAPE_DELAY: float = 1.5
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    # LLM Provider API keys
    ANTHROPIC_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""

    # Self-hosted provider base URLs
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    VLLM_BASE_URL: str = ""
    LMSTUDIO_BASE_URL: str = ""

    # Default model assignments per role (empty = use provider default)
    LLM_TRANSLATION_MODEL: str = ""
    LLM_CLASSIFY_MODEL: str = ""
    LLM_PATTERN_MODEL: str = ""
    LLM_APPROXIMATION_MODEL: str = ""

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


@lru_cache()
def get_settings() -> Settings:
    return Settings()
