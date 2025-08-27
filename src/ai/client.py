from typing import Optional, Dict, Any
import logging
from enum import Enum

from src.core.config import settings

logger = logging.getLogger(__name__)


class LLMProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


class LLMClient:
    _openai_client: Optional[Any] = None
    _anthropic_client: Optional[Any] = None
    
    @classmethod
    def get_client(cls, provider: Optional[str] = None) -> Any:
        """Get LLM client based on provider"""
        provider = provider or settings.llm_provider
        
        if provider == LLMProvider.OPENAI:
            return cls._get_openai_client()
        elif provider == LLMProvider.ANTHROPIC:
            return cls._get_anthropic_client()
        else:
            raise ValueError(f"Unsupported LLM provider: {provider}")
    
    @classmethod
    def _get_openai_client(cls):
        """Get OpenAI client"""
        if cls._openai_client is None:
            try:
                import openai
                if not settings.openai_api_key:
                    raise ValueError("OpenAI API key not configured")
                
                cls._openai_client = openai.OpenAI(
                    api_key=settings.openai_api_key
                )
                logger.info("OpenAI client initialized successfully")
            except ImportError:
                raise ValueError("OpenAI package not installed. Install with: pip install openai")
            except Exception as e:
                logger.error(f"Failed to initialize OpenAI client: {e}")
                raise
        
        return cls._openai_client
    
    @classmethod
    def _get_anthropic_client(cls):
        """Get Anthropic client"""
        if cls._anthropic_client is None:
            try:
                import anthropic
                if not settings.anthropic_api_key:
                    raise ValueError("Anthropic API key not configured")
                
                cls._anthropic_client = anthropic.Anthropic(
                    api_key=settings.anthropic_api_key
                )
                logger.info("Anthropic client initialized successfully")
            except ImportError:
                raise ValueError("Anthropic package not installed. Install with: pip install anthropic")
            except Exception as e:
                logger.error(f"Failed to initialize Anthropic client: {e}")
                raise
        
        return cls._anthropic_client
    
    @classmethod
    async def generate_completion(
        cls,
        prompt: str,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        provider: Optional[str] = None
    ) -> str:
        """Generate completion using the specified LLM provider"""
        provider = provider or settings.llm_provider
        model = model or settings.llm_model
        max_tokens = max_tokens or settings.llm_max_tokens
        temperature = temperature or settings.llm_temperature
        
        try:
            if provider == LLMProvider.OPENAI:
                return await cls._openai_completion(
                    prompt, model, max_tokens, temperature
                )
            elif provider == LLMProvider.ANTHROPIC:
                return await cls._anthropic_completion(
                    prompt, model, max_tokens, temperature
                )
            else:
                raise ValueError(f"Unsupported provider: {provider}")
        
        except Exception as e:
            logger.error(f"LLM completion failed with {provider}: {e}")
            raise
    
    @classmethod
    async def _openai_completion(
        cls,
        prompt: str,
        model: str,
        max_tokens: int,
        temperature: float
    ) -> str:
        """Generate completion using OpenAI"""
        client = cls._get_openai_client()
        
        response = await client.chat.completions.acreate(
            model=model,
            messages=[
                {"role": "system", "content": "You are a helpful AI assistant that categorizes blog content."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=max_tokens,
            temperature=temperature
        )
        
        return response.choices[0].message.content.strip()
    
    @classmethod
    async def _anthropic_completion(
        cls,
        prompt: str,
        model: str,
        max_tokens: int,
        temperature: float
    ) -> str:
        """Generate completion using Anthropic Claude"""
        client = cls._get_anthropic_client()
        
        response = await client.messages.acreate(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system="You are a helpful AI assistant that categorizes blog content.",
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        
        return response.content[0].text.strip()
    
    @classmethod
    def is_available(cls, provider: Optional[str] = None) -> bool:
        """Check if LLM provider is available and configured"""
        provider = provider or settings.llm_provider
        
        try:
            if provider == LLMProvider.OPENAI:
                return bool(settings.openai_api_key)
            elif provider == LLMProvider.ANTHROPIC:
                return bool(settings.anthropic_api_key)
            return False
        except Exception:
            return False
    
    @classmethod
    def get_available_models(cls, provider: Optional[str] = None) -> list:
        """Get list of available models for the provider"""
        provider = provider or settings.llm_provider
        
        if provider == LLMProvider.OPENAI:
            return [
                "gpt-3.5-turbo",
                "gpt-3.5-turbo-16k",
                "gpt-4",
                "gpt-4-32k",
                "gpt-4-turbo-preview"
            ]
        elif provider == LLMProvider.ANTHROPIC:
            return [
                "claude-3-haiku-20240307",
                "claude-3-sonnet-20240229",
                "claude-3-opus-20240229",
                "claude-2.1",
                "claude-2.0"
            ]
        
        return []


# Convenience function
def get_llm_client(provider: Optional[str] = None) -> Any:
    """Get LLM client instance"""
    return LLMClient.get_client(provider)