from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://postgres:password@localhost:5432/screener_db"

    # Redis
    redis_url: str = "redis://localhost:6379"

    # App
    app_env: str = "development"
    log_level: str = "INFO"

    # Cache TTLs
    market_data_ttl: int = 300
    indicators_ttl: int = 300
    screen_results_ttl: int = 600


settings = Settings()
