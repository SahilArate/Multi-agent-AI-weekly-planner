from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All app configuration. Values come from environment variables or .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # AI
    groq_api_key: str = ""
    llm_model: str = "openai/gpt-oss-120b"
    llm_temperature: float = 0.3
    llm_max_retries: int = 3
    llm_max_tokens: int = 8192
    llm_reasoning_effort: str = "low"
    plan_max_attempts: int = 3
    plan_rate_limit_per_hour: int = 10
    chat_rate_limit_per_hour: int = 60

    # RAG memory
    embedding_provider: str = "gemini"  # "gemini" or "openai"
    embedding_api_key: str = ""
    embedding_model: str = ""  # empty means the provider's default model
    embedding_dimensions: int = 768  # must match vector(768) in the database
    memory_top_k: int = 5
    memory_min_similarity: float = 0.5

    # Supabase
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_key: str = ""

    # App
    app_env: str = "development"
    frontend_url: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()