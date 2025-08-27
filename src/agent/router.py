from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException, status, BackgroundTasks
from datetime import datetime
import uuid
import asyncio

from src.core.config import settings
from src.agent.routing_agent import routing_agent
from src.agent.schemas import (
    AgentRequest, AgentResponse,
    AgentStatsResponse,
    IntentAnalysisRequest, IntentAnalysisResponse,
    RoutingDecisionRequest, RoutingDecisionResponse,
    AgentConversationRequest, AgentConversationResponse,
    BatchProcessingRequest, BatchProcessingResponse, BatchProcessingResult
)

router = APIRouter()

# In-memory conversation storage (in production, use Redis or database)
conversation_sessions: Dict[str, List[Dict[str, Any]]] = {}


@router.get("/health")
async def agent_health_check():
    """Check agent service health"""
    try:
        # Check if agent is initialized
        agent_initialized = routing_agent.is_initialized()
        
        # Get dependency status
        stats = await routing_agent.get_agent_stats()
        dependencies = stats.get("dependencies", {})
        
        # Determine overall health
        all_dependencies_healthy = all(dependencies.values())
        overall_status = "healthy" if agent_initialized and all_dependencies_healthy else "degraded"
        
        return {
            "status": overall_status,
            "agent_enabled": True,
            "agent_initialized": agent_initialized,
            "dependencies": dependencies,
            "routing_capabilities": stats.get("routing_capabilities", [])
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Agent health check failed: {str(e)}"
        )


@router.post("/process", response_model=AgentResponse)
async def process_message(request: AgentRequest):
    """Process user message through the routing agent"""
    try:
        # Process the message
        result = await routing_agent.process_message(
            user_message=request.message,
            search_filters=request.search_filters
        )
        
        return AgentResponse(**result)
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process message: {str(e)}"
        )


@router.post("/analyze/intent", response_model=IntentAnalysisResponse)
async def analyze_intent(request: IntentAnalysisRequest):
    """Analyze user intent from message (testing/debugging endpoint)"""
    try:
        start_time = datetime.now()
        
        # Initialize agent if not already done
        if not routing_agent.is_initialized():
            await routing_agent.initialize()
        
        # Create a minimal state for intent analysis
        state = {
            "user_message": request.message,
            "processing_steps": []
        }
        
        # Run intent analysis
        result_state = await routing_agent._analyze_intent(state)
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        # Extract reasoning from processing steps
        reasoning = "Intent analysis completed"
        if result_state.get("processing_steps"):
            reasoning = result_state["processing_steps"][-1]
        
        return IntentAnalysisResponse(
            message=request.message,
            intent=result_state.get("intent", "UNKNOWN"),
            confidence="medium",  # Intent analysis doesn't provide confidence directly
            reasoning=reasoning,
            processing_time=processing_time
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Intent analysis failed: {str(e)}"
        )


@router.post("/analyze/routing", response_model=RoutingDecisionResponse)
async def analyze_routing_decision(request: RoutingDecisionRequest):
    """Analyze routing decision for a message (testing/debugging endpoint)"""
    try:
        start_time = datetime.now()
        
        # Initialize agent if not already done
        if not routing_agent.is_initialized():
            await routing_agent.initialize()
        
        # Create state with intent (analyze if not provided)
        state = {
            "user_message": request.message,
            "processing_steps": []
        }
        
        if request.intent:
            state["intent"] = request.intent
        else:
            # Analyze intent first
            state = await routing_agent._analyze_intent(state)
        
        # Make routing decision
        result_state = await routing_agent._route_decision(state)
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        # Extract reasoning from processing steps
        reasoning = "Routing decision completed"
        for step in result_state.get("processing_steps", []):
            if "Routing decision:" in step:
                reasoning = step
                break
        
        return RoutingDecisionResponse(
            message=request.message,
            routing_decision=result_state.get("routing_decision", "error"),
            intent=result_state.get("intent", "UNKNOWN"),
            confidence=result_state.get("confidence", "low"),
            reasoning=reasoning,
            processing_time=processing_time
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Routing analysis failed: {str(e)}"
        )


@router.post("/conversation", response_model=AgentConversationResponse)
async def conversation_with_agent(request: AgentConversationRequest):
    """Have a conversation with the agent (maintains context)"""
    try:
        # Get or create session
        session_id = request.context.session_id if request.context else str(uuid.uuid4())
        
        if session_id not in conversation_sessions:
            conversation_sessions[session_id] = []
        
        session_messages = conversation_sessions[session_id]
        
        # Add user message to session
        user_message_entry = {
            "role": "user",
            "content": request.message,
            "timestamp": datetime.now().isoformat()
        }
        session_messages.append(user_message_entry)
        
        # Process message with agent
        agent_result = await routing_agent.process_message(
            user_message=request.message,
            search_filters=request.search_filters
        )
        
        # Add agent response to session
        agent_message_entry = {
            "role": "assistant", 
            "content": agent_result["response"],
            "routing_decision": agent_result["routing_decision"],
            "intent": agent_result["intent"],
            "timestamp": datetime.now().isoformat()
        }
        session_messages.append(agent_message_entry)
        
        # Limit session history (keep last 20 messages)
        if len(session_messages) > 20:
            conversation_sessions[session_id] = session_messages[-20:]
        
        # Prepare response
        response = AgentConversationResponse(
            response=agent_result["response"],
            session_id=session_id,
            routing_decision=agent_result["routing_decision"],
            intent=agent_result["intent"],
            confidence=agent_result["confidence"],
            context_used=len(session_messages) > 2,  # Context used if more than current exchange
            processing_time=agent_result["processing_time"]
        )
        
        # Add optional fields based on routing decision
        if "search_results" in agent_result:
            response.search_results = agent_result["search_results"]
        
        if "rag_sources" in agent_result:
            response.rag_sources = agent_result["rag_sources"]
        
        if "error" in agent_result:
            response.error = agent_result["error"]
        
        return response
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Conversation failed: {str(e)}"
        )


@router.get("/conversation/{session_id}")
async def get_conversation_history(session_id: str):
    """Get conversation history for a session"""
    if session_id not in conversation_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation session not found"
        )
    
    return {
        "session_id": session_id,
        "messages": conversation_sessions[session_id],
        "total_messages": len(conversation_sessions[session_id])
    }


@router.delete("/conversation/{session_id}")
async def delete_conversation_session(session_id: str):
    """Delete a conversation session"""
    if session_id not in conversation_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation session not found"
        )
    
    del conversation_sessions[session_id]
    return {"message": f"Conversation session {session_id} deleted successfully"}


@router.post("/batch", response_model=BatchProcessingResponse)
async def batch_process_messages(
    request: BatchProcessingRequest,
    background_tasks: BackgroundTasks
):
    """Process multiple messages in batch"""
    try:
        start_time = datetime.now()
        results = []
        successful = 0
        failed = 0
        
        # Process messages concurrently (limit concurrency to avoid overload)
        semaphore = asyncio.Semaphore(3)  # Max 3 concurrent processes
        
        async def process_single_message(message: str) -> BatchProcessingResult:
            async with semaphore:
                message_start_time = datetime.now()
                try:
                    agent_result = await routing_agent.process_message(
                        user_message=message,
                        search_filters=request.search_filters
                    )
                    
                    processing_time = (datetime.now() - message_start_time).total_seconds()
                    
                    return BatchProcessingResult(
                        message=message,
                        response=agent_result["response"],
                        routing_decision=agent_result["routing_decision"],
                        intent=agent_result["intent"],
                        confidence=agent_result["confidence"],
                        processing_time=processing_time
                    )
                
                except Exception as e:
                    processing_time = (datetime.now() - message_start_time).total_seconds()
                    return BatchProcessingResult(
                        message=message,
                        response=f"Error processing message: {str(e)}",
                        routing_decision="error",
                        intent="unknown",
                        confidence="low",
                        processing_time=processing_time,
                        error=str(e)
                    )
        
        # Execute all message processing concurrently
        tasks = [process_single_message(message) for message in request.messages]
        results = await asyncio.gather(*tasks)
        
        # Count successes and failures
        for result in results:
            if result.error:
                failed += 1
            else:
                successful += 1
        
        total_processing_time = (datetime.now() - start_time).total_seconds()
        average_processing_time = total_processing_time / len(request.messages)
        
        return BatchProcessingResponse(
            results=results,
            total_messages=len(request.messages),
            successful=successful,
            failed=failed,
            total_processing_time=total_processing_time,
            average_processing_time=average_processing_time
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batch processing failed: {str(e)}"
        )


@router.get("/stats", response_model=AgentStatsResponse)
async def get_agent_stats():
    """Get agent statistics and capabilities"""
    try:
        stats = await routing_agent.get_agent_stats()
        return AgentStatsResponse(**stats)
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get agent stats: {str(e)}"
        )


@router.post("/initialize")
async def initialize_agent():
    """Manually initialize the routing agent"""
    try:
        if not routing_agent.is_initialized():
            await routing_agent.initialize()
            return {"message": "Routing agent initialized successfully"}
        else:
            return {"message": "Routing agent is already initialized"}
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to initialize agent: {str(e)}"
        )


@router.get("/examples")
async def get_example_messages():
    """Get example messages for different intents (helpful for testing)"""
    return {
        "search_examples": [
            "Show me posts about Python",
            "Find articles from last month",
            "List all tutorials on FastAPI",
            "Search for machine learning posts",
            "What blog posts do you have on web development?"
        ],
        "question_examples": [
            "How do I implement authentication in FastAPI?",
            "What are the best practices for API design?",
            "Explain how RAG works",
            "What is the difference between async and sync in Python?",
            "Why should I use FastAPI over Django?"
        ],
        "ambiguous_examples": [
            "Tell me about Python",
            "FastAPI information",
            "Help with web development",
            "I need something on databases",
            "What do you know about AI?"
        ]
    }