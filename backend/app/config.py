"""App settings, read from environment variables.

pydantic-settings reads each field from an env var with the same name
(case-insensitive). In Docker, these come from docker-compose.yml / .env.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Default points at the MySQL container name ("mysql") from docker-compose.
    database_url: str = "mysql+pymysql://leaveby:leaveby@mysql:3306/leaveby"
    app_name: str = "LeaveBy API"


settings = Settings()
