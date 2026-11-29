
import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY")


class Config:

    # Flask secret key for session security
    SECRET_KEY = os.getenv("SECRET_KEY")

    # Supabase PostgreSQL connection URL
    DATABASE_URL = os.getenv("DATABASE_URL")

    # Session cookie security settings
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("FLASK_ENV") == "production"

    # Permanent session lifetime
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)

    # Application debug mode
    DEBUG = os.getenv("FLASK_DEBUG", "False").lower() == "true"




























# config.py – Manages the application's global configuration settings, including security, session management and debug mode.