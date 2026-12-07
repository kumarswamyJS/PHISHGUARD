from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    env: str = os.getenv("APP_ENV", "development")
    database_url: str = os.getenv("DATABASE_URL", "")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    database_path: Path = Path(os.getenv("DATABASE_PATH", "backend/phishguard.sqlite3"))
    cookie_secure: bool = _bool("SESSION_COOKIE_SECURE", True)
    session_ttl_hours: int = int(os.getenv("SESSION_TTL_HOURS", "12"))
    reset_ttl_minutes: int = int(os.getenv("RESET_TOKEN_TTL_MINUTES", "30"))
    app_origin: str = os.getenv("APP_ORIGIN", os.getenv("RENDER_EXTERNAL_URL", "http://localhost:5173")).rstrip("/")
    reset_url: str = os.getenv("FRONTEND_RESET_URL", os.getenv("APP_ORIGIN", os.getenv("RENDER_EXTERNAL_URL", "http://localhost:5173")).rstrip("/") + "/reset-password")
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_username: str = os.getenv("SMTP_USERNAME", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from: str = os.getenv("SMTP_FROM", "")
    smtp_ssl: bool = _bool("SMTP_USE_SSL", False)


settings = Settings()


def validate_settings() -> None:
    if not 1 <= settings.session_ttl_hours <= 720:
        raise RuntimeError("SESSION_TTL_HOURS must be between 1 and 720.")
    if not 5 <= settings.reset_ttl_minutes <= 120:
        raise RuntimeError("RESET_TOKEN_TTL_MINUTES must be between 5 and 120.")
    if settings.env.lower() == "production" and (not settings.cookie_secure or settings.app_origin.startswith("http://")):
        raise RuntimeError("Production requires HTTPS origin and Secure session cookies.")
    if settings.env.lower() == "production" and not settings.database_url:
        raise RuntimeError("Production requires DATABASE_URL so persistent PostgreSQL is used.")
    if settings.env.lower() == "production" and not settings.groq_api_key.strip():
        raise RuntimeError("Production requires GROQ_API_KEY for hosted analysis inference.")
