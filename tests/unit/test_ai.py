#!/usr/bin/env python3
"""
Unit tests for AI module
Tests LLM integration, external API clients, and AI services
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime
import json
import httpx

from src.ai.client import LLMClient, OpenAIClient, AnthropicClient
from src.ai.external_client import ExternalAPIClient
from src.ai.service import AIService
from src.ai.schemas import (
    CategoryAnalysisRequest, CategoryAnalysisResponse,
    TopicAnalysisRequest, TopicAnalysisResponse,
    TagSuggestionRequest, TagSuggestionResponse,
    ExternalDataRequest, ExternalDataResponse
)
from src.ai.utils import (
    extract_categories_from_response,
    format_blog_content_for_analysis,
    validate_ai_response,
    clean_ai_response_text
)
from src.ai.prompts import (
    CATEGORY_ANALYSIS_PROMPT,
    TOPIC_ANALYSIS_PROMPT,
    TAG_SUGGESTION_PROMPT,
    CONTENT_ANALYSIS_PROMPT
)


class TestLLMClient:
    """Test LLM client functionality"""
    
    @pytest.fixture
    def mock_openai_client(self):
        """Mock OpenAI client"""
        mock_client = Mock()
        mock_client.chat.completions.create = AsyncMock()
        return mock_client
    
    @pytest.fixture
    def openai_client(self, mock_openai_client):
        """Create OpenAI client with mocked dependencies"""
        with patch('openai.AsyncOpenAI', return_value=mock_openai_client):
            client = OpenAIClient(api_key="test-key")
            return client
    
    def test_openai_client_init(self, openai_client):
        """Test OpenAI client initialization"""
        assert openai_client.api_key == "test-key"
        assert openai_client.model == "gpt-3.5-turbo"
    
    @pytest.mark.asyncio
    async def test_openai_generate_response(self, openai_client, mock_openai_client):
        """Test OpenAI response generation"""
        # Mock response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message = Mock()
        mock_response.choices[0].message.content = "Test AI response"
        mock_openai_client.chat.completions.create.return_value = mock_response
        
        response = await openai_client.generate_response("Test prompt")
        
        assert response == "Test AI response"
        mock_openai_client.chat.completions.create.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_openai_generate_response_error(self, openai_client, mock_openai_client):
        """Test OpenAI response generation with error"""
        mock_openai_client.chat.completions.create.side_effect = Exception("API Error")
        
        with pytest.raises(Exception, match="API Error"):
            await openai_client.generate_response("Test prompt")
    
    @pytest.fixture
    def mock_anthropic_client(self):
        """Mock Anthropic client"""
        mock_client = Mock()
        mock_client.messages.create = AsyncMock()
        return mock_client
    
    @pytest.fixture
    def anthropic_client(self, mock_anthropic_client):
        """Create Anthropic client with mocked dependencies"""
        with patch('anthropic.AsyncAnthropic', return_value=mock_anthropic_client):
            client = AnthropicClient(api_key="test-key")
            return client
    
    @pytest.mark.asyncio
    async def test_anthropic_generate_response(self, anthropic_client, mock_anthropic_client):
        """Test Anthropic response generation"""
        # Mock response
        mock_response = Mock()
        mock_response.content = [Mock()]
        mock_response.content[0].text = "Test AI response"
        mock_anthropic_client.messages.create.return_value = mock_response
        
        response = await anthropic_client.generate_response("Test prompt")
        
        assert response == "Test AI response"
        mock_anthropic_client.messages.create.assert_called_once()


class TestExternalAPIClient:
    """Test external API client functionality"""
    
    @pytest.fixture
    def mock_http_client(self):
        """Mock HTTP client"""
        mock_client = Mock()
        mock_client.get = AsyncMock()
        mock_client.post = AsyncMock()
        mock_client.aclose = AsyncMock()
        return mock_client
    
    @pytest.fixture
    def external_client(self, mock_http_client):
        """Create ExternalAPIClient with mocked HTTP client"""
        with patch('httpx.AsyncClient', return_value=mock_http_client):
            client = ExternalAPIClient()
            client._client = mock_http_client
            return client
    
    @pytest.mark.asyncio
    async def test_fetch_wikipedia_data(self, external_client, mock_http_client):
        """Test fetching Wikipedia data"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "query": {
                "pages": {
                    "12345": {
                        "title": "Test Topic",
                        "extract": "Test content about the topic",
                        "fullurl": "https://en.wikipedia.org/wiki/Test_Topic"
                    }
                }
            }
        }
        mock_response.raise_for_status = Mock()
        mock_http_client.get.return_value = mock_response
        
        result = await external_client.fetch_wikipedia_data("Test Topic")
        
        assert result["title"] == "Test Topic"
        assert result["content"] == "Test content about the topic"
        assert "url" in result
        mock_http_client.get.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_fetch_github_data(self, external_client, mock_http_client):
        """Test fetching GitHub data"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "items": [
                {
                    "name": "test-repo",
                    "description": "Test repository",
                    "html_url": "https://github.com/user/test-repo",
                    "stargazers_count": 100,
                    "language": "Python"
                }
            ]
        }
        mock_response.raise_for_status = Mock()
        mock_http_client.get.return_value = mock_response
        
        result = await external_client.fetch_github_data("python machine learning")
        
        assert len(result) > 0
        assert result[0]["name"] == "test-repo"
        assert result[0]["stars"] == 100
        mock_http_client.get.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_fetch_news_data(self, external_client, mock_http_client):
        """Test fetching news data"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "articles": [
                {
                    "title": "Test News Article",
                    "description": "Test news description",
                    "url": "https://example.com/news/1",
                    "publishedAt": "2023-01-01T12:00:00Z",
                    "source": {"name": "Test Source"}
                }
            ]
        }
        mock_response.raise_for_status = Mock()
        mock_http_client.get.return_value = mock_response
        
        result = await external_client.fetch_news_data("technology")
        
        assert len(result) > 0
        assert result[0]["title"] == "Test News Article"
        assert result[0]["source"] == "Test Source"
        mock_http_client.get.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_api_request_with_retry(self, external_client, mock_http_client):
        """Test API request with retry mechanism"""
        # First call fails, second succeeds
        mock_response_error = Mock()
        mock_response_error.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Server Error", request=Mock(), response=Mock()
        )
        
        mock_response_success = Mock()
        mock_response_success.json.return_value = {"success": True}
        mock_response_success.raise_for_status = Mock()
        
        mock_http_client.get.side_effect = [mock_response_error, mock_response_success]
        
        result = await external_client._make_request("GET", "https://api.example.com/test")
        
        assert result["success"] is True
        assert mock_http_client.get.call_count == 2


class TestAIService:
    """Test AI service functionality"""
    
    @pytest.fixture
    def mock_llm_client(self):
        """Mock LLM client"""
        mock_client = Mock()
        mock_client.generate_response = AsyncMock()
        return mock_client
    
    @pytest.fixture
    def mock_external_client(self):
        """Mock external API client"""
        mock_client = Mock()
        mock_client.fetch_wikipedia_data = AsyncMock()
        mock_client.fetch_github_data = AsyncMock()
        mock_client.fetch_news_data = AsyncMock()
        return mock_client
    
    @pytest.fixture
    def ai_service(self, mock_llm_client, mock_external_client):
        """Create AI service with mocked clients"""
        return AIService(
            llm_client=mock_llm_client,
            external_client=mock_external_client
        )
    
    @pytest.mark.asyncio
    async def test_analyze_category(self, ai_service, mock_llm_client):
        """Test blog category analysis"""
        request = CategoryAnalysisRequest(
            title="Introduction to Machine Learning",
            content="This blog post covers the basics of machine learning...",
            existing_categories=["technology", "science"]
        )
        
        mock_llm_client.generate_response.return_value = json.dumps({
            "primary_category": "technology",
            "secondary_categories": ["artificial-intelligence", "data-science"],
            "confidence": 0.95,
            "reasoning": "Content focuses on ML concepts"
        })
        
        result = await ai_service.analyze_category(request)
        
        assert isinstance(result, CategoryAnalysisResponse)
        assert result.primary_category == "technology"
        assert "artificial-intelligence" in result.secondary_categories
        assert result.confidence == 0.95
        mock_llm_client.generate_response.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_analyze_topic(self, ai_service, mock_llm_client):
        """Test blog topic analysis"""
        request = TopicAnalysisRequest(
            title="Deep Learning with PyTorch",
            content="This tutorial covers deep learning implementations..."
        )
        
        mock_llm_client.generate_response.return_value = json.dumps({
            "main_topics": ["deep learning", "pytorch", "neural networks"],
            "subtopics": ["training", "optimization", "backpropagation"],
            "complexity_level": "intermediate",
            "target_audience": "developers"
        })
        
        result = await ai_service.analyze_topic(request)
        
        assert isinstance(result, TopicAnalysisResponse)
        assert "deep learning" in result.main_topics
        assert result.complexity_level == "intermediate"
        assert result.target_audience == "developers"
    
    @pytest.mark.asyncio
    async def test_suggest_tags(self, ai_service, mock_llm_client):
        """Test tag suggestion"""
        request = TagSuggestionRequest(
            title="Building REST APIs with FastAPI",
            content="Learn how to build modern web APIs...",
            existing_tags=["python", "web development"]
        )
        
        mock_llm_client.generate_response.return_value = json.dumps({
            "suggested_tags": ["fastapi", "rest-api", "python", "web-framework"],
            "tag_relevance": {
                "fastapi": 0.95,
                "rest-api": 0.90,
                "python": 0.85,
                "web-framework": 0.80
            }
        })
        
        result = await ai_service.suggest_tags(request)
        
        assert isinstance(result, TagSuggestionResponse)
        assert "fastapi" in result.suggested_tags
        assert result.tag_relevance["fastapi"] == 0.95
    
    @pytest.mark.asyncio
    async def test_fetch_external_data(self, ai_service, mock_external_client):
        """Test fetching external data"""
        request = ExternalDataRequest(
            query="machine learning",
            sources=["wikipedia", "github"],
            limit=5
        )
        
        mock_external_client.fetch_wikipedia_data.return_value = {
            "title": "Machine Learning",
            "content": "ML is a subset of AI...",
            "url": "https://wikipedia.org/wiki/Machine_learning"
        }
        
        mock_external_client.fetch_github_data.return_value = [
            {
                "name": "scikit-learn",
                "description": "Machine learning library",
                "url": "https://github.com/scikit-learn/scikit-learn",
                "stars": 50000,
                "language": "Python"
            }
        ]
        
        result = await ai_service.fetch_external_data(request)
        
        assert isinstance(result, ExternalDataResponse)
        assert len(result.data) > 0
        assert "wikipedia" in [item["source"] for item in result.data]
        assert "github" in [item["source"] for item in result.data]
    
    @pytest.mark.asyncio
    async def test_analyze_content_sentiment(self, ai_service, mock_llm_client):
        """Test content sentiment analysis"""
        content = "This is an amazing tutorial that really helped me understand the concepts!"
        
        mock_llm_client.generate_response.return_value = json.dumps({
            "sentiment": "positive",
            "confidence": 0.92,
            "emotions": ["happiness", "satisfaction"],
            "key_phrases": ["amazing tutorial", "really helped"]
        })
        
        result = await ai_service.analyze_content_sentiment(content)
        
        assert result["sentiment"] == "positive"
        assert result["confidence"] == 0.92
        assert "happiness" in result["emotions"]
        mock_llm_client.generate_response.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_generate_summary(self, ai_service, mock_llm_client):
        """Test content summary generation"""
        content = "This is a long blog post about machine learning that covers various topics..."
        
        mock_llm_client.generate_response.return_value = "A comprehensive guide to machine learning fundamentals and applications."
        
        result = await ai_service.generate_summary(content, max_length=100)
        
        assert len(result) <= 100
        assert "machine learning" in result.lower()
        mock_llm_client.generate_response.assert_called_once()


class TestAIUtils:
    """Test AI utility functions"""
    
    def test_extract_categories_from_response(self):
        """Test extracting categories from AI response"""
        ai_response = json.dumps({
            "primary_category": "technology",
            "secondary_categories": ["ai", "programming"],
            "confidence": 0.9
        })
        
        result = extract_categories_from_response(ai_response)
        
        assert result["primary_category"] == "technology"
        assert "ai" in result["secondary_categories"]
        assert result["confidence"] == 0.9
    
    def test_extract_categories_from_invalid_response(self):
        """Test extracting categories from invalid response"""
        invalid_response = "This is not valid JSON"
        
        result = extract_categories_from_response(invalid_response)
        
        assert result is None
    
    def test_format_blog_content_for_analysis(self):
        """Test formatting blog content for analysis"""
        blog_data = {
            "title": "Test Blog Post",
            "content": "This is the blog content...",
            "tags": ["test", "blog"],
            "category": "technology"
        }
        
        formatted = format_blog_content_for_analysis(blog_data)
        
        assert "Title: Test Blog Post" in formatted
        assert "Content: This is the blog content..." in formatted
        assert "Tags: test, blog" in formatted
        assert "Category: technology" in formatted
    
    def test_validate_ai_response_valid(self):
        """Test validating valid AI response"""
        response = {
            "primary_category": "technology",
            "confidence": 0.9
        }
        required_fields = ["primary_category", "confidence"]
        
        is_valid = validate_ai_response(response, required_fields)
        
        assert is_valid is True
    
    def test_validate_ai_response_invalid(self):
        """Test validating invalid AI response"""
        response = {
            "primary_category": "technology"
            # Missing confidence field
        }
        required_fields = ["primary_category", "confidence"]
        
        is_valid = validate_ai_response(response, required_fields)
        
        assert is_valid is False
    
    def test_clean_ai_response_text(self):
        """Test cleaning AI response text"""
        dirty_text = "  \n\nThis is a response with extra whitespace.  \n\n  "
        
        cleaned = clean_ai_response_text(dirty_text)
        
        assert cleaned == "This is a response with extra whitespace."
        assert not cleaned.startswith(" ")
        assert not cleaned.endswith(" ")


class TestAISchemas:
    """Test AI schemas validation"""
    
    def test_category_analysis_request_valid(self):
        """Test valid category analysis request"""
        request = CategoryAnalysisRequest(
            title="Test Blog",
            content="Test content",
            existing_categories=["tech", "science"]
        )
        
        assert request.title == "Test Blog"
        assert request.content == "Test content"
        assert len(request.existing_categories) == 2
    
    def test_category_analysis_response_valid(self):
        """Test valid category analysis response"""
        response = CategoryAnalysisResponse(
            primary_category="technology",
            secondary_categories=["ai", "programming"],
            confidence=0.95,
            reasoning="Content focuses on technical topics"
        )
        
        assert response.primary_category == "technology"
        assert len(response.secondary_categories) == 2
        assert response.confidence == 0.95
    
    def test_topic_analysis_request_valid(self):
        """Test valid topic analysis request"""
        request = TopicAnalysisRequest(
            title="Machine Learning Guide",
            content="Comprehensive ML tutorial..."
        )
        
        assert request.title == "Machine Learning Guide"
        assert request.content == "Comprehensive ML tutorial..."
    
    def test_topic_analysis_response_valid(self):
        """Test valid topic analysis response"""
        response = TopicAnalysisResponse(
            main_topics=["machine learning", "data science"],
            subtopics=["supervised learning", "neural networks"],
            complexity_level="intermediate",
            target_audience="developers"
        )
        
        assert len(response.main_topics) == 2
        assert response.complexity_level == "intermediate"
        assert response.target_audience == "developers"
    
    def test_tag_suggestion_request_valid(self):
        """Test valid tag suggestion request"""
        request = TagSuggestionRequest(
            title="FastAPI Tutorial",
            content="Learn FastAPI development...",
            existing_tags=["python", "web"]
        )
        
        assert request.title == "FastAPI Tutorial"
        assert len(request.existing_tags) == 2
    
    def test_external_data_request_valid(self):
        """Test valid external data request"""
        request = ExternalDataRequest(
            query="machine learning",
            sources=["wikipedia", "github", "news"],
            limit=10
        )
        
        assert request.query == "machine learning"
        assert len(request.sources) == 3
        assert request.limit == 10


class TestAIPrompts:
    """Test AI prompt templates"""
    
    def test_category_analysis_prompt_format(self):
        """Test category analysis prompt formatting"""
        blog_content = "Title: Test\nContent: Test content"
        existing_categories = ["tech", "science"]
        
        prompt = CATEGORY_ANALYSIS_PROMPT.format(
            blog_content=blog_content,
            existing_categories=", ".join(existing_categories)
        )
        
        assert "Test content" in prompt
        assert "tech, science" in prompt
        assert "JSON format" in prompt
    
    def test_topic_analysis_prompt_format(self):
        """Test topic analysis prompt formatting"""
        blog_content = "Title: ML Guide\nContent: Machine learning tutorial"
        
        prompt = TOPIC_ANALYSIS_PROMPT.format(blog_content=blog_content)
        
        assert "Machine learning tutorial" in prompt
        assert "main topics" in prompt.lower()
    
    def test_tag_suggestion_prompt_format(self):
        """Test tag suggestion prompt formatting"""
        blog_content = "Title: FastAPI\nContent: Web API development"
        existing_tags = ["python", "web"]
        
        prompt = TAG_SUGGESTION_PROMPT.format(
            blog_content=blog_content,
            existing_tags=", ".join(existing_tags)
        )
        
        assert "Web API development" in prompt
        assert "python, web" in prompt


# Integration-like tests for AI functionality
class TestAIIntegration:
    """Integration tests for AI module components"""
    
    @pytest.mark.asyncio
    async def test_full_ai_analysis_workflow(self):
        """Test complete AI analysis workflow"""
        # Mock LLM client
        mock_llm_client = Mock()
        mock_llm_client.generate_response = AsyncMock()
        
        # Mock external client  
        mock_external_client = Mock()
        mock_external_client.fetch_wikipedia_data = AsyncMock(return_value={
            "title": "Machine Learning",
            "content": "ML is a subset of AI",
            "url": "https://wikipedia.org/wiki/ML"
        })
        
        # Create AI service
        ai_service = AIService(
            llm_client=mock_llm_client,
            external_client=mock_external_client
        )
        
        # Test category analysis
        mock_llm_client.generate_response.return_value = json.dumps({
            "primary_category": "technology",
            "secondary_categories": ["ai"],
            "confidence": 0.9,
            "reasoning": "Tech content"
        })
        
        category_request = CategoryAnalysisRequest(
            title="ML Guide",
            content="Machine learning tutorial",
            existing_categories=["tech"]
        )
        
        category_result = await ai_service.analyze_category(category_request)
        assert category_result.primary_category == "technology"
        
        # Test topic analysis
        mock_llm_client.generate_response.return_value = json.dumps({
            "main_topics": ["machine learning"],
            "subtopics": ["supervised learning"],
            "complexity_level": "beginner",
            "target_audience": "students"
        })
        
        topic_request = TopicAnalysisRequest(
            title="ML Guide",
            content="Machine learning tutorial"
        )
        
        topic_result = await ai_service.analyze_topic(topic_request)
        assert "machine learning" in topic_result.main_topics
        
        # Test external data fetch
        external_request = ExternalDataRequest(
            query="machine learning",
            sources=["wikipedia"],
            limit=1
        )
        
        external_result = await ai_service.fetch_external_data(external_request)
        assert len(external_result.data) > 0
        
        # Verify all components worked together
        assert mock_llm_client.generate_response.call_count == 2
        mock_external_client.fetch_wikipedia_data.assert_called_once()