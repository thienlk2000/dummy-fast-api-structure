from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
import uuid
from datetime import datetime

from src.core.config import settings
from src.db.database import get_db
from src.rag.rag_service import rag_service
from src.rag.ingestion_service import ingestion_service
from src.rag.vector_store import vector_store_manager
from src.rag.embedding_service import embedding_service
from src.rag.schemas import (
    RAGQuestionRequest, RAGAnswerResponse,
    RAGFollowupRequest, RAGFollowupResponse,
    RelatedQuestionsRequest, RelatedQuestionsResponse,
    IngestionRequest, IngestionResponse,
    VectorSearchRequest, VectorSearchResponse,
    RAGStatsResponse, IngestionStatsResponse,
    ChatRequest, ChatResponse, ChatSession, ChatMessage,
    EmbeddingRequest, EmbeddingResponse,
    SimilarityRequest, SimilarityResponse
)

router = APIRouter()

# In-memory chat sessions storage (in production, use Redis or database)
chat_sessions: Dict[str, ChatSession] = {}


@router.get("/health")
async def rag_health_check():
    """Check RAG service health"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        # Check service initialization
        rag_initialized = rag_service.is_initialized()
        ingestion_initialized = ingestion_service.is_initialized()
        vector_store_initialized = vector_store_manager.is_initialized()
        embedding_initialized = embedding_service.is_initialized()
        
        # Get basic stats
        vector_stats = await vector_store_manager.get_stats() if vector_store_initialized else {}
        
        return {
            "status": "healthy" if rag_initialized else "initializing",
            "rag_enabled": settings.enable_rag,
            "services": {
                "rag_service": rag_initialized,
                "ingestion_service": ingestion_initialized,
                "vector_store": vector_store_initialized,
                "embedding_service": embedding_initialized
            },
            "vector_db_type": settings.vector_db_type,
            "total_chunks": vector_stats.get("total_chunks", 0),
            "embedding_model": settings.embedding_model
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"RAG health check failed: {str(e)}"
        )


@router.post("/ask", response_model=RAGAnswerResponse)
async def ask_question(request: RAGQuestionRequest):
    """Ask a question using RAG"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        response = await rag_service.ask_question(
            question=request.question,
            k=request.k,
            filter_criteria=request.filter_criteria,
            provider=request.provider,
            include_sources=request.include_sources
        )
        
        return RAGAnswerResponse(**response)
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process question: {str(e)}"
        )


@router.post("/ask/followup", response_model=RAGFollowupResponse)
async def ask_followup_question(request: RAGFollowupRequest):
    """Ask a follow-up question with conversation context"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        # Convert conversation history to the format expected by rag_service
        conversation_history = [
            {"question": turn.question, "answer": turn.answer}
            for turn in request.conversation_history
        ]
        
        response = await rag_service.ask_followup_question(
            question=request.question,
            conversation_history=conversation_history,
            provider=request.provider
        )
        
        return RAGFollowupResponse(**response)
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process follow-up question: {str(e)}"
        )


@router.post("/questions/related", response_model=RelatedQuestionsResponse)
async def get_related_questions(request: RelatedQuestionsRequest):
    """Get suggested questions related to a topic"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        start_time = datetime.now()
        
        questions = await rag_service.get_related_questions(
            topic=request.topic,
            k=request.k,
            filter_criteria=request.filter_criteria
        )
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        return RelatedQuestionsResponse(
            questions=questions,
            topic=request.topic,
            processing_time=processing_time
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get related questions: {str(e)}"
        )


@router.post("/chat", response_model=ChatResponse)
async def chat_with_rag(request: ChatRequest):
    """Chat interface with RAG"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        # Get or create chat session
        session_id = request.session_id or str(uuid.uuid4())
        
        if session_id not in chat_sessions:
            chat_sessions[session_id] = ChatSession(
                session_id=session_id,
                messages=[],
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
        
        session = chat_sessions[session_id]
        
        # Add user message to session
        user_message = ChatMessage(
            role="user",
            content=request.message,
            timestamp=datetime.now()
        )
        session.messages.append(user_message)
        
        # Determine if this is a follow-up question
        is_followup = len(session.messages) > 1
        
        # Process the question
        if is_followup:
            # Get recent conversation history (exclude current message)
            conversation_history = []
            recent_messages = session.messages[-6:-1]  # Last 5 messages (excluding current)
            
            # Pair user questions with assistant answers
            for i in range(0, len(recent_messages), 2):
                if i + 1 < len(recent_messages):
                    user_msg = recent_messages[i]
                    assistant_msg = recent_messages[i + 1]
                    
                    if user_msg.role == "user" and assistant_msg.role == "assistant":
                        conversation_history.append({
                            "question": user_msg.content,
                            "answer": assistant_msg.content
                        })
            
            # Ask follow-up question
            response = await rag_service.ask_followup_question(
                question=request.message,
                conversation_history=conversation_history,
                provider=request.provider
            )
            
            chat_response = ChatResponse(
                message=response["answer"],
                session_id=session_id,
                confidence=response["confidence"],
                processing_time=response["processing_time"],
                is_followup=True,
                error=response.get("error")
            )
        
        else:
            # Ask new question
            rag_response = await rag_service.ask_question(
                question=request.message,
                k=settings.rag_retrieval_k,
                filter_criteria=request.filter_criteria,
                provider=request.provider,
                include_sources=request.include_sources
            )
            
            chat_response = ChatResponse(
                message=rag_response["answer"],
                session_id=session_id,
                confidence=rag_response["confidence"],
                sources=rag_response.get("sources"),
                processing_time=rag_response["processing_time"],
                is_followup=False,
                error=rag_response.get("error")
            )
        
        # Add assistant message to session
        assistant_message = ChatMessage(
            role="assistant",
            content=chat_response.message,
            timestamp=datetime.now(),
            sources=chat_response.sources
        )
        session.messages.append(assistant_message)
        
        # Update session timestamp
        session.updated_at = datetime.now()
        
        return chat_response
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat failed: {str(e)}"
        )


@router.get("/chat/{session_id}")
async def get_chat_session(session_id: str):
    """Get chat session history"""
    if session_id not in chat_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found"
        )
    
    return chat_sessions[session_id]


@router.delete("/chat/{session_id}")
async def delete_chat_session(session_id: str):
    """Delete a chat session"""
    if session_id not in chat_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found"
        )
    
    del chat_sessions[session_id]
    return {"message": "Chat session deleted successfully"}


@router.post("/ingest", response_model=IngestionResponse)
async def ingest_blog_data(
    request: IngestionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Ingest blog data into vector store"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        # Handle different ingestion modes
        if request.ingest_all:
            # Ingest all posts - run in background for large datasets
            if request.reset_store:
                background_tasks.add_task(
                    ingest_all_posts_background,
                    request.batch_size,
                    request.published_only,
                    request.reset_store
                )
                return IngestionResponse(
                    total_posts=0,
                    ingested_posts=0,
                    failed_posts=0,
                    skipped_posts=0,
                    processing_time=0,
                    reset_performed=False,
                    error="Large ingestion job queued for background processing"
                )
            else:
                # Small ingestion, run synchronously
                result = await ingestion_service.ingest_all_blog_posts(
                    batch_size=request.batch_size,
                    published_only=request.published_only,
                    reset_store=request.reset_store
                )
                return IngestionResponse(**result)
        
        elif request.category_id:
            # Ingest posts from specific category
            result = await ingestion_service.ingest_posts_by_category(
                category_id=request.category_id,
                batch_size=request.batch_size
            )
            return IngestionResponse(**result)
        
        elif request.post_ids:
            # Ingest specific posts
            start_time = datetime.now()
            stats = {
                "total_posts": len(request.post_ids),
                "ingested_posts": 0,
                "failed_posts": 0,
                "skipped_posts": 0,
                "reset_performed": False
            }
            
            for post_id in request.post_ids:
                success = await ingestion_service.ingest_single_blog_post(post_id, db)
                if success:
                    stats["ingested_posts"] += 1
                else:
                    stats["failed_posts"] += 1
            
            stats["processing_time"] = (datetime.now() - start_time).total_seconds()
            return IngestionResponse(**stats)
        
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Must specify either post_ids, category_id, or ingest_all=true"
            )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: {str(e)}"
        )


@router.delete("/ingest/{post_id}")
async def remove_blog_post_from_vector_store(post_id: int):
    """Remove a blog post from the vector store"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        success = await ingestion_service.remove_blog_post_from_vector_store(post_id)
        
        if success:
            return {"message": f"Blog post {post_id} removed from vector store successfully"}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Blog post {post_id} not found in vector store"
            )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to remove blog post: {str(e)}"
        )


@router.put("/ingest/{post_id}")
async def update_blog_post_in_vector_store(
    post_id: int,
    db: Session = Depends(get_db)
):
    """Update a blog post in the vector store"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        success = await ingestion_service.update_blog_post_in_vector_store(post_id, db)
        
        if success:
            return {"message": f"Blog post {post_id} updated in vector store successfully"}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Blog post {post_id} not found or failed to update"
            )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update blog post: {str(e)}"
        )


@router.post("/search", response_model=VectorSearchResponse)
async def search_vector_store(request: VectorSearchRequest):
    """Search the vector store directly"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        start_time = datetime.now()
        
        results = await vector_store_manager.search_similar_content(
            query=request.query,
            k=request.k,
            filter_criteria=request.filter_criteria
        )
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        # Format results
        formatted_results = []
        for result in results:
            formatted_result = {
                "text": result["text"],
                "metadata": result["metadata"],
                "similarity": result["similarity"],
                "distance": result.get("distance", 1.0 - result["similarity"])
            }
            formatted_results.append(formatted_result)
        
        return VectorSearchResponse(
            results=formatted_results,
            query=request.query,
            total_results=len(formatted_results),
            processing_time=processing_time
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Vector search failed: {str(e)}"
        )


@router.post("/embed", response_model=EmbeddingResponse)
async def generate_embedding(request: EmbeddingRequest):
    """Generate embedding for text"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        start_time = datetime.now()
        
        embedding = await embedding_service.embed_text(request.text)
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        return EmbeddingResponse(
            embedding=embedding,
            text=request.text,
            dimension=len(embedding),
            model=settings.embedding_model,
            processing_time=processing_time
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Embedding generation failed: {str(e)}"
        )


@router.post("/similarity", response_model=SimilarityResponse)
async def calculate_similarity(request: SimilarityRequest):
    """Calculate similarity between two texts"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        start_time = datetime.now()
        
        # Generate embeddings for both texts
        embeddings = await embedding_service.embed_texts([request.text1, request.text2])
        
        # Calculate similarity
        similarity = embedding_service.cosine_similarity(embeddings[0], embeddings[1])
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        return SimilarityResponse(
            similarity=similarity,
            text1=request.text1,
            text2=request.text2,
            processing_time=processing_time
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Similarity calculation failed: {str(e)}"
        )


@router.get("/stats", response_model=RAGStatsResponse)
async def get_rag_stats():
    """Get RAG service statistics"""
    try:
        stats = await rag_service.get_service_stats()
        return RAGStatsResponse(**stats)
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get RAG stats: {str(e)}"
        )


@router.get("/stats/ingestion", response_model=IngestionStatsResponse)
async def get_ingestion_stats():
    """Get ingestion service statistics"""
    try:
        stats = await ingestion_service.get_ingestion_stats()
        return IngestionStatsResponse(**stats)
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get ingestion stats: {str(e)}"
        )


@router.post("/reset")
async def reset_vector_store():
    """Reset the vector store (delete all data)"""
    if not settings.enable_rag:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG service is disabled"
        )
    
    try:
        success = await vector_store_manager.reset_store()
        
        if success:
            return {"message": "Vector store reset successfully"}
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to reset vector store"
            )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Vector store reset failed: {str(e)}"
        )


# Background task functions
async def ingest_all_posts_background(
    batch_size: int,
    published_only: bool,
    reset_store: bool
):
    """Background task for ingesting all blog posts"""
    try:
        result = await ingestion_service.ingest_all_blog_posts(
            batch_size=batch_size,
            published_only=published_only,
            reset_store=reset_store
        )
        # In production, you might want to store this result somewhere
        # or send a notification when complete
        print(f"Background ingestion completed: {result}")
    except Exception as e:
        print(f"Background ingestion failed: {e}")