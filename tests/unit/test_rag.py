#!/usr/bin/env python3
"""
Unit tests for RAG (Retrieval Augmented Generation) module
Tests embedding service, vector store, and RAG functionality
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime
import numpy as np
from typing import List, Dict, Any

from src.rag.embedding_service import EmbeddingService
from src.rag.vector_store import VectorStore
from src.rag.rag_service import RAGService
from src.rag.ingestion_service import IngestionService
from src.rag.schemas import (
    DocumentChunk, EmbeddingRequest, EmbeddingResponse,
    SearchRequest, SearchResponse, SearchResult,
    RAGRequest, RAGResponse, IngestionRequest, IngestionResponse
)


class TestEmbeddingService:
    """Test embedding service functionality"""
    
    @pytest.fixture
    def mock_sentence_transformer(self):
        """Mock SentenceTransformer model"""
        mock_model = Mock()
        mock_model.encode.return_value = np.array([[0.1, 0.2, 0.3, 0.4, 0.5]])
        return mock_model
    
    @pytest.fixture
    def embedding_service(self, mock_sentence_transformer):
        """Create EmbeddingService with mocked model"""
        with patch('sentence_transformers.SentenceTransformer', return_value=mock_sentence_transformer):
            service = EmbeddingService(model_name="test-model")
            return service
    
    def test_init(self, embedding_service):
        """Test embedding service initialization"""
        assert embedding_service.model_name == "test-model"
        assert embedding_service.embedding_dimension == 384
    
    def test_encode_text(self, embedding_service, mock_sentence_transformer):
        """Test text encoding"""
        text = "This is a test document"
        
        embeddings = embedding_service.encode_text([text])
        
        assert isinstance(embeddings, np.ndarray)
        assert embeddings.shape == (1, 5)  # 1 text, 5 dimensions from mock
        mock_sentence_transformer.encode.assert_called_once_with([text])
    
    def test_encode_multiple_texts(self, embedding_service, mock_sentence_transformer):
        """Test encoding multiple texts"""
        texts = ["First document", "Second document", "Third document"]
        mock_sentence_transformer.encode.return_value = np.array([
            [0.1, 0.2, 0.3, 0.4, 0.5],
            [0.2, 0.3, 0.4, 0.5, 0.6],
            [0.3, 0.4, 0.5, 0.6, 0.7]
        ])
        
        embeddings = embedding_service.encode_text(texts)
        
        assert embeddings.shape == (3, 5)
        mock_sentence_transformer.encode.assert_called_once_with(texts)
    
    def test_chunk_text_basic(self, embedding_service):
        """Test basic text chunking"""
        text = "This is a long text that needs to be chunked into smaller pieces for better processing."
        
        chunks = embedding_service.chunk_text(text, chunk_size=20, overlap=5)
        
        assert len(chunks) > 1
        assert all(len(chunk) <= 20 for chunk in chunks)
    
    def test_chunk_text_with_overlap(self, embedding_service):
        """Test text chunking with overlap"""
        text = "Word1 Word2 Word3 Word4 Word5 Word6 Word7 Word8 Word9 Word10"
        
        chunks = embedding_service.chunk_text(text, chunk_size=25, overlap=10)
        
        assert len(chunks) > 1
        # Check that chunks have overlap
        if len(chunks) >= 2:
            # Some content should overlap between consecutive chunks
            chunk1_end = chunks[0][-10:]  # Last 10 chars of first chunk
            chunk2_start = chunks[1][:10]  # First 10 chars of second chunk
            # There should be some common words or characters
            assert len(set(chunk1_end.split()) & set(chunk2_start.split())) > 0
    
    def test_similarity_calculation(self, embedding_service):
        """Test similarity calculation between embeddings"""
        embedding1 = np.array([1.0, 0.0, 0.0])
        embedding2 = np.array([0.0, 1.0, 0.0])
        embedding3 = np.array([1.0, 0.0, 0.0])  # Same as embedding1
        
        # Cosine similarity between orthogonal vectors should be 0
        sim1 = embedding_service.calculate_similarity(embedding1, embedding2)
        assert abs(sim1) < 1e-10
        
        # Cosine similarity between identical vectors should be 1
        sim2 = embedding_service.calculate_similarity(embedding1, embedding3)
        assert abs(sim2 - 1.0) < 1e-10
    
    def test_process_document(self, embedding_service, mock_sentence_transformer):
        """Test processing a complete document"""
        document = {
            "id": "1",
            "title": "Test Document",
            "content": "This is a test document with enough content to be chunked into multiple pieces for testing."
        }
        
        mock_sentence_transformer.encode.return_value = np.array([
            [0.1, 0.2, 0.3, 0.4, 0.5],
            [0.2, 0.3, 0.4, 0.5, 0.6]
        ])
        
        processed = embedding_service.process_document(document, chunk_size=30)
        
        assert len(processed) >= 1  # Should have at least one chunk
        assert all("embedding" in chunk for chunk in processed)
        assert all("chunk_id" in chunk for chunk in processed)
        assert all("document_id" in chunk for chunk in processed)


class TestVectorStore:
    """Test vector store functionality"""
    
    @pytest.fixture
    def mock_chroma_client(self):
        """Mock ChromaDB client"""
        mock_client = Mock()
        mock_collection = Mock()
        
        mock_client.get_or_create_collection.return_value = mock_collection
        mock_client.list_collections.return_value = []
        mock_client.delete_collection = Mock()
        
        mock_collection.add = Mock()
        mock_collection.query.return_value = {
            "ids": [["doc1_chunk1", "doc2_chunk1"]],
            "documents": [["First chunk content", "Second chunk content"]],
            "metadatas": [[
                {"document_id": "doc1", "chunk_index": 0},
                {"document_id": "doc2", "chunk_index": 0}
            ]],
            "distances": [[0.1, 0.3]]
        }
        mock_collection.get.return_value = {
            "ids": ["doc1_chunk1"],
            "documents": ["Test content"],
            "metadatas": [{"document_id": "doc1"}]
        }
        mock_collection.update = Mock()
        mock_collection.delete = Mock()
        mock_collection.count.return_value = 10
        
        return mock_client
    
    @pytest.fixture
    def vector_store(self, mock_chroma_client):
        """Create VectorStore with mocked ChromaDB client"""
        with patch('chromadb.Client', return_value=mock_chroma_client):
            store = VectorStore(collection_name="test_collection")
            store.client = mock_chroma_client
            store.collection = mock_chroma_client.get_or_create_collection.return_value
            return store
    
    def test_init(self, vector_store):
        """Test vector store initialization"""
        assert vector_store.collection_name == "test_collection"
    
    def test_add_documents(self, vector_store):
        """Test adding documents to vector store"""
        documents = [
            DocumentChunk(
                chunk_id="doc1_chunk1",
                document_id="doc1",
                content="First chunk content",
                chunk_index=0,
                embedding=[0.1, 0.2, 0.3],
                metadata={"title": "Document 1"}
            ),
            DocumentChunk(
                chunk_id="doc1_chunk2", 
                document_id="doc1",
                content="Second chunk content",
                chunk_index=1,
                embedding=[0.2, 0.3, 0.4],
                metadata={"title": "Document 1"}
            )
        ]
        
        vector_store.add_documents(documents)
        
        vector_store.collection.add.assert_called_once()
        call_args = vector_store.collection.add.call_args[1]
        assert len(call_args["ids"]) == 2
        assert len(call_args["documents"]) == 2
        assert len(call_args["embeddings"]) == 2
        assert len(call_args["metadatas"]) == 2
    
    def test_similarity_search(self, vector_store):
        """Test similarity search"""
        query_embedding = [0.1, 0.2, 0.3]
        
        results = vector_store.similarity_search(
            query_embedding=query_embedding,
            top_k=2,
            filter_dict={"document_id": "doc1"}
        )
        
        assert len(results) == 2
        assert all(isinstance(result, SearchResult) for result in results)
        assert results[0].score >= results[1].score  # Should be sorted by score
        vector_store.collection.query.assert_called_once()
    
    def test_get_document_chunks(self, vector_store):
        """Test getting document chunks"""
        chunks = vector_store.get_document_chunks("doc1")
        
        assert len(chunks) == 1
        assert chunks[0].chunk_id == "doc1_chunk1"
        vector_store.collection.get.assert_called_once()
    
    def test_delete_document(self, vector_store):
        """Test deleting document"""
        vector_store.delete_document("doc1")
        
        vector_store.collection.delete.assert_called_once()
        # Check that it was called with document_id filter
        call_args = vector_store.collection.delete.call_args[1]
        assert "where" in call_args
        assert call_args["where"]["document_id"] == "doc1"
    
    def test_update_document_chunk(self, vector_store):
        """Test updating document chunk"""
        updated_chunk = DocumentChunk(
            chunk_id="doc1_chunk1",
            document_id="doc1", 
            content="Updated content",
            chunk_index=0,
            embedding=[0.5, 0.6, 0.7],
            metadata={"title": "Updated Document"}
        )
        
        vector_store.update_document_chunk(updated_chunk)
        
        vector_store.collection.update.assert_called_once()
    
    def test_collection_stats(self, vector_store):
        """Test getting collection statistics"""
        stats = vector_store.get_collection_stats()
        
        assert "total_documents" in stats
        assert stats["total_documents"] == 10
        vector_store.collection.count.assert_called_once()


class TestRAGService:
    """Test RAG service functionality"""
    
    @pytest.fixture
    def mock_embedding_service(self):
        """Mock embedding service"""
        mock_service = Mock(spec=EmbeddingService)
        mock_service.encode_text.return_value = np.array([[0.1, 0.2, 0.3]])
        return mock_service
    
    @pytest.fixture
    def mock_vector_store(self):
        """Mock vector store"""
        mock_store = Mock(spec=VectorStore)
        mock_store.similarity_search.return_value = [
            SearchResult(
                chunk_id="doc1_chunk1",
                document_id="doc1",
                content="This is relevant content about the query topic.",
                score=0.95,
                metadata={"title": "Relevant Document"}
            ),
            SearchResult(
                chunk_id="doc2_chunk1", 
                document_id="doc2",
                content="This is also relevant content with additional details.",
                score=0.85,
                metadata={"title": "Another Document"}
            )
        ]
        return mock_store
    
    @pytest.fixture
    def mock_llm_client(self):
        """Mock LLM client"""
        mock_client = Mock()
        mock_client.generate_response = AsyncMock()
        return mock_client
    
    @pytest.fixture
    def rag_service(self, mock_embedding_service, mock_vector_store, mock_llm_client):
        """Create RAG service with mocked dependencies"""
        return RAGService(
            embedding_service=mock_embedding_service,
            vector_store=mock_vector_store,
            llm_client=mock_llm_client
        )
    
    @pytest.mark.asyncio
    async def test_query_basic(self, rag_service, mock_embedding_service, mock_vector_store, mock_llm_client):
        """Test basic RAG query"""
        request = RAGRequest(
            query="What is machine learning?",
            top_k=2,
            include_sources=True
        )
        
        mock_llm_client.generate_response.return_value = "Machine learning is a subset of AI that enables computers to learn from data."
        
        response = await rag_service.query(request)
        
        assert isinstance(response, RAGResponse)
        assert "machine learning" in response.answer.lower()
        assert len(response.sources) == 2
        assert response.sources[0].score >= response.sources[1].score
        
        # Verify services were called correctly
        mock_embedding_service.encode_text.assert_called_once_with([request.query])
        mock_vector_store.similarity_search.assert_called_once()
        mock_llm_client.generate_response.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_query_with_context_filter(self, rag_service, mock_embedding_service, mock_vector_store, mock_llm_client):
        """Test RAG query with context filtering"""
        request = RAGRequest(
            query="Explain neural networks",
            top_k=3,
            filter_dict={"category": "deep-learning"},
            min_score=0.7
        )
        
        mock_llm_client.generate_response.return_value = "Neural networks are computational models inspired by biological neural networks."
        
        response = await rag_service.query(request)
        
        # Check that filter was passed to vector store
        call_args = mock_vector_store.similarity_search.call_args[1]
        assert call_args["filter_dict"] == {"category": "deep-learning"}
        assert call_args["top_k"] == 3
        
        assert "neural networks" in response.answer.lower()
    
    @pytest.mark.asyncio
    async def test_query_no_relevant_context(self, rag_service, mock_embedding_service, mock_vector_store, mock_llm_client):
        """Test RAG query when no relevant context is found"""
        request = RAGRequest(
            query="Very specific query with no matches",
            top_k=5,
            min_score=0.9  # High threshold
        )
        
        # Mock empty search results
        mock_vector_store.similarity_search.return_value = []
        mock_llm_client.generate_response.return_value = "I don't have enough relevant information to answer this question."
        
        response = await rag_service.query(request)
        
        assert len(response.sources) == 0
        assert "don't have enough" in response.answer.lower()
    
    @pytest.mark.asyncio
    async def test_conversation_context(self, rag_service, mock_llm_client):
        """Test RAG with conversation history"""
        conversation_history = [
            {"role": "user", "content": "What is AI?"},
            {"role": "assistant", "content": "AI is artificial intelligence..."},
            {"role": "user", "content": "Tell me more about machine learning"}
        ]
        
        request = RAGRequest(
            query="How does it relate to deep learning?",
            top_k=2,
            conversation_history=conversation_history
        )
        
        mock_llm_client.generate_response.return_value = "Deep learning is a subset of machine learning that uses neural networks."
        
        response = await rag_service.query(request)
        
        # Check that conversation history was included in the prompt
        call_args = mock_llm_client.generate_response.call_args[0]
        prompt = call_args[0]
        assert "machine learning" in prompt
        assert "deep learning" in response.answer.lower()
    
    def test_format_context(self, rag_service):
        """Test context formatting"""
        search_results = [
            SearchResult(
                chunk_id="1",
                document_id="doc1", 
                content="First piece of context",
                score=0.9,
                metadata={"title": "Document 1"}
            ),
            SearchResult(
                chunk_id="2",
                document_id="doc2",
                content="Second piece of context", 
                score=0.8,
                metadata={"title": "Document 2"}
            )
        ]
        
        formatted_context = rag_service._format_context(search_results)
        
        assert "First piece of context" in formatted_context
        assert "Second piece of context" in formatted_context
        assert "Document 1" in formatted_context
        assert "Document 2" in formatted_context
    
    def test_build_rag_prompt(self, rag_service):
        """Test RAG prompt building"""
        query = "What is machine learning?"
        context = "Machine learning is a method of data analysis..."
        conversation_history = [
            {"role": "user", "content": "Tell me about AI"},
            {"role": "assistant", "content": "AI is artificial intelligence"}
        ]
        
        prompt = rag_service._build_rag_prompt(query, context, conversation_history)
        
        assert query in prompt
        assert context in prompt
        assert "Tell me about AI" in prompt
        assert "AI is artificial intelligence" in prompt


class TestIngestionService:
    """Test data ingestion service"""
    
    @pytest.fixture
    def mock_embedding_service(self):
        """Mock embedding service"""
        mock_service = Mock(spec=EmbeddingService)
        mock_service.process_document.return_value = [
            {
                "chunk_id": "doc1_chunk1",
                "document_id": "doc1",
                "content": "First chunk",
                "chunk_index": 0,
                "embedding": [0.1, 0.2, 0.3],
                "metadata": {"title": "Test Doc"}
            }
        ]
        return mock_service
    
    @pytest.fixture
    def mock_vector_store(self):
        """Mock vector store"""
        mock_store = Mock(spec=VectorStore)
        mock_store.add_documents = Mock()
        mock_store.delete_document = Mock()
        return mock_store
    
    @pytest.fixture
    def ingestion_service(self, mock_embedding_service, mock_vector_store):
        """Create ingestion service with mocked dependencies"""
        return IngestionService(
            embedding_service=mock_embedding_service,
            vector_store=mock_vector_store
        )
    
    @pytest.mark.asyncio
    async def test_ingest_document(self, ingestion_service, mock_embedding_service, mock_vector_store):
        """Test document ingestion"""
        request = IngestionRequest(
            document_id="doc1",
            title="Test Document",
            content="This is a test document for ingestion.",
            metadata={"category": "test", "author": "Test Author"}
        )
        
        response = await ingestion_service.ingest_document(request)
        
        assert isinstance(response, IngestionResponse)
        assert response.document_id == "doc1"
        assert response.chunks_created == 1
        assert response.success is True
        
        # Verify services were called
        mock_embedding_service.process_document.assert_called_once()
        mock_vector_store.add_documents.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_update_document(self, ingestion_service, mock_vector_store):
        """Test document update"""
        request = IngestionRequest(
            document_id="doc1",
            title="Updated Document", 
            content="This is updated content.",
            metadata={"category": "updated"}
        )
        
        response = await ingestion_service.update_document(request)
        
        assert response.success is True
        # Should delete old document first, then add new one
        mock_vector_store.delete_document.assert_called_once_with("doc1")
    
    @pytest.mark.asyncio
    async def test_delete_document(self, ingestion_service, mock_vector_store):
        """Test document deletion"""
        result = await ingestion_service.delete_document("doc1")
        
        assert result is True
        mock_vector_store.delete_document.assert_called_once_with("doc1")
    
    @pytest.mark.asyncio
    async def test_batch_ingestion(self, ingestion_service, mock_embedding_service, mock_vector_store):
        """Test batch document ingestion"""
        documents = [
            IngestionRequest(
                document_id="doc1",
                title="Document 1",
                content="Content 1",
                metadata={"category": "test"}
            ),
            IngestionRequest(
                document_id="doc2", 
                title="Document 2",
                content="Content 2",
                metadata={"category": "test"}
            )
        ]
        
        results = await ingestion_service.batch_ingest(documents)
        
        assert len(results) == 2
        assert all(result.success for result in results)
        assert mock_embedding_service.process_document.call_count == 2
        assert mock_vector_store.add_documents.call_count == 2


class TestRAGSchemas:
    """Test RAG schemas validation"""
    
    def test_document_chunk_valid(self):
        """Test valid document chunk"""
        chunk = DocumentChunk(
            chunk_id="doc1_chunk1",
            document_id="doc1",
            content="Test chunk content",
            chunk_index=0,
            embedding=[0.1, 0.2, 0.3],
            metadata={"title": "Test Document"}
        )
        
        assert chunk.chunk_id == "doc1_chunk1"
        assert chunk.document_id == "doc1"
        assert chunk.chunk_index == 0
        assert len(chunk.embedding) == 3
    
    def test_rag_request_valid(self):
        """Test valid RAG request"""
        request = RAGRequest(
            query="What is machine learning?",
            top_k=5,
            min_score=0.7,
            include_sources=True,
            filter_dict={"category": "ml"}
        )
        
        assert request.query == "What is machine learning?"
        assert request.top_k == 5
        assert request.min_score == 0.7
        assert request.include_sources is True
        assert request.filter_dict["category"] == "ml"
    
    def test_rag_response_valid(self):
        """Test valid RAG response"""
        sources = [
            SearchResult(
                chunk_id="1",
                document_id="doc1",
                content="Source content",
                score=0.9,
                metadata={"title": "Source Doc"}
            )
        ]
        
        response = RAGResponse(
            query="Test query",
            answer="Test answer",
            sources=sources,
            confidence=0.85,
            processing_time=0.5
        )
        
        assert response.query == "Test query"
        assert response.answer == "Test answer"
        assert len(response.sources) == 1
        assert response.confidence == 0.85
    
    def test_ingestion_request_valid(self):
        """Test valid ingestion request"""
        request = IngestionRequest(
            document_id="doc1",
            title="Test Document",
            content="Document content for ingestion",
            metadata={"author": "Test Author", "category": "test"}
        )
        
        assert request.document_id == "doc1"
        assert request.title == "Test Document"
        assert request.metadata["author"] == "Test Author"
    
    def test_search_result_valid(self):
        """Test valid search result"""
        result = SearchResult(
            chunk_id="doc1_chunk1",
            document_id="doc1",
            content="Matching content",
            score=0.95,
            metadata={"title": "Relevant Document", "category": "ml"}
        )
        
        assert result.chunk_id == "doc1_chunk1"
        assert result.score == 0.95
        assert result.metadata["category"] == "ml"


# Integration-like tests for RAG functionality
class TestRAGIntegration:
    """Integration tests for RAG module components"""
    
    @pytest.mark.asyncio
    async def test_full_rag_workflow(self):
        """Test complete RAG workflow from ingestion to query"""
        # Mock components
        mock_embedding_service = Mock(spec=EmbeddingService)
        mock_vector_store = Mock(spec=VectorStore)
        mock_llm_client = Mock()
        
        # Setup mocks
        mock_embedding_service.process_document.return_value = [
            {
                "chunk_id": "doc1_chunk1",
                "document_id": "doc1", 
                "content": "Machine learning is a subset of AI",
                "chunk_index": 0,
                "embedding": [0.1, 0.2, 0.3],
                "metadata": {"title": "ML Guide"}
            }
        ]
        
        mock_embedding_service.encode_text.return_value = np.array([[0.1, 0.2, 0.3]])
        
        mock_vector_store.similarity_search.return_value = [
            SearchResult(
                chunk_id="doc1_chunk1",
                document_id="doc1",
                content="Machine learning is a subset of AI",
                score=0.95,
                metadata={"title": "ML Guide"}
            )
        ]
        
        mock_llm_client.generate_response = AsyncMock(
            return_value="Based on the provided context, machine learning is a subset of artificial intelligence."
        )
        
        # Create services
        ingestion_service = IngestionService(mock_embedding_service, mock_vector_store)
        rag_service = RAGService(mock_embedding_service, mock_vector_store, mock_llm_client)
        
        # Ingest document
        ingest_request = IngestionRequest(
            document_id="doc1",
            title="ML Guide",
            content="Machine learning is a subset of artificial intelligence that focuses on algorithms.",
            metadata={"category": "ml", "author": "AI Expert"}
        )
        
        ingest_response = await ingestion_service.ingest_document(ingest_request)
        assert ingest_response.success is True
        
        # Query the ingested document
        rag_request = RAGRequest(
            query="What is machine learning?",
            top_k=3,
            include_sources=True
        )
        
        rag_response = await rag_service.query(rag_request)
        
        assert "machine learning" in rag_response.answer.lower()
        assert len(rag_response.sources) > 0
        assert rag_response.sources[0].score > 0.9
        
        # Verify all components worked together
        mock_embedding_service.process_document.assert_called_once()
        mock_vector_store.add_documents.assert_called_once() 
        mock_embedding_service.encode_text.assert_called_once()
        mock_vector_store.similarity_search.assert_called_once()
        mock_llm_client.generate_response.assert_called_once()