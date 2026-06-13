"""Application settings for the IaC Composer backend."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root (one level up from this backend/ package).
ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Backend configuration, overridable via environment variables (prefix IAC_)."""

    model_config = SettingsConfigDict(env_prefix="IAC_", env_file=".env", extra="ignore")

    # SQLite database location. Defaults to a file in the project root.
    database_url: str = f"sqlite:///{ROOT_DIR / 'iac_composer.db'}"

    # API metadata.
    app_title: str = "IaC Composer API"
    app_version: str = "0.1.0"

    # --- Research agent (LLM) ---
    # Provider is configurable; currently "bedrock" (AWS) is implemented.
    llm_provider: str = "bedrock"
    bedrock_model_id: str = "amazon.nova-lite-v1:0"
    bedrock_region: str = "us-east-1"

    # --- Retrieval (keyless DuckDuckGo search + httpx/BeautifulSoup scrape) ---
    research_max_results: int = 5  # search results to fetch per query

    # --- Embeddings (local sentence-transformers) ---
    embedding_model: str = "all-MiniLM-L6-v2"
    chunk_size: int = 1000  # characters per chunk
    chunk_overlap: int = 150

    # --- Vector store (Chroma) ---
    chroma_dir: str = str(ROOT_DIR / "chroma_store")


settings = Settings()