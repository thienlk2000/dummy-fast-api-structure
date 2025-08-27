#!/usr/bin/env python3
"""
Unit tests for search module
Tests Elasticsearch integration and search functionality
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime
import json

from src.search.client import ElasticsearchClient
from src.search.service import SearchService
from src.search.schemas import (
    SearchQuery, SearchResult, SearchResponse, 
    SearchFilter, IndexDocument, SearchSuggestion
)
from src.search.utils import (
    prepare_blog_document, 
    create_search_query, 
    format_search_results
)


class TestElasticsearchClient:
    """Test Elasticsearch client functionality"""
    
    @pytest.fixture
    def mock_es_client(self):
        """Mock Elasticsearch client"""
        mock_client = Mock()
        mock_client.ping = AsyncMock(return_value=True)
        mock_client.indices = Mock()
        mock_client.indices.exists = AsyncMock(return_value=False)
        mock_client.indices.create = AsyncMock()
        mock_client.indices.delete = AsyncMock()
        mock_client.index = AsyncMock()
        mock_client.get = AsyncMock()
        mock_client.update = AsyncMock()
        mock_client.delete = AsyncMock()
        mock_client.search = AsyncMock()
        mock_client.count = AsyncMock()
        mock_client.bulk = AsyncMock()
        return mock_client
    
    @pytest.fixture
    def es_client(self, mock_es_client):
        """Create ElasticsearchClient with mocked dependencies"""
        with patch('elasticsearch.AsyncElasticsearch', return_value=mock_es_client):
            client = ElasticsearchClient(
                host="localhost",
                port=9200,
                index_name="test_blogs"
            )
            client._client = mock_es_client
            return client
    
    def test_init(self, es_client):
        """Test client initialization"""
        assert es_client.host == "localhost"
        assert es_client.port == 9200
        assert es_client.index_name == "test_blogs"
    
    @pytest.mark.asyncio
    async def test_health_check_success(self, es_client, mock_es_client):
        """Test successful health check"""
        mock_es_client.ping.return_value = True
        
        result = await es_client.health_check()
        
        assert result is True
        mock_es_client.ping.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_health_check_failure(self, es_client, mock_es_client):
        """Test failed health check"""
        mock_es_client.ping.side_effect = Exception("Connection failed")
        
        result = await es_client.health_check()
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_create_index_new(self, es_client, mock_es_client):
        """Test creating new index"""
        mock_es_client.indices.exists.return_value = False
        
        await es_client.create_index()
        
        mock_es_client.indices.exists.assert_called_once_with(index="test_blogs")
        mock_es_client.indices.create.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_index_exists(self, es_client, mock_es_client):
        """Test creating index when it already exists"""
        mock_es_client.indices.exists.return_value = True
        
        await es_client.create_index()
        
        mock_es_client.indices.create.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_index_document(self, es_client, mock_es_client):
        """Test indexing a document"""
        document = IndexDocument(
            id="1",
            title="Test Blog",
            content="Test content",
            summary="Test summary",
            tags=["test"],
            category="tech",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        mock_es_client.index.return_value = {"_id": "1", "result": "created"}
        
        result = await es_client.index_document("1", document)
        
        assert result == {"_id": "1", "result": "created"}
        mock_es_client.index.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_document(self, es_client, mock_es_client):
        """Test getting a document"""
        mock_es_client.get.return_value = {
            "_id": "1",
            "_source": {"title": "Test Blog", "content": "Test content"}
        }
        
        result = await es_client.get_document("1")
        
        assert result["_id"] == "1"
        assert result["_source"]["title"] == "Test Blog"
        mock_es_client.get.assert_called_once_with(index="test_blogs", id="1")
    
    @pytest.mark.asyncio
    async def test_search_documents(self, es_client, mock_es_client):
        """Test searching documents"""
        query = {"match": {"title": "test"}}
        mock_es_client.search.return_value = {
            "hits": {
                "total": {"value": 1},
                "hits": [
                    {
                        "_id": "1",
                        "_score": 1.0,
                        "_source": {"title": "Test Blog", "content": "Test content"}
                    }
                ]
            }
        }
        
        result = await es_client.search_documents(query)
        
        assert result["hits"]["total"]["value"] == 1
        assert len(result["hits"]["hits"]) == 1
        mock_es_client.search.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_delete_document(self, es_client, mock_es_client):
        """Test deleting a document"""
        mock_es_client.delete.return_value = {"result": "deleted"}
        
        result = await es_client.delete_document("1")
        
        assert result["result"] == "deleted"
        mock_es_client.delete.assert_called_once_with(index="test_blogs", id="1")


class TestSearchService:
    """Test search service functionality"""
    
    @pytest.fixture
    def mock_es_client(self):
        """Mock Elasticsearch client"""
        mock_client = Mock(spec=ElasticsearchClient)
        mock_client.health_check = AsyncMock(return_value=True)
        mock_client.create_index = AsyncMock()
        mock_client.index_document = AsyncMock()
        mock_client.search_documents = AsyncMock()
        mock_client.get_document = AsyncMock()
        mock_client.update_document = AsyncMock()
        mock_client.delete_document = AsyncMock()
        return mock_client
    
    @pytest.fixture
    def search_service(self, mock_es_client):
        """Create SearchService with mocked client"""
        return SearchService(client=mock_es_client)
    
    @pytest.fixture
    def sample_blog_post(self):
        """Sample blog post data"""
        return {
            "id": 1,
            "title": "Test Blog Post",
            "content": "This is a test blog post content with some keywords",
            "summary": "Test summary",
            "slug": "test-blog-post",
            "tags": ["test", "blog"],
            "category": "tech",
            "author": "Test Author",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "published": True
        }
    
    @pytest.mark.asyncio
    async def test_index_blog_post(self, search_service, mock_es_client, sample_blog_post):
        """Test indexing a blog post"""
        mock_es_client.index_document.return_value = {"result": "created"}
        
        result = await search_service.index_blog_post(sample_blog_post)
        
        assert result["result"] == "created"
        mock_es_client.index_document.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_search_posts_basic(self, search_service, mock_es_client):
        """Test basic post search"""
        search_query = SearchQuery(
            query="test",
            limit=10,
            offset=0
        )
        
        mock_es_client.search_documents.return_value = {
            "hits": {
                "total": {"value": 1},
                "hits": [
                    {
                        "_id": "1",
                        "_score": 1.0,
                        "_source": {
                            "title": "Test Blog",
                            "content": "Test content",
                            "tags": ["test"],
                            "category": "tech"
                        }
                    }
                ]
            },
            "aggregations": {}
        }
        
        result = await search_service.search_posts(search_query)
        
        assert isinstance(result, SearchResponse)
        assert result.total == 1
        assert len(result.results) == 1
        assert result.results[0].title == "Test Blog"
        mock_es_client.search_documents.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_search_posts_with_filters(self, search_service, mock_es_client):
        """Test post search with filters"""
        search_query = SearchQuery(
            query="test",
            filters=SearchFilter(
                categories=["tech"],
                tags=["python"],
                date_from="2023-01-01",
                date_to="2023-12-31"
            ),
            limit=10,
            offset=0
        )
        
        mock_es_client.search_documents.return_value = {
            "hits": {
                "total": {"value": 0},
                "hits": []
            },
            "aggregations": {}
        }
        
        result = await search_service.search_posts(search_query)
        
        assert result.total == 0
        assert len(result.results) == 0
        mock_es_client.search_documents.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_suggestions(self, search_service, mock_es_client):
        """Test getting search suggestions"""
        mock_es_client.search_documents.return_value = {
            "hits": {
                "hits": [
                    {"_source": {"title": "Test Blog 1"}},
                    {"_source": {"title": "Test Blog 2"}}
                ]
            }
        }
        
        result = await search_service.get_suggestions("test")
        
        assert len(result) == 2
        assert all(isinstance(item, SearchSuggestion) for item in result)
        mock_es_client.search_documents.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_delete_post(self, search_service, mock_es_client):
        """Test deleting a post from search index"""
        mock_es_client.delete_document.return_value = {"result": "deleted"}
        
        result = await search_service.delete_post(1)
        
        assert result["result"] == "deleted"
        mock_es_client.delete_document.assert_called_once_with("1")
    
    @pytest.mark.asyncio
    async def test_search_error_handling(self, search_service, mock_es_client):
        """Test error handling in search"""
        search_query = SearchQuery(query="test", limit=10, offset=0)
        mock_es_client.search_documents.side_effect = Exception("Search failed")
        
        with pytest.raises(Exception, match="Search failed"):
            await search_service.search_posts(search_query)


class TestSearchUtils:
    """Test search utility functions"""
    
    def test_prepare_blog_document(self):
        """Test blog document preparation"""
        blog_post = {
            "id": 1,
            "title": "Test Blog",
            "content": "Test content",
            "summary": "Test summary",
            "tags": ["test", "blog"],
            "category": "tech",
            "created_at": datetime(2023, 1, 1),
            "updated_at": datetime(2023, 1, 2)
        }
        
        document = prepare_blog_document(blog_post)
        
        assert isinstance(document, IndexDocument)
        assert document.id == "1"
        assert document.title == "Test Blog"
        assert document.content == "Test content"
        assert document.tags == ["test", "blog"]
        assert document.category == "tech"
    
    def test_create_search_query_basic(self):
        """Test creating basic search query"""
        search_params = SearchQuery(query="test", limit=10, offset=0)
        
        query = create_search_query(search_params)
        
        assert "query" in query
        assert "bool" in query["query"]
        assert "must" in query["query"]["bool"]
    
    def test_create_search_query_with_filters(self):
        """Test creating search query with filters"""
        search_params = SearchQuery(
            query="test",
            filters=SearchFilter(
                categories=["tech"],
                tags=["python"]
            ),
            limit=10,
            offset=0
        )
        
        query = create_search_query(search_params)
        
        assert "query" in query
        assert "bool" in query["query"]
        assert "filter" in query["query"]["bool"]
    
    def test_format_search_results(self):
        """Test formatting search results"""
        es_response = {
            "hits": {
                "total": {"value": 2},
                "hits": [
                    {
                        "_id": "1",
                        "_score": 1.0,
                        "_source": {
                            "title": "Test Blog 1",
                            "content": "Test content 1",
                            "summary": "Test summary 1",
                            "tags": ["test"],
                            "category": "tech",
                            "created_at": "2023-01-01T00:00:00",
                            "updated_at": "2023-01-01T00:00:00"
                        }
                    },
                    {
                        "_id": "2",
                        "_score": 0.8,
                        "_source": {
                            "title": "Test Blog 2",
                            "content": "Test content 2",
                            "summary": "Test summary 2",
                            "tags": ["blog"],
                            "category": "general",
                            "created_at": "2023-01-02T00:00:00",
                            "updated_at": "2023-01-02T00:00:00"
                        }
                    }
                ]
            },
            "aggregations": {
                "categories": {
                    "buckets": [
                        {"key": "tech", "doc_count": 1},
                        {"key": "general", "doc_count": 1}
                    ]
                }
            }
        }
        
        response = format_search_results(es_response, limit=10, offset=0)
        
        assert isinstance(response, SearchResponse)
        assert response.total == 2
        assert len(response.results) == 2
        assert response.results[0].title == "Test Blog 1"
        assert response.results[1].title == "Test Blog 2"
        assert response.results[0].score == 1.0
        assert response.results[1].score == 0.8
        assert "tech" in response.facets["categories"]
        assert "general" in response.facets["categories"]


class TestSearchSchemas:
    """Test search schemas validation"""
    
    def test_search_query_valid(self):
        """Test valid search query"""
        query = SearchQuery(
            query="test",
            limit=10,
            offset=0
        )
        
        assert query.query == "test"
        assert query.limit == 10
        assert query.offset == 0
        assert query.filters is None
    
    def test_search_query_with_filters(self):
        """Test search query with filters"""
        query = SearchQuery(
            query="test",
            filters=SearchFilter(
                categories=["tech", "science"],
                tags=["python", "programming"],
                date_from="2023-01-01",
                date_to="2023-12-31"
            ),
            limit=20,
            offset=10
        )
        
        assert query.filters.categories == ["tech", "science"]
        assert query.filters.tags == ["python", "programming"]
        assert query.filters.date_from == "2023-01-01"
        assert query.filters.date_to == "2023-12-31"
    
    def test_search_result_creation(self):
        """Test search result creation"""
        result = SearchResult(
            id="1",
            title="Test Blog",
            content="Test content",
            summary="Test summary",
            tags=["test"],
            category="tech",
            score=1.0,
            created_at=datetime(2023, 1, 1),
            updated_at=datetime(2023, 1, 1)
        )
        
        assert result.id == "1"
        assert result.title == "Test Blog"
        assert result.score == 1.0
    
    def test_search_response_creation(self):
        """Test search response creation"""
        results = [
            SearchResult(
                id="1",
                title="Test Blog",
                content="Test content",
                summary="Test summary",
                tags=["test"],
                category="tech",
                score=1.0,
                created_at=datetime(2023, 1, 1),
                updated_at=datetime(2023, 1, 1)
            )
        ]
        
        response = SearchResponse(
            total=1,
            results=results,
            limit=10,
            offset=0,
            facets={"categories": {"tech": 1}},
            took=50
        )
        
        assert response.total == 1
        assert len(response.results) == 1
        assert response.facets["categories"]["tech"] == 1
        assert response.took == 50
    
    def test_index_document_creation(self):
        """Test index document creation"""
        doc = IndexDocument(
            id="1",
            title="Test Blog",
            content="Test content",
            summary="Test summary",
            tags=["test"],
            category="tech",
            created_at=datetime(2023, 1, 1),
            updated_at=datetime(2023, 1, 1)
        )
        
        assert doc.id == "1"
        assert doc.title == "Test Blog"
        assert doc.tags == ["test"]
        assert doc.category == "tech"
    
    def test_search_suggestion_creation(self):
        """Test search suggestion creation"""
        suggestion = SearchSuggestion(
            text="Test Blog Post",
            type="title",
            category="tech"
        )
        
        assert suggestion.text == "Test Blog Post"
        assert suggestion.type == "title"
        assert suggestion.category == "tech"


# Integration-like tests for search functionality
class TestSearchIntegration:
    """Integration tests for search module components"""
    
    @pytest.mark.asyncio
    async def test_full_search_workflow(self):
        """Test complete search workflow"""
        # Mock Elasticsearch client
        mock_es_client = Mock(spec=ElasticsearchClient)
        mock_es_client.health_check = AsyncMock(return_value=True)
        mock_es_client.create_index = AsyncMock()
        mock_es_client.index_document = AsyncMock(return_value={"result": "created"})
        mock_es_client.search_documents = AsyncMock(return_value={
            "hits": {
                "total": {"value": 1},
                "hits": [
                    {
                        "_id": "1",
                        "_score": 1.0,
                        "_source": {
                            "title": "Test Blog",
                            "content": "Test content",
                            "summary": "Test summary",
                            "tags": ["test"],
                            "category": "tech",
                            "created_at": "2023-01-01T00:00:00",
                            "updated_at": "2023-01-01T00:00:00"
                        }
                    }
                ]
            },
            "aggregations": {}
        })
        
        # Create search service
        search_service = SearchService(client=mock_es_client)
        
        # Index a blog post
        blog_post = {
            "id": 1,
            "title": "Test Blog",
            "content": "Test content",
            "summary": "Test summary",
            "tags": ["test"],
            "category": "tech",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        
        index_result = await search_service.index_blog_post(blog_post)
        assert index_result["result"] == "created"
        
        # Search for the blog post
        search_query = SearchQuery(query="test", limit=10, offset=0)
        search_result = await search_service.search_posts(search_query)
        
        assert search_result.total == 1
        assert len(search_result.results) == 1
        assert search_result.results[0].title == "Test Blog"
        
        # Verify all mocks were called
        mock_es_client.index_document.assert_called_once()
        mock_es_client.search_documents.assert_called_once()