from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App settings. Override any value with an environment variable or .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "ExInfo"
    # SQLite by default so the project runs with zero setup.
    # For Postgres (docker-compose): postgresql+psycopg://exinfo:exinfo@localhost:5432/exinfo
    database_url: str = "sqlite:///./exinfo.db"
    # Comma-separated topics the user cares about; boosts topic relevance.
    interests: str = "ai,machine learning,internship,career,5g,wireless,hackathon,research"
    # Origins allowed to call the API (dashboard + Chrome extension).
    cors_origins: str = "*"
    seed_mock_data: bool = True

    # Auto-sync every N minutes while the server runs (0 = off; use "Sync now").
    sync_interval_minutes: int = 30
    # Reddit: create a "script" app at https://www.reddit.com/prefs/apps
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "ExInfo/0.2 (personal reader)"
    # YouTube topic search: API key from Google Cloud (YouTube Data API v3).
    # YouTube *channels* work without a key (official RSS feed).
    youtube_api_key: str = ""
    # Optional: AI answers in "Ask ExInfo" (Anthropic API key from console.anthropic.com).
    llm_api_key: str = ""
    llm_model: str = "claude-haiku-5-5"


settings = Settings()
