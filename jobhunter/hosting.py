"""Settings shared by the web UI and API."""

import os


def registration_enabled() -> bool:
    return os.getenv("ALLOW_REGISTRATION", "true").strip().lower() == "true"


def cors_origins() -> list[str]:
    origins = os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:8501,http://127.0.0.1:8501")
    return [
        origin.strip() for origin in origins.split(",") if origin.strip() and origin.strip() != "*"
    ]
