from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime


class RAGQuestionRequest(BaseModel):
    question: str = Field(..., description="User's question", min_length=1, max_length=1000)
    k: Optional[int] = Field(5, ge=1, le=20, description="Number of relevant chunks to retrieve")
    filter_criteria: Optional[Dict[str, Any]] = Field(None, description="Optional filters for content")
    provider: Optional[str] = Field(None, description="LLM provider to use")
    include_sources: bool = Field(True, description="Whether to include source information")


class RAGSourceInfo(BaseModel):
    post_id: Optional[int] = Field(None, description="Blog post ID")
    title: Optional[str] = Field(None, description="Blog post title")
    category: Optional[str] = Field(None, description="Blog post category")
    tags: List[str] = Field(default=[], description="Blog post tags")
    similarity: float = Field(..., description="Similarity score", ge=0, le=1)
    chunk_index: int = Field(..., description="Chunk index within the post")


class RAGAnswerResponse(BaseModel):
    answer: str = Field(..., description="Generated answer")
    confidence: str = Field(..., description="Confidence level (low/medium/high)")
    retrieved_chunks: int = Field(..., description="Number of chunks retrieved")
    processing_time: float = Field(..., description="Processing time in seconds")
    question: str = Field(..., description="Original question")
    sources: Optional[List[RAGSourceInfo]] = Field(None, description="Source information")
    error: Optional[str] = Field(None, description="Error message if any")


class ConversationTurn(BaseModel):
    question: str = Field(..., description="User question")
    answer: str = Field(..., description="Assistant answer")


class RAGFollowupRequest(BaseModel):
    question: str = Field(..., description="Follow-up question", min_length=1, max_length=1000)
    conversation_history: List[ConversationTurn] = Field(..., description="Previous conversation turns")
    provider: Optional[str] = Field(None, description="LLM provider to use")


class RAGFollowupResponse(BaseModel):
    answer: str = Field(..., description="Generated answer")
    confidence: str = Field(..., description="Confidence level")
    processing_time: float = Field(..., description="Processing time in seconds")
    question: str = Field(..., description="Original question")
    conversation_context: int = Field(..., description="Number of conversation turns considered")
    error: Optional[str] = Field(None, description="Error message if any")


class RelatedQuestionsRequest(BaseModel):
    topic: str = Field(..., description="Topic or area of interest", min_length=1, max_length=500)
    k: Optional[int] = Field(10, ge=5, le=20, description="Number of chunks to analyze")
    filter_criteria: Optional[Dict[str, Any]] = Field(None, description="Optional filters for content")


class RelatedQuestionsResponse(BaseModel):
    questions: List[str] = Field(..., description="Generated related questions")
    topic: str = Field(..., description="Original topic")
    processing_time: float = Field(..., description="Processing time in seconds")


class IngestionRequest(BaseModel):
    post_ids: Optional[List[int]] = Field(None, description="Specific post IDs to ingest")
    category_id: Optional[int] = Field(None, description="Category ID to ingest all posts from")
    ingest_all: bool = Field(False, description="Whether to ingest all published posts")
    batch_size: int = Field(10, ge=1, le=50, description="Batch size for processing")
    published_only: bool = Field(True, description="Whether to ingest only published posts")
    reset_store: bool = Field(False, description="Whether to reset vector store before ingesting")


class IngestionResponse(BaseModel):
    total_posts: int = Field(..., description="Total number of posts processed")
    ingested_posts: int = Field(..., description="Number of posts successfully ingested")
    failed_posts: int = Field(..., description="Number of posts that failed to ingest")
    skipped_posts: int = Field(..., description="Number of posts skipped")
    processing_time: float = Field(..., description="Total processing time in seconds")
    reset_performed: bool = Field(..., description="Whether store reset was performed")
    error: Optional[str] = Field(None, description="Error message if any")


class VectorSearchRequest(BaseModel):
    query: str = Field(..., description="Search query", min_length=1, max_length=1000)
    k: Optional[int] = Field(5, ge=1, le=20, description="Number of results to return")
    filter_criteria: Optional[Dict[str, Any]] = Field(None, description="Optional filters")
    include_embeddings: bool = Field(False, description="Whether to include embedding vectors")


class VectorSearchResult(BaseModel):
    text: str = Field(..., description="Chunk text content")
    metadata: Dict[str, Any] = Field(..., description="Chunk metadata")
    similarity: float = Field(..., description="Similarity score")
    distance: float = Field(..., description="Distance score")


class VectorSearchResponse(BaseModel):
    results: List[VectorSearchResult] = Field(..., description="Search results")
    query: str = Field(..., description="Original query")
    total_results: int = Field(..., description="Number of results found")
    processing_time: float = Field(..., description="Processing time in seconds")


class RAGStatsResponse(BaseModel):
    rag_enabled: bool = Field(..., description="Whether RAG is enabled")
    service_initialized: bool = Field(..., description="Whether RAG service is initialized")
    vector_store: Dict[str, Any] = Field(..., description="Vector store statistics")
    embedding_service: Dict[str, Any] = Field(..., description="Embedding service info")
    rag_settings: Dict[str, Any] = Field(..., description="RAG configuration settings")


class IngestionStatsResponse(BaseModel):
    service_initialized: bool = Field(..., description="Whether ingestion service is initialized")
    vector_store_stats: Dict[str, Any] = Field(..., description="Vector store statistics")
    ingestion_settings: Dict[str, Any] = Field(..., description="Ingestion configuration")


class ChatMessage(BaseModel):
    role: str = Field(..., description="Message role (user/assistant)")
    content: str = Field(..., description="Message content")
    timestamp: datetime = Field(default_factory=datetime.now, description="Message timestamp")
    sources: Optional[List[RAGSourceInfo]] = Field(None, description="Source information for assistant messages")


class ChatSession(BaseModel):
    session_id: str = Field(..., description="Unique session identifier")
    messages: List[ChatMessage] = Field(default=[], description="Chat messages")
    created_at: datetime = Field(default_factory=datetime.now, description="Session creation time")
    updated_at: datetime = Field(default_factory=datetime.now, description="Last update time")
    metadata: Dict[str, Any] = Field(default={}, description="Session metadata")


class ChatRequest(BaseModel):
    message: str = Field(..., description="User message", min_length=1, max_length=2000)
    session_id: Optional[str] = Field(None, description="Chat session ID")
    provider: Optional[str] = Field(None, description="LLM provider to use")
    include_sources: bool = Field(True, description="Whether to include source information")
    filter_criteria: Optional[Dict[str, Any]] = Field(None, description="Optional content filters")


class ChatResponse(BaseModel):
    message: str = Field(..., description="Assistant response")
    session_id: str = Field(..., description="Chat session ID")
    confidence: str = Field(..., description="Response confidence level")
    sources: Optional[List[RAGSourceInfo]] = Field(None, description="Source information")
    processing_time: float = Field(..., description="Processing time in seconds")
    is_followup: bool = Field(..., description="Whether this was a follow-up question")
    error: Optional[str] = Field(None, description="Error message if any")


class EmbeddingRequest(BaseModel):
    text: str = Field(..., description="Text to embed", min_length=1, max_length=10000)


class EmbeddingResponse(BaseModel):
    embedding: List[float] = Field(..., description="Text embedding vector")
    text: str = Field(..., description="Original text")
    dimension: int = Field(..., description="Embedding dimension")
    model: str = Field(..., description="Embedding model used")
    processing_time: float = Field(..., description="Processing time in seconds")


class SimilarityRequest(BaseModel):
    text1: str = Field(..., description="First text", min_length=1, max_length=10000)
    text2: str = Field(..., description="Second text", min_length=1, max_length=10000)


class SimilarityResponse(BaseModel):
    similarity: float = Field(..., description="Cosine similarity score", ge=-1, le=1)
    text1: str = Field(..., description="First text")
    text2: str = Field(..., description="Second text")
    processing_time: float = Field(..., description="Processing time in seconds")