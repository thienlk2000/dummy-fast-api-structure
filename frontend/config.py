import os
from typing import Optional
from pydantic import BaseSettings


class Settings(BaseSettings):
    """Frontend configuration settings"""
    
    # FastAPI backend URL
    fastapi_base_url: str = "http://localhost:8000/api/v1"
    
    # UI Configuration
    page_size: int = 20
    max_search_results: int = 100
    
    # Feature flags
    enable_ai_features: bool = True
    enable_search_features: bool = True
    enable_analytics: bool = True
    
    # AI Settings
    default_llm_provider: str = "openai"
    default_max_tokens: int = 1000
    
    # Search Settings
    search_timeout: int = 30
    
    # Authentication (if needed later)
    auth_enabled: bool = False
    auth_token: Optional[str] = None
    
    class Config:
        env_file = ".env"
        env_prefix = "FRONTEND_"


# Global settings instance
settings = Settings()