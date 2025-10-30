import os
from typing import Optional

class Settings:
    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://postgres:password@localhost:5432/telegram_saas")

    # Configuracion de webhooks
    USE_WEBHOOKS: bool = os.getenv("USE_WEBHOOKS", "false").lower() == "true"
    WEBHOOK_BASE_URL: str = os.getenv("WEBHOOK_BASE_URL", "")
    WEBHOOK_SECRET_TOKEN: str = os.getenv("WEBHOOK_SECRET_TOKEN", "")

    # Redis
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD")
    
    # API Keys
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

    # JWT
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    
    # Bootstrap Platform Admin (Solo para setup inicial)
    ALLOW_BOOTSTRAP: bool = os.getenv("ALLOW_BOOTSTRAP", "false").lower() == "true"
    BOOTSTRAP_SECRET_KEY: str = os.getenv("BOOTSTRAP_SECRET_KEY", "")

settings = Settings()