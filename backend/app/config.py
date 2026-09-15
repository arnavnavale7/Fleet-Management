"""
FleetMX Backend — Application Configuration
Reads all settings from environment variables (or .env file via python-dotenv).
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database
    database_url: str

    # JWT
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30

    # Cloudinary — document/photo uploads (PRD §10.4)
    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""

    # SendGrid — transactional email (PRD §10.4)
    sendgrid_api_key: str = ""
    sendgrid_from_email: str = "noreply@fleetmx.in"
    sendgrid_from_name: str = "FleetMX Notifications"

    # App metadata
    app_env: str = "development"
    app_title: str = "FleetMX API"
    app_version: str = "1.0.0"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


settings = Settings()
