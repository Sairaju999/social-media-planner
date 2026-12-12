import os
import secrets
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)

load_dotenv(os.path.join(BASE_DIR, ".env"))


def _resolve_database_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        db_path = os.path.join(INSTANCE_DIR, "social_media.db")
        return f"sqlite:///{db_path}"
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


def _resolve_secret_key() -> str:
    env_key = os.environ.get("SECRET_KEY", "").strip()
    if env_key:
        return env_key
    # Ephemeral runtime fallback; set SECRET_KEY in .env for persistent sessions.
    return secrets.token_hex(32)


class Config:
    APP_NAME = os.environ.get("APP_NAME", "Social Media Planner")
    WORKSPACE_NAME = os.environ.get("WORKSPACE_NAME", "Volopay Studio")
    USER_NAME = os.environ.get("USER_NAME", "Alex Morgan")
    USER_EMAIL = os.environ.get("USER_EMAIL", "alex@volopaystudio.com")

    SECRET_KEY = _resolve_secret_key()
    DATABASE_URL = _resolve_database_url()
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    FLASK_ENV = os.environ.get("FLASK_ENV", "production")
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"
    PORT = int(os.environ.get("PORT", "5000"))

    MCP_HOST = os.environ.get("MCP_HOST", "0.0.0.0")
    MCP_PORT = int(os.environ.get("MCP_PORT", "8000"))
    MCP_API_KEY = os.environ.get("MCP_API_KEY", "").strip()

    _RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    PUBLIC_BASE_URL = (
        os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
        or _RENDER_URL
        or "http://localhost:5000"
    )
    PUBLIC_MCP_URL = (
        os.environ.get("PUBLIC_MCP_URL", "").strip().rstrip("/")
        or (f"{_RENDER_URL}/mcp" if _RENDER_URL else "http://localhost:8000/mcp")
    )

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
