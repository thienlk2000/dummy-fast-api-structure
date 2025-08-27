from typing import List, Optional
from pydantic import BaseSettings


class Settings(BaseSettings):
    app_name: str = "FastAPI Project"
    app_version: str = "0.1.0"
    debug: bool = True
    environment: str = "development"
    
    database_url: str
    database_test_url: str = None
    
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    allowed_origins: List[str] = ["http://localhost:3000", "http://localhost:8080"]
    
    # Elasticsearch settings
    elasticsearch_url: str = "http://localhost:9200"
    elasticsearch_username: Optional[str] = None
    elasticsearch_password: Optional[str] = None
    elasticsearch_index_prefix: str = "fastapi_blog"
    
    # AI/LLM settings
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    llm_provider: str = "openai"  # "openai" or "anthropic"
    llm_model: str = "gpt-3.5-turbo"
    llm_max_tokens: int = 1000
    llm_temperature: float = 0.3
    enable_ai_categorization: bool = True
    
    # External API settings
    wikipedia_api_url: str = "https://en.wikipedia.org/api/rest_v1"
    news_api_key: Optional[str] = None
    news_api_url: str = "https://newsapi.org/v2"
    github_api_url: str = "https://api.github.com"
    content_api_timeout: int = 30
    enable_external_enrichment: bool = True
    max_external_requests_per_minute: int = 60
    
    # RAG/Vector Database settings
    enable_rag: bool = True
    vector_db_type: str = "chroma"  # "chroma", "faiss", or "elasticsearch"
    chroma_db_path: str = "./data/chroma"
    embedding_model: str = "all-MiniLM-L6-v2"  # Sentence transformer model
    embedding_dimension: int = 384
    chunk_size: int = 1000
    chunk_overlap: int = 200
    rag_retrieval_k: int = 5  # Number of similar chunks to retrieve
    rag_temperature: float = 0.1
    rag_max_tokens: int = 2000
    
    # Kafka settings
    kafka_bootstrap_servers: List[str] = ["localhost:9092"]
    kafka_blog_topic: str = "blog-posts"
    kafka_consumer_group: str = "fastapi-blog-consumer"
    kafka_auto_offset_reset: str = "earliest"
    kafka_enable_auto_commit: bool = True
    kafka_auto_commit_interval_ms: int = 1000
    kafka_session_timeout_ms: int = 30000
    kafka_heartbeat_interval_ms: int = 10000
    kafka_max_poll_records: int = 100
    enable_kafka_consumer: bool = True
    
    # Scheduler settings
    enable_scheduler: bool = True
    scheduler_timezone: str = "UTC"
    blog_cleanup_enabled: bool = True
    blog_cleanup_hour: int = 2  # Run at 2 AM daily
    blog_cleanup_minute: int = 0
    blog_retention_days: int = 30  # Remove blogs older than 30 days
    cleanup_batch_size: int = 100  # Process blogs in batches
    cleanup_dry_run: bool = False  # Set to True for testing without actual deletion
    
    class Config:
        env_file = ".env"


settings = Settings()