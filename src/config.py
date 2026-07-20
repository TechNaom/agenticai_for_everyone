from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # AWS
    aws_region: str = "us-east-1"
    aws_profile: str | None = None

    # S3
    s3_bucket: str = "bank-peer-review-docs"

    # SEC EDGAR
    edgar_user_agent: str = "BankPeerReview contact@yourcompany.com"

    # Bedrock
    bedrock_region: str = "us-east-1"
    bedrock_model_id: str = "anthropic.claude-sonnet-4-6"
    bedrock_embed_model_id: str = "amazon.titan-embed-text-v1"

    # OpenSearch
    opensearch_url: str = ""
    opensearch_index: str = "bank-filings"

    # PostgreSQL
    db_host: str = ""
    db_port: int = 5432
    db_name: str = "bank_peer_review"
    db_user: str = "admin"
    db_password: str = ""

    # LangSmith
    langchain_tracing_v2: bool = False
    langchain_api_key: str = ""
    langchain_project: str = "bank-peer-review"

    # LLM provider for prompt path
    # mock = deterministic local test client
    # openai_compatible = hosted low-cost provider using /chat/completions
    llm_provider: str = "mock"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 45


settings = Settings()
