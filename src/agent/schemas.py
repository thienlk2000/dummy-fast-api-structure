from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime


class AgentRequest(BaseModel):
    message: str = Field(..., description="User message", min_length=1, max_length=2000)
    search_filters: Optional[Dict[str, Any]] = Field(None, description="Optional search filters")
    provider: Optional[str] = Field(None, description="LLM provider to use")


class ProcessingStep(BaseModel):
    step: str = Field(..., description="Processing step description")
    timestamp: datetime = Field(default_factory=datetime.now, description="Step timestamp")


class SearchResult(BaseModel):
    title: str = Field(..., description="Post title")
    category: Optional[str] = Field(None, description="Post category")
    created_at: Optional[str] = Field(None, description="Creation date")
    excerpt: Optional[str] = Field(None, description="Post excerpt")
    url: Optional[str] = Field(None, description="Post URL")


class RAGSource(BaseModel):
    post_id: Optional[int] = Field(None, description="Blog post ID")
    title: Optional[str] = Field(None, description="Blog post title")
    category: Optional[str] = Field(None, description="Blog post category")
    similarity: float = Field(..., description="Similarity score", ge=0, le=1)


class AgentResponse(BaseModel):
    response: str = Field(..., description="Agent's response to user")
    routing_decision: str = Field(..., description="How the message was routed (search/rag/error)")
    intent: Optional[str] = Field(None, description="Detected user intent")
    confidence: Optional[str] = Field(None, description="Confidence in routing decision")
    processing_steps: List[str] = Field(default=[], description="Steps taken during processing")
    processing_time: float = Field(..., description="Total processing time in seconds")
    user_message: str = Field(..., description="Original user message")
    
    # Optional fields based on routing decision
    search_results: Optional[Dict[str, Any]] = Field(None, description="Search results if routed to search")
    rag_sources: Optional[List[RAGSource]] = Field(None, description="RAG sources if routed to RAG")
    rag_confidence: Optional[str] = Field(None, description="RAG-specific confidence level")
    
    error: Optional[str] = Field(None, description="Error message if any")


class AgentStatsResponse(BaseModel):
    agent_initialized: bool = Field(..., description="Whether agent is initialized")
    routing_capabilities: List[str] = Field(..., description="Available routing options")
    supported_intents: List[str] = Field(..., description="Supported intent types")
    graph_nodes: List[str] = Field(..., description="LangGraph nodes in the workflow")
    dependencies: Dict[str, bool] = Field(..., description="Status of dependent services")


class IntentAnalysisRequest(BaseModel):
    message: str = Field(..., description="Message to analyze", min_length=1, max_length=2000)


class IntentAnalysisResponse(BaseModel):
    message: str = Field(..., description="Original message")
    intent: str = Field(..., description="Detected intent")
    confidence: str = Field(..., description="Confidence level")
    reasoning: str = Field(..., description="Reasoning for the classification")
    processing_time: float = Field(..., description="Processing time in seconds")


class RoutingDecisionRequest(BaseModel):
    message: str = Field(..., description="User message", min_length=1, max_length=2000)
    intent: Optional[str] = Field(None, description="Pre-analyzed intent (optional)")


class RoutingDecisionResponse(BaseModel):
    message: str = Field(..., description="Original message")
    routing_decision: str = Field(..., description="Routing decision (search/rag)")
    intent: str = Field(..., description="Intent used for decision")
    confidence: str = Field(..., description="Confidence in decision")
    reasoning: str = Field(..., description="Reasoning for the routing decision")
    processing_time: float = Field(..., description="Processing time in seconds")


class ConversationContext(BaseModel):
    session_id: str = Field(..., description="Conversation session ID")
    messages: List[Dict[str, str]] = Field(default=[], description="Previous messages")
    context_metadata: Dict[str, Any] = Field(default={}, description="Additional context")


class AgentConversationRequest(BaseModel):
    message: str = Field(..., description="User message", min_length=1, max_length=2000)
    context: Optional[ConversationContext] = Field(None, description="Conversation context")
    search_filters: Optional[Dict[str, Any]] = Field(None, description="Optional search filters")
    provider: Optional[str] = Field(None, description="LLM provider to use")


class AgentConversationResponse(BaseModel):
    response: str = Field(..., description="Agent's response")
    session_id: str = Field(..., description="Session identifier")
    routing_decision: str = Field(..., description="How the message was routed")
    intent: str = Field(..., description="Detected intent")
    confidence: str = Field(..., description="Overall confidence")
    context_used: bool = Field(..., description="Whether conversation context was used")
    processing_time: float = Field(..., description="Processing time in seconds")
    
    # Optional fields
    search_results: Optional[Dict[str, Any]] = Field(None, description="Search results if applicable")
    rag_sources: Optional[List[RAGSource]] = Field(None, description="RAG sources if applicable")
    error: Optional[str] = Field(None, description="Error message if any")


class BatchProcessingRequest(BaseModel):
    messages: List[str] = Field(..., description="List of messages to process", min_items=1, max_items=10)
    search_filters: Optional[Dict[str, Any]] = Field(None, description="Optional search filters for all messages")
    provider: Optional[str] = Field(None, description="LLM provider to use")


class BatchProcessingResult(BaseModel):
    message: str = Field(..., description="Original message")
    response: str = Field(..., description="Agent response")
    routing_decision: str = Field(..., description="Routing decision")
    intent: str = Field(..., description="Detected intent")
    confidence: str = Field(..., description="Confidence level")
    processing_time: float = Field(..., description="Processing time")
    error: Optional[str] = Field(None, description="Error if any")


class BatchProcessingResponse(BaseModel):
    results: List[BatchProcessingResult] = Field(..., description="Results for each message")
    total_messages: int = Field(..., description="Total messages processed")
    successful: int = Field(..., description="Successfully processed messages")
    failed: int = Field(..., description="Failed messages")
    total_processing_time: float = Field(..., description="Total processing time")
    average_processing_time: float = Field(..., description="Average processing time per message")