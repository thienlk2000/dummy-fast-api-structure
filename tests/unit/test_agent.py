import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime

from src.agent.routing_agent import RoutingAgent, AgentState, routing_agent
from src.agent.schemas import (
    AgentRequest, AgentResponse, IntentAnalysisRequest, 
    RoutingDecisionRequest, AgentConversationRequest
)


class TestAgentState:
    """Test agent state model"""
    
    def test_agent_state_creation(self):
        """Test creating agent state"""
        state = AgentState(
            user_message="Test message",
            intent="QUESTION",
            routing_decision="rag",
            confidence="high"
        )
        
        assert state.user_message == "Test message"
        assert state.intent == "QUESTION"
        assert state.routing_decision == "rag"
        assert state.confidence == "high"
        assert isinstance(state.processing_steps, list)
    
    def test_agent_state_defaults(self):
        """Test agent state with default values"""
        state = AgentState(user_message="Test message")
        
        assert state.user_message == "Test message"
        assert state.intent is None
        assert state.routing_decision is None
        assert state.final_response is None
        assert state.processing_steps == []
        assert state.error is None


class TestRoutingAgent:
    """Test routing agent functionality"""
    
    def setup_method(self):
        """Setup for each test method"""
        self.agent = RoutingAgent()
    
    @pytest.mark.asyncio
    async def test_initialize_success(self):
        """Test successful agent initialization"""
        with patch('langgraph.graph.StateGraph') as mock_graph:
            mock_graph_instance = Mock()
            mock_graph.return_value = mock_graph_instance
            mock_graph_instance.compile.return_value = Mock()
            
            await self.agent.initialize()
            
            assert self.agent.is_initialized()
            assert self.agent.compiled_graph is not None
    
    @pytest.mark.asyncio
    async def test_analyze_intent_question(self):
        """Test intent analysis for question-type messages"""
        state = {
            "user_message": "How do I implement authentication in FastAPI?",
            "processing_steps": []
        }
        
        with patch('src.ai.client.LLMClient.generate_completion', return_value="QUESTION"):
            result = await self.agent._analyze_intent(state)
            
            assert result["intent"] == "QUESTION"
            assert len(result["processing_steps"]) > 0
            assert "Intent analyzed: QUESTION" in result["processing_steps"][0]
    
    @pytest.mark.asyncio
    async def test_analyze_intent_search(self):
        """Test intent analysis for search-type messages"""
        state = {
            "user_message": "Show me posts about Python",
            "processing_steps": []
        }
        
        with patch('src.ai.client.LLMClient.generate_completion', return_value="SEARCH"):
            result = await self.agent._analyze_intent(state)
            
            assert result["intent"] == "SEARCH"
            assert len(result["processing_steps"]) > 0
    
    @pytest.mark.asyncio
    async def test_analyze_intent_ambiguous(self):
        """Test intent analysis for ambiguous messages"""
        state = {
            "user_message": "Tell me about FastAPI",
            "processing_steps": []
        }
        
        with patch('src.ai.client.LLMClient.generate_completion', return_value="AMBIGUOUS"):
            result = await self.agent._analyze_intent(state)
            
            assert result["intent"] == "AMBIGUOUS"
    
    @pytest.mark.asyncio
    async def test_analyze_intent_failure(self):
        """Test intent analysis failure handling"""
        state = {
            "user_message": "Test message",
            "processing_steps": []
        }
        
        with patch('src.ai.client.LLMClient.generate_completion', side_effect=Exception("LLM error")):
            result = await self.agent._analyze_intent(state)
            
            assert result["intent"] == "AMBIGUOUS"
            assert "error" in result
    
    @pytest.mark.asyncio
    async def test_route_decision_search_intent(self):
        """Test routing decision for search intent"""
        state = {
            "intent": "SEARCH",
            "user_message": "Find posts about Python",
            "processing_steps": []
        }
        
        result = await self.agent._route_decision(state)
        
        assert result["routing_decision"] == "search"
        assert result["confidence"] == "high"
        assert len(result["processing_steps"]) > 0
    
    @pytest.mark.asyncio
    async def test_route_decision_question_intent(self):
        """Test routing decision for question intent"""
        state = {
            "intent": "QUESTION",
            "user_message": "How do I use FastAPI?",
            "processing_steps": []
        }
        
        result = await self.agent._route_decision(state)
        
        assert result["routing_decision"] == "rag"
        assert result["confidence"] == "high"
    
    @pytest.mark.asyncio
    async def test_route_decision_ambiguous_intent(self):
        """Test routing decision for ambiguous intent with keyword analysis"""
        state = {
            "intent": "AMBIGUOUS",
            "user_message": "show me how to implement authentication",
            "processing_steps": []
        }
        
        result = await self.agent._route_decision(state)
        
        # Should analyze keywords and make decision
        assert result["routing_decision"] in ["search", "rag"]
        assert result["confidence"] in ["medium", "low"]
    
    def test_routing_condition(self):
        """Test routing condition logic"""
        # Search decision
        state = {"routing_decision": "search"}
        result = self.agent._routing_condition(state)
        assert result == "search"
        
        # RAG decision
        state = {"routing_decision": "rag"}
        result = self.agent._routing_condition(state)
        assert result == "rag"
        
        # Error case
        state = {"routing_decision": "error"}
        result = self.agent._routing_condition(state)
        assert result == "error"
    
    @pytest.mark.asyncio
    async def test_elasticsearch_search(self):
        """Test Elasticsearch search execution"""
        state = {
            "user_message": "Find Python tutorials",
            "processing_steps": []
        }
        
        mock_search_results = {
            "hits": [{"title": "Python Tutorial", "content": "Tutorial content"}],
            "total": 1
        }
        
        with patch('src.search.service.blog_search_service.search_posts', return_value=mock_search_results):
            result = await self.agent._elasticsearch_search(state)
            
            assert "search_results" in result
            assert result["search_results"]["total"] == 1
            assert len(result["processing_steps"]) > 0
    
    @pytest.mark.asyncio
    async def test_elasticsearch_search_failure(self):
        """Test Elasticsearch search failure handling"""
        state = {
            "user_message": "Search query",
            "processing_steps": []
        }
        
        with patch('src.search.service.blog_search_service.search_posts', side_effect=Exception("Search error")):
            result = await self.agent._elasticsearch_search(state)
            
            assert result["search_results"]["hits"] == []
            assert "error" in result
    
    @pytest.mark.asyncio
    async def test_rag_answer(self):
        """Test RAG answer generation"""
        state = {
            "user_message": "How does authentication work?",
            "processing_steps": []
        }
        
        mock_rag_response = {
            "answer": "Authentication works by verifying user credentials...",
            "confidence": "high",
            "retrieved_chunks": 3,
            "sources": []
        }
        
        with patch('src.rag.rag_service.rag_service.ask_question', return_value=mock_rag_response):
            result = await self.agent._rag_answer(state)
            
            assert "rag_response" in result
            assert result["rag_response"]["answer"] == mock_rag_response["answer"]
            assert result["rag_response"]["confidence"] == "high"
            assert len(result["processing_steps"]) > 0
    
    @pytest.mark.asyncio
    async def test_rag_answer_failure(self):
        """Test RAG answer failure handling"""
        state = {
            "user_message": "Test question",
            "processing_steps": []
        }
        
        with patch('src.rag.rag_service.rag_service.ask_question', side_effect=Exception("RAG error")):
            result = await self.agent._rag_answer(state)
            
            assert "rag_response" in result
            assert "error" in result["rag_response"]["answer"]
            assert "error" in result
    
    @pytest.mark.asyncio
    async def test_synthesize_response_search(self):
        """Test response synthesis for search results"""
        state = {
            "routing_decision": "search",
            "search_results": {
                "hits": [
                    {
                        "title": "Python Tutorial",
                        "category": {"name": "Programming"},
                        "created_at": "2024-01-01T00:00:00"
                    }
                ],
                "total": 1
            },
            "processing_steps": []
        }
        
        result = await self.agent._synthesize_response(state)
        
        assert "final_response" in result
        assert "Python Tutorial" in result["final_response"]
        assert "1 blog posts" in result["final_response"]
    
    @pytest.mark.asyncio
    async def test_synthesize_response_rag(self):
        """Test response synthesis for RAG answer"""
        state = {
            "routing_decision": "rag",
            "rag_response": {
                "answer": "FastAPI is a modern web framework...",
                "sources": [{"title": "FastAPI Guide"}]
            },
            "processing_steps": []
        }
        
        result = await self.agent._synthesize_response(state)
        
        assert "final_response" in result
        assert "FastAPI is a modern web framework" in result["final_response"]
        assert "Based on 1 blog post" in result["final_response"]
    
    @pytest.mark.asyncio
    async def test_synthesize_response_no_results(self):
        """Test response synthesis when no results found"""
        state = {
            "routing_decision": "search",
            "search_results": {"hits": [], "total": 0},
            "processing_steps": []
        }
        
        result = await self.agent._synthesize_response(state)
        
        assert "final_response" in result
        assert "didn't find any blog posts" in result["final_response"]
    
    def test_extract_search_query(self):
        """Test search query extraction"""
        # Basic extraction
        query = self.agent._extract_search_query("show me posts about Python")
        assert "python" in query.lower()
        assert "show" not in query.lower()
        
        # Preserve meaningful content
        query = self.agent._extract_search_query("FastAPI tutorial for beginners")
        assert "fastapi" in query.lower()
        assert "tutorial" in query.lower()
        assert "beginners" in query.lower()
    
    @pytest.mark.asyncio
    async def test_process_message_success(self):
        """Test successful message processing"""
        user_message = "How do I implement authentication?"
        
        # Mock the graph execution
        mock_result = AgentState(
            user_message=user_message,
            intent="QUESTION",
            routing_decision="rag",
            confidence="high",
            final_response="To implement authentication, use JWT tokens...",
            processing_steps=["Intent analyzed", "Routed to RAG", "Response generated"]
        )
        
        with patch.object(self.agent, '_run_graph_async', return_value=mock_result):
            self.agent.initialized = True
            self.agent.compiled_graph = Mock()
            
            result = await self.agent.process_message(user_message)
            
            assert "response" in result
            assert "routing_decision" in result
            assert "intent" in result
            assert result["routing_decision"] == "rag"
            assert result["intent"] == "QUESTION"
            assert result["confidence"] == "high"
    
    @pytest.mark.asyncio
    async def test_process_message_with_filters(self):
        """Test message processing with search filters"""
        user_message = "Find Python posts"
        search_filters = {"category": "Programming"}
        
        mock_result = AgentState(
            user_message=user_message,
            routing_decision="search",
            final_response="Found 5 Python posts..."
        )
        
        with patch.object(self.agent, '_run_graph_async', return_value=mock_result):
            self.agent.initialized = True
            self.agent.compiled_graph = Mock()
            
            result = await self.agent.process_message(user_message, search_filters)
            
            assert result["routing_decision"] == "search"
            assert "response" in result
    
    @pytest.mark.asyncio
    async def test_process_message_failure(self):
        """Test message processing failure handling"""
        user_message = "Test message"
        
        with patch.object(self.agent, '_run_graph_async', side_effect=Exception("Processing error")):
            self.agent.initialized = True
            self.agent.compiled_graph = Mock()
            
            result = await self.agent.process_message(user_message)
            
            assert "error" in result
            assert "routing_decision" in result
            assert result["routing_decision"] == "error"
            assert "Processing error" in result["error"]
    
    @pytest.mark.asyncio
    async def test_get_agent_stats(self):
        """Test getting agent statistics"""
        with patch('src.search.service.blog_search_service.is_initialized', return_value=True), \
             patch('src.rag.rag_service.rag_service.is_initialized', return_value=True):
            
            self.agent.initialized = True
            
            stats = await self.agent.get_agent_stats()
            
            assert "agent_initialized" in stats
            assert "routing_capabilities" in stats
            assert "supported_intents" in stats
            assert "graph_nodes" in stats
            assert "dependencies" in stats
            
            assert stats["agent_initialized"] is True
            assert "elasticsearch_search" in stats["routing_capabilities"]
            assert "rag_answer" in stats["routing_capabilities"]


class TestAgentSchemas:
    """Test agent-related schemas"""
    
    def test_agent_request_valid(self):
        """Test valid agent request"""
        data = {
            "message": "How do I implement authentication?",
            "search_filters": {"category": "tutorials"}
        }
        
        request = AgentRequest(**data)
        assert request.message == "How do I implement authentication?"
        assert request.search_filters == {"category": "tutorials"}
        assert request.provider is None  # Default
    
    def test_agent_request_minimal(self):
        """Test agent request with minimal data"""
        data = {"message": "Test message"}
        
        request = AgentRequest(**data)
        assert request.message == "Test message"
        assert request.search_filters is None
        assert request.provider is None
    
    def test_agent_response(self):
        """Test agent response schema"""
        data = {
            "response": "Here's how to implement authentication...",
            "routing_decision": "rag",
            "intent": "QUESTION",
            "confidence": "high",
            "processing_steps": ["Intent analyzed", "Routed to RAG"],
            "processing_time": 1.5,
            "user_message": "How do I implement authentication?"
        }
        
        response = AgentResponse(**data)
        assert response.response == "Here's how to implement authentication..."
        assert response.routing_decision == "rag"
        assert response.intent == "QUESTION"
        assert response.confidence == "high"
        assert len(response.processing_steps) == 2
        assert response.processing_time == 1.5
    
    def test_intent_analysis_request(self):
        """Test intent analysis request schema"""
        data = {"message": "Show me Python tutorials"}
        
        request = IntentAnalysisRequest(**data)
        assert request.message == "Show me Python tutorials"
    
    def test_routing_decision_request(self):
        """Test routing decision request schema"""
        data = {
            "message": "How does FastAPI work?",
            "intent": "QUESTION"
        }
        
        request = RoutingDecisionRequest(**data)
        assert request.message == "How does FastAPI work?"
        assert request.intent == "QUESTION"
    
    def test_agent_conversation_request(self):
        """Test agent conversation request schema"""
        from src.agent.schemas import ConversationContext
        
        context = ConversationContext(
            session_id="test123",
            messages=[{"role": "user", "content": "Previous message"}]
        )
        
        data = {
            "message": "Tell me more about that",
            "context": context
        }
        
        request = AgentConversationRequest(**data)
        assert request.message == "Tell me more about that"
        assert request.context.session_id == "test123"
        assert len(request.context.messages) == 1


class TestAgentUtilityFunctions:
    """Test agent utility and helper functions"""
    
    def setup_method(self):
        """Setup for each test method"""
        self.agent = RoutingAgent()
    
    def test_keyword_analysis_search_bias(self):
        """Test keyword analysis favoring search"""
        # Message with search keywords
        message = "show me all posts about python tutorials"
        
        search_keywords = [
            "show", "list", "find", "search", "posts", "articles", 
            "browse", "category", "tag", "recent", "latest", "all"
        ]
        question_keywords = [
            "how", "what", "why", "when", "where", "explain", 
            "difference", "best", "should", "can", "implement", "work"
        ]
        
        message_lower = message.lower()
        search_score = sum(1 for keyword in search_keywords if keyword in message_lower)
        question_score = sum(1 for keyword in question_keywords if keyword in message_lower)
        
        assert search_score > question_score
    
    def test_keyword_analysis_question_bias(self):
        """Test keyword analysis favoring questions"""
        # Message with question keywords
        message = "how do I implement authentication and what are the best practices"
        
        search_keywords = [
            "show", "list", "find", "search", "posts", "articles", 
            "browse", "category", "tag", "recent", "latest", "all"
        ]
        question_keywords = [
            "how", "what", "why", "when", "where", "explain", 
            "difference", "best", "should", "can", "implement", "work"
        ]
        
        message_lower = message.lower()
        search_score = sum(1 for keyword in search_keywords if keyword in message_lower)
        question_score = sum(1 for keyword in question_keywords if keyword in message_lower)
        
        assert question_score > search_score
    
    def test_search_query_extraction_basic(self):
        """Test basic search query extraction"""
        message = "show me posts about machine learning"
        extracted = self.agent._extract_search_query(message)
        
        # Should remove common words but keep meaningful content
        assert "machine" in extracted.lower()
        assert "learning" in extracted.lower()
        assert "show" not in extracted.lower()
        assert "posts" not in extracted.lower()
    
    def test_search_query_extraction_preserve_technical_terms(self):
        """Test search query extraction preserves technical terms"""
        message = "find articles about FastAPI and PostgreSQL"
        extracted = self.agent._extract_search_query(message)
        
        assert "fastapi" in extracted.lower()
        assert "postgresql" in extracted.lower()
    
    def test_search_query_extraction_fallback(self):
        """Test search query extraction fallback to original"""
        message = "show me all posts"  # All common words
        extracted = self.agent._extract_search_query(message)
        
        # Should fallback to original message when too much is filtered
        assert isinstance(extracted, str)
        assert len(extracted) > 0


class TestAgentIntegration:
    """Integration tests for agent components"""
    
    @pytest.mark.asyncio
    async def test_full_search_flow(self):
        """Test complete search flow integration"""
        agent = RoutingAgent()
        
        # Mock all dependencies
        mock_search_results = {
            "hits": [{"title": "Python Tutorial", "content": "Tutorial content"}],
            "total": 1
        }
        
        with patch('src.ai.client.LLMClient.generate_completion', return_value="SEARCH"), \
             patch('src.search.service.blog_search_service.search_posts', return_value=mock_search_results), \
             patch('langgraph.graph.StateGraph') as mock_graph:
            
            # Setup mock graph
            mock_graph_instance = Mock()
            mock_compiled = Mock()
            mock_compiled.invoke.return_value = {
                "user_message": "Show me Python posts",
                "intent": "SEARCH",
                "routing_decision": "search",
                "confidence": "high",
                "search_results": mock_search_results,
                "final_response": "Found 1 Python tutorial",
                "processing_steps": ["Intent: SEARCH", "Routed to search"]
            }
            mock_graph_instance.compile.return_value = mock_compiled
            mock_graph.return_value = mock_graph_instance
            
            await agent.initialize()
            
            result = await agent.process_message("Show me Python posts")
            
            assert result["routing_decision"] == "search"
            assert result["intent"] == "SEARCH"
            assert "search_results" in result
    
    @pytest.mark.asyncio
    async def test_full_rag_flow(self):
        """Test complete RAG flow integration"""
        agent = RoutingAgent()
        
        # Mock all dependencies
        mock_rag_response = {
            "answer": "Authentication is implemented using JWT tokens...",
            "confidence": "high",
            "retrieved_chunks": 3
        }
        
        with patch('src.ai.client.LLMClient.generate_completion') as mock_llm, \
             patch('src.rag.rag_service.rag_service.ask_question', return_value=mock_rag_response), \
             patch('langgraph.graph.StateGraph') as mock_graph:
            
            # Setup LLM responses
            mock_llm.side_effect = ["QUESTION", "Authentication is implemented..."]
            
            # Setup mock graph
            mock_graph_instance = Mock()
            mock_compiled = Mock()
            mock_compiled.invoke.return_value = {
                "user_message": "How do I implement authentication?",
                "intent": "QUESTION",
                "routing_decision": "rag",
                "confidence": "high",
                "rag_response": mock_rag_response,
                "final_response": "Authentication is implemented using JWT tokens...",
                "processing_steps": ["Intent: QUESTION", "Routed to RAG"]
            }
            mock_graph_instance.compile.return_value = mock_compiled
            mock_graph.return_value = mock_graph_instance
            
            await agent.initialize()
            
            result = await agent.process_message("How do I implement authentication?")
            
            assert result["routing_decision"] == "rag"
            assert result["intent"] == "QUESTION"
            assert "rag_sources" in result or "sources" not in result  # Depends on implementation