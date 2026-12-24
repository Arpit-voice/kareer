from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "postgresql://kareer:kareer@localhost:5432/kareer"
    groq_api_key: str = ""
    search_mode: str = "hybrid"
    seed_india: bool = False
    demo_rate_limit: bool = False

    # gpt-oss supports strict json_schema output on Groq, which the ranker and judge rely on.
    agent_model: str = "openai/gpt-oss-120b"
    rank_model: str = "openai/gpt-oss-20b"
    judge_model: str = "openai/gpt-oss-120b"

    embed_model: str = "BAAI/bge-small-en-v1.5"

    # Keep ranking work bounded for a responsive free-tier demo. Larger pools
    # can exceed the provider's minute-level token limits and delay searches.
    retrieve_k: int = 12   # candidates handed to the ranker
    rank_workers: int = 1  # ranker batches sent to Groq at once
    posting_chars: int = 1200  # characters of each posting the ranker reads
    matches_k: int = 8   # matches shown to the person


settings = Settings()
