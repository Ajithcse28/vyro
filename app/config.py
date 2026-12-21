"""Application configuration classes for Development, Testing, and Production."""

import os
from datetime import timedelta
from urllib.parse import quote_plus

from dotenv import load_dotenv

load_dotenv()


def _build_mysql_uri() -> str:
    """Build a MySQL SQLAlchemy URI from DATABASE_URL or individual MYSQL_* env vars."""
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if database_url:
        # Normalize mysql:// to mysql+pymysql:// for SQLAlchemy compatibility
        if database_url.startswith("mysql://"):
            database_url = database_url.replace("mysql://", "mysql+pymysql://", 1)
        return database_url

    host = os.environ.get("MYSQL_HOST", "127.0.0.1").strip()
    port = os.environ.get("MYSQL_PORT", "3306").strip()
    user = quote_plus(os.environ.get("MYSQL_USER", "vyro_user").strip())
    password = quote_plus(os.environ.get("MYSQL_PASSWORD", ""))
    database = os.environ.get("MYSQL_DATABASE", "vyro_db").strip()
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"


class BaseConfig:
    """Shared baseline configuration."""

    SITE_NAME = os.environ.get("SITE_NAME", "VYRO")
    SITE_TAGLINE = "Discover • Review • Choose"
    SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:5000").rstrip("/")
    CREATOR_NAME = "Jeevanandhan S"
    CREATOR_EMAIL = "itsmejeevs2418@gmail.com"
    CREATOR_YOUTUBE_URL = "https://www.youtube.com/channel/UCPHJvO8T4Vwutwrmt-V9HuA"
    CREATOR_INSTAGRAM_URL = "https://www.instagram.com/itsme_jeevs/"

    SECRET_KEY = os.environ.get("SECRET_KEY") or os.urandom(32).hex()

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    # Affiliate & PA-API config (environment-driven, never hardcoded secrets)
    AMAZON_AFFILIATE_TAG = os.environ.get("AMAZON_AFFILIATE_TAG", "jeevanandh0a2-21").strip()
    AMAZON_MARKETPLACE_DOMAIN = os.environ.get("AMAZON_MARKETPLACE_DOMAIN", "amazon.in").strip()
    AMAZON_PAAPI_ACCESS_KEY = os.environ.get("AMAZON_PAAPI_ACCESS_KEY", "").strip()
    AMAZON_PAAPI_SECRET_KEY = os.environ.get("AMAZON_PAAPI_SECRET_KEY", "").strip()
    AMAZON_PAAPI_PARTNER_TAG = (
        os.environ.get("AMAZON_PAAPI_PARTNER_TAG", "").strip() or AMAZON_AFFILIATE_TAG
    )
    AMAZON_PAAPI_HOST = os.environ.get("AMAZON_PAAPI_HOST", "webservices.amazon.in").strip()
    AMAZON_PAAPI_REGION = os.environ.get("AMAZON_PAAPI_REGION", "eu-west-1").strip()

    # Security & Upload limits
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = int(os.environ.get("WTF_CSRF_TIME_LIMIT", "3600"))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH_MB", "5")) * 1024 * 1024
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "uploads")
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Gmail SMTP Configuration (environment-driven; never hardcode App Passwords)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com").strip()
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "").strip()
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "").strip()
    MAIL_DEFAULT_SENDER = (
        os.environ.get("MAIL_DEFAULT_SENDER", "").strip() or MAIL_USERNAME
    )
    CONTACT_RECIPIENT_EMAIL = os.environ.get(
        "CONTACT_RECIPIENT_EMAIL", "itsmejeevs2418@gmail.com"
    ).strip()


class DevelopmentConfig(BaseConfig):
    """Local development configuration targeting MySQL."""

    DEBUG = True
    TEMPLATES_AUTO_RELOAD = True
    SESSION_COOKIE_NAME = "vyro_dev_session"
    REMEMBER_COOKIE_NAME = "vyro_dev_remember"
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri()


class ProductionConfig(BaseConfig):
    """Hardened production configuration."""

    DEBUG = False
    TESTING = False
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri()
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "true").lower() == "true"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE


class TestingConfig(BaseConfig):
    """Isolated test configuration (uses TEST_DATABASE_URL if provided, else temp SQLite)."""

    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = True
    SQLALCHEMY_DATABASE_URI = os.environ.get("TEST_DATABASE_URL", "sqlite:///:memory:")
    SQLALCHEMY_ENGINE_OPTIONS = {}
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
