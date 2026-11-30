from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    database_url: str = "sqlite:///./data/sahub.db"
    secret_key: str = "change-this-secret-key-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    upload_dir: str = "./data/uploads"
    max_upload_size: int = 10485760  # 10MB
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    environment: str = "development"

    # LLM provider selection: "gemini" (default) or "openai_compatible"
    llm_provider: str = "gemini"
    llm_timeout_seconds: float = 120.0
    llm_retry_backoff_seconds: float = 2.0

    # Gemini AI Configuration
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.7-flash"
    # Comma-separated models tried in order when the main model is overloaded (429/500/503/504)
    gemini_fallback_models: str = "gemini-2.5-flash,gemini-2.5-flash-lite"
    gemini_temperature: float = 0.1  # also used by the other providers
    gemini_max_retries: int = 3  # also used by the other providers

    # OpenAI-compatible provider (OpenAI, Mistral, Groq, OpenRouter, Ollama...)
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = ""
    ai_auto_publish_enabled: bool = False
    ai_confidence_threshold: float = 0.85
    ai_max_document_chars: int = 30000

    # n8n integration (workflow doc2action). Empty URL = integration disabled (warning in the logs).
    n8n_webhook_url: str = ""  # e.g. http://localhost:5678/webhook/doc2action
    n8n_webhook_token: str = ""  # shared secret, header X-Doc2action-Token (both directions)
    n8n_timeout_seconds: float = 10.0
    sahub_public_url: str = "http://localhost:3000"  # frontend, for the links sent to n8n
    # backend, where n8n sends the actions back. 127.0.0.1 rather than localhost: Node (n8n) resolves
    # localhost to ::1 (IPv6) while uvicorn listens on 127.0.0.1 by default -> "connection refused".
    sahub_api_url: str = "http://127.0.0.1:8000"

    @property
    def allowed_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",")]

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
