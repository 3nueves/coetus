"""Configuración de la aplicación (variables de entorno)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración leída del entorno y del fichero `.env`."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    db_url: str = "postgresql+asyncpg://coetus_user:coetus_pass123@localhost:5432/coetus_db"
    app_env: str = "development"
    app_base_url: str = "http://localhost:8089"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:3000"]
    api_key: str = ""

    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 20
    llm_response_format: str = "json_schema"
    llm_price_per_million_tokens: float = 0.0
    classifier_confidence_threshold: float = 0.6
    criterion_allowed_commands: str = "python,python3,pytest,node,npm test,make"

    execution_workspace_root: str = ".workspace"
    execution_criterion_timeout_seconds: int = 120
    execution_criterion_max_log_chars: int = 8000
    execution_repair_budget: int = 2
    execution_repair_global_budget: int = 6
    execution_max_tokens: int = 200000


settings = Settings()
