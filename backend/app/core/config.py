from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://app:change-me@postgres:5432/downloader"
    redis_url: str = "redis://redis:6379/0"
    download_dir: str = "/downloads"
    secret_key: str = "dev-secret"
    extract_timeout_seconds: int = 30


settings = Settings()
