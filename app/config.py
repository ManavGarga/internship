from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "British Auction RFQ API"
    API_V1_PREFIX: str = ""
    DATABASE_URL: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/british_auction"
    )
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    MAX_TRIGGER_WINDOW_MINUTES: int = 1440
    MAX_EXTENSION_MINUTES: int = 240

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
