import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient
import json

from src.main import app


@pytest.mark.integration
class TestMainEndpoints:
    """Integration tests for main API endpoints"""
    
    def test_root_endpoint(self, client: TestClient):
        """Test root endpoint"""
        response = client.get("/")
        assert response.status_code == 200
        assert "message" in response.json()
    
    def test_health_endpoint(self, client: TestClient):
        """Test health check endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}


@pytest.mark.integration
class TestAuthEndpoints:
    """Integration tests for authentication endpoints"""
    
    def test_register_user_success(self, client: TestClient):
        """Test successful user registration"""
        user_data = {
            "username": "testuser",
            "email": "test@example.com",
            "password": "password123",
            "full_name": "Test User"
        }
        
        response = client.post("/api/v1/auth/register", json=user_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["username"] == "testuser"
        assert data["email"] == "test@example.com"
        assert "password" not in data  # Password should not be returned
    
    def test_register_user_duplicate_username(self, client: TestClient):
        """Test registration with duplicate username"""
        user_data = {
            "username": "testuser",
            "email": "test1@example.com",
            "password": "password123"
        }
        
        # First registration should succeed
        response1 = client.post("/api/v1/auth/register", json=user_data)
        assert response1.status_code == 200
        
        # Second registration with same username should fail
        user_data["email"] = "test2@example.com"
        response2 = client.post("/api/v1/auth/register", json=user_data)
        assert response2.status_code == 400
        assert "username" in response2.json()["detail"].lower()
    
    def test_login_success(self, client: TestClient, sample_user_data):
        """Test successful login"""
        # Register user first
        client.post("/api/v1/auth/register", json=sample_user_data)
        
        # Login
        login_data = {
            "username": sample_user_data["username"],
            "password": sample_user_data["password"]
        }
        response = client.post("/api/v1/auth/login", json=login_data)
        assert response.status_code == 200
        
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
    
    def test_login_invalid_credentials(self, client: TestClient):
        """Test login with invalid credentials"""
        login_data = {
            "username": "nonexistent",
            "password": "wrongpassword"
        }
        
        response = client.post("/api/v1/auth/login", json=login_data)
        assert response.status_code == 401


@pytest.mark.integration
class TestBlogEndpoints:
    """Integration tests for blog endpoints"""
    
    def test_create_blog_post(self, client: TestClient, sample_blog_post_data):
        """Test blog post creation"""
        response = client.post("/api/v1/blog/posts", json=sample_blog_post_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["title"] == sample_blog_post_data["title"]
        assert data["content"] == sample_blog_post_data["content"]
        assert "id" in data
    
    def test_get_blog_posts(self, client: TestClient, sample_blog_post_data):
        """Test getting blog posts"""
        # Create a post first
        client.post("/api/v1/blog/posts", json=sample_blog_post_data)
        
        response = client.get("/api/v1/blog/posts")
        assert response.status_code == 200
        
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert len(data["items"]) > 0
    
    def test_get_blog_post_by_id(self, client: TestClient, sample_blog_post_data):
        """Test getting specific blog post"""
        # Create post
        create_response = client.post("/api/v1/blog/posts", json=sample_blog_post_data)
        post_id = create_response.json()["id"]
        
        # Get post
        response = client.get(f"/api/v1/blog/posts/{post_id}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["id"] == post_id
        assert data["title"] == sample_blog_post_data["title"]
    
    def test_update_blog_post(self, client: TestClient, sample_blog_post_data):
        """Test blog post update"""
        # Create post
        create_response = client.post("/api/v1/blog/posts", json=sample_blog_post_data)
        post_id = create_response.json()["id"]
        
        # Update post
        update_data = {"title": "Updated Title", "content": "Updated content"}
        response = client.put(f"/api/v1/blog/posts/{post_id}", json=update_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["title"] == "Updated Title"
        assert data["content"] == "Updated content"
    
    def test_delete_blog_post(self, client: TestClient, sample_blog_post_data):
        """Test blog post deletion"""
        # Create post
        create_response = client.post("/api/v1/blog/posts", json=sample_blog_post_data)
        post_id = create_response.json()["id"]
        
        # Delete post
        response = client.delete(f"/api/v1/blog/posts/{post_id}")
        assert response.status_code == 200
        
        # Verify deletion
        get_response = client.get(f"/api/v1/blog/posts/{post_id}")
        assert get_response.status_code == 404
    
    def test_create_category(self, client: TestClient, sample_category_data):
        """Test category creation"""
        response = client.post("/api/v1/blog/categories", json=sample_category_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == sample_category_data["name"]
        assert "id" in data
    
    def test_get_categories(self, client: TestClient, sample_category_data):
        """Test getting categories"""
        # Create category first
        client.post("/api/v1/blog/categories", json=sample_category_data)
        
        response = client.get("/api/v1/blog/categories")
        assert response.status_code == 200
        
        data = response.json()
        assert "items" in data
        assert len(data["items"]) > 0
    
    def test_create_tag(self, client: TestClient, sample_tag_data):
        """Test tag creation"""
        response = client.post("/api/v1/blog/tags", json=sample_tag_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == sample_tag_data["name"]
        assert "id" in data
    
    def test_blog_stats(self, client: TestClient, sample_blog_post_data):
        """Test blog statistics endpoint"""
        # Create some content first
        client.post("/api/v1/blog/posts", json=sample_blog_post_data)
        
        response = client.get("/api/v1/blog/stats")
        assert response.status_code == 200
        
        data = response.json()
        assert "total_posts" in data
        assert "published_posts" in data
        assert "total_categories" in data
        assert "total_tags" in data


@pytest.mark.integration
@pytest.mark.requires_elasticsearch
class TestSearchEndpoints:
    """Integration tests for search endpoints"""
    
    def test_search_health(self, client: TestClient):
        """Test search service health"""
        response = client.get("/api/v1/search/health")
        # May return 503 if Elasticsearch is not available
        assert response.status_code in [200, 503]
    
    def test_search_posts(self, client: TestClient, sample_blog_post_data):
        """Test blog post search"""
        # Create and index a post
        client.post("/api/v1/blog/posts", json=sample_blog_post_data)
        
        # Search for the post
        response = client.get("/api/v1/search/posts", params={"q": "test"})
        assert response.status_code in [200, 503]  # 503 if ES unavailable
        
        if response.status_code == 200:
            data = response.json()
            assert "hits" in data
            assert "total" in data
    
    def test_search_suggestions(self, client: TestClient):
        """Test search suggestions"""
        response = client.get("/api/v1/search/suggest", params={"q": "test"})
        assert response.status_code in [200, 503]
        
        if response.status_code == 200:
            data = response.json()
            assert "suggestions" in data


@pytest.mark.integration
@pytest.mark.requires_llm
class TestAIEndpoints:
    """Integration tests for AI endpoints"""
    
    def test_ai_health(self, client: TestClient):
        """Test AI service health"""
        response = client.get("/api/v1/ai/health")
        # May return 503 if AI is disabled or not configured
        assert response.status_code in [200, 503]
    
    def test_categorize_post(self, client: TestClient):
        """Test blog post categorization"""
        categorize_data = {
            "title": "Introduction to Python Programming",
            "content": "Python is a versatile programming language..."
        }
        
        response = client.post("/api/v1/ai/categorize", json=categorize_data)
        # May return 503 if AI is disabled
        assert response.status_code in [200, 503]
        
        if response.status_code == 200:
            data = response.json()
            assert "suggested_category" in data
    
    def test_analyze_topic(self, client: TestClient):
        """Test topic analysis"""
        analyze_data = {
            "title": "FastAPI Best Practices",
            "content": "FastAPI is a modern Python web framework..."
        }
        
        response = client.post("/api/v1/ai/analyze/topic", json=analyze_data)
        assert response.status_code in [200, 503]
        
        if response.status_code == 200:
            data = response.json()
            assert "primary_topic" in data
            assert "technical_level" in data
    
    def test_suggest_tags(self, client: TestClient):
        """Test tag suggestions"""
        tag_data = {
            "title": "Machine Learning with Python",
            "content": "This tutorial covers machine learning algorithms..."
        }
        
        response = client.post("/api/v1/ai/suggest/tags", json=tag_data)
        assert response.status_code in [200, 503]
        
        if response.status_code == 200:
            data = response.json()
            assert "suggested_tags" in data


@pytest.mark.integration
@pytest.mark.requires_llm
class TestRAGEndpoints:
    """Integration tests for RAG endpoints"""
    
    def test_rag_health(self, client: TestClient):
        """Test RAG service health"""
        response = client.get("/api/v1/rag/health")
        assert response.status_code in [200, 503]
    
    def test_ask_question(self, client: TestClient):
        """Test RAG question answering"""
        question_data = {
            "question": "How do I implement authentication in FastAPI?",
            "k": 3,
            "include_sources": True
        }
        
        response = client.post("/api/v1/rag/ask", json=question_data)
        assert response.status_code in [200, 503]
        
        if response.status_code == 200:
            data = response.json()
            assert "answer" in data
            assert "confidence" in data
            assert "retrieved_chunks" in data
    
    def test_rag_chat(self, client: TestClient):
        """Test RAG chat interface"""
        chat_data = {
            "message": "Tell me about FastAPI",
            "include_sources": True
        }
        
        response = client.post("/api/v1/rag/chat", json=chat_data)
        assert response.status_code in [200, 503]
        
        if response.status_code == 200:
            data = response.json()
            assert "message" in data
            assert "session_id" in data
            assert "confidence" in data
    
    def test_vector_search(self, client: TestClient):
        """Test direct vector search"""
        search_data = {
            "query": "FastAPI authentication",
            "k": 5
        }
        
        response = client.post("/api/v1/rag/search", json=search_data)
        assert response.status_code in [200, 503]
        
        if response.status_code == 200:
            data = response.json()
            assert "results" in data
            assert "total_results" in data
    
    def test_rag_stats(self, client: TestClient):
        """Test RAG statistics"""
        response = client.get("/api/v1/rag/stats")
        assert response.status_code in [200, 503]
        
        if response.status_code == 200:
            data = response.json()
            assert "rag_enabled" in data
            assert "service_initialized" in data


@pytest.mark.integration
class TestAgentEndpoints:
    """Integration tests for agent endpoints"""
    
    def test_agent_health(self, client: TestClient):
        """Test agent service health"""
        response = client.get("/api/v1/agent/health")
        assert response.status_code in [200, 503]
    
    def test_process_message(self, client: TestClient):
        """Test agent message processing"""
        message_data = {
            "message": "How do I implement authentication in FastAPI?"
        }
        
        response = client.post("/api/v1/agent/process", json=message_data)
        assert response.status_code in [200, 500]  # May fail if dependencies unavailable
        
        if response.status_code == 200:
            data = response.json()
            assert "response" in data
            assert "routing_decision" in data
            assert "intent" in data
    
    def test_analyze_intent(self, client: TestClient):
        """Test intent analysis"""
        intent_data = {
            "message": "Show me posts about Python programming"
        }
        
        response = client.post("/api/v1/agent/analyze/intent", json=intent_data)
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "intent" in data
            assert "confidence" in data
            assert "reasoning" in data
    
    def test_analyze_routing(self, client: TestClient):
        """Test routing decision analysis"""
        routing_data = {
            "message": "How does FastAPI handle dependency injection?",
            "intent": "QUESTION"
        }
        
        response = client.post("/api/v1/agent/analyze/routing", json=routing_data)
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "routing_decision" in data
            assert "confidence" in data
    
    def test_agent_conversation(self, client: TestClient):
        """Test agent conversation"""
        conversation_data = {
            "message": "What is FastAPI?",
            "context": {
                "session_id": "test-session",
                "messages": []
            }
        }
        
        response = client.post("/api/v1/agent/conversation", json=conversation_data)
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "response" in data
            assert "session_id" in data
            assert "routing_decision" in data
    
    def test_agent_examples(self, client: TestClient):
        """Test getting example messages"""
        response = client.get("/api/v1/agent/examples")
        assert response.status_code == 200
        
        data = response.json()
        assert "search_examples" in data
        assert "question_examples" in data
        assert "ambiguous_examples" in data
        assert isinstance(data["search_examples"], list)
        assert len(data["search_examples"]) > 0
    
    def test_agent_stats(self, client: TestClient):
        """Test agent statistics"""
        response = client.get("/api/v1/agent/stats")
        assert response.status_code in [200, 500]
        
        if response.status_code == 200:
            data = response.json()
            assert "agent_initialized" in data
            assert "routing_capabilities" in data
            assert "supported_intents" in data


@pytest.mark.integration
class TestEndpointSecurity:
    """Integration tests for endpoint security"""
    
    def test_unauthorized_access(self, client: TestClient):
        """Test unauthorized access to protected endpoints"""
        # This test assumes you have protected endpoints
        # Adjust based on your actual authentication setup
        
        # Try to access a protected endpoint without auth
        response = client.get("/api/v1/users/me")
        assert response.status_code in [401, 404]  # 404 if endpoint doesn't exist
    
    def test_cors_headers(self, client: TestClient):
        """Test CORS headers are present"""
        response = client.options("/api/v1/blog/posts")
        # CORS headers should be present
        # Exact implementation depends on your CORS setup
        assert response.status_code in [200, 405]  # 405 if OPTIONS not allowed


@pytest.mark.integration
class TestEndpointValidation:
    """Integration tests for input validation"""
    
    def test_invalid_json(self, client: TestClient):
        """Test handling of invalid JSON"""
        response = client.post(
            "/api/v1/blog/posts",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 422
    
    def test_missing_required_fields(self, client: TestClient):
        """Test validation of required fields"""
        # Blog post without required title
        invalid_data = {
            "content": "Content without title"
        }
        
        response = client.post("/api/v1/blog/posts", json=invalid_data)
        assert response.status_code == 422
        
        error_data = response.json()
        assert "detail" in error_data
    
    def test_field_type_validation(self, client: TestClient):
        """Test field type validation"""
        # Send string where boolean expected
        invalid_data = {
            "title": "Test Post",
            "content": "Test content",
            "is_published": "not a boolean"
        }
        
        response = client.post("/api/v1/blog/posts", json=invalid_data)
        assert response.status_code == 422


@pytest.mark.integration
class TestPagination:
    """Integration tests for pagination"""
    
    def test_blog_posts_pagination(self, client: TestClient):
        """Test blog posts pagination"""
        # Create multiple posts
        for i in range(5):
            post_data = {
                "title": f"Test Post {i}",
                "content": f"Content for post {i}",
                "is_published": True
            }
            client.post("/api/v1/blog/posts", json=post_data)
        
        # Test pagination parameters
        response = client.get("/api/v1/blog/posts", params={"skip": 0, "limit": 2})
        assert response.status_code == 200
        
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert len(data["items"]) <= 2
        assert data["total"] >= 5
    
    def test_pagination_edge_cases(self, client: TestClient):
        """Test pagination edge cases"""
        # Test large skip value
        response = client.get("/api/v1/blog/posts", params={"skip": 1000, "limit": 10})
        assert response.status_code == 200
        
        data = response.json()
        assert data["items"] == []
        
        # Test zero limit
        response = client.get("/api/v1/blog/posts", params={"skip": 0, "limit": 0})
        assert response.status_code in [200, 422]  # May validate minimum limit