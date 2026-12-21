"""Settings, read from environment variables or a local .env file."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    # Graph. Without a URI the API uses an in-memory copy of the seed graph.
    neo4j_uri: str = ""
    neo4j_username: str = "neo4j"
    neo4j_password: str = ""
    neo4j_database: str = "neo4j"

    # Language model. Without a key the offline matcher is used.
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-5-5"
    muse_api_key: str = ""
    muse_base_url: str = "https://api.meta.ai/v1"
    muse_model: str = "muse-spark-1.1"

    # Speech and translation. Without a key the browser's own speech is used.
    sarvam_api_key: str = ""
    gnani_api_key: str = ""

    # Sign-in codes by workshop id, as JSON. Without them the demo code works everywhere.
    workshop_codes: dict[str, str] = {}
    brand_code: str = ""
    """Sign-in code of the manufacturer, for the console and for notices."""
    secret_key: str = ""

    # Synthetic case history, so the console has something to show.
    demo_cases: bool = True

    # Limits. Behind the web app the browser's address is in X-Forwarded-For.
    proxy_hops: int = 1
    """Proxies in front of this API that add an address to X-Forwarded-For."""
    paid_calls_per_hour: int = 2000
    """Calls to language and speech services, for everybody together. Above this the
    offline matcher answers, so nobody is locked out."""

    cors_origins: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
