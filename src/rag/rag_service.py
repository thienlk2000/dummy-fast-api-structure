import logging
from typing import List, Dict, Any, Optional
import asyncio
from datetime import datetime

from src.core.config import settings
from src.ai.client import LLMClient
from src.rag.vector_store import vector_store_manager
from src.rag.embedding_service import embedding_service

logger = logging.getLogger(__name__)


class RAGService:
    """Retrieval Augmented Generation service for blog Q&A"""
    
    def __init__(self):
        self.initialized = False
    
    async def initialize(self):
        """Initialize RAG service components"""
        try:
            # Initialize embedding service
            if not embedding_service.is_initialized():
                await embedding_service.initialize()
            
            # Initialize vector store
            if not vector_store_manager.is_initialized():
                await vector_store_manager.initialize()
            
            self.initialized = True
            logger.info("RAG service initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize RAG service: {e}")
            raise
    
    def is_initialized(self) -> bool:
        """Check if RAG service is initialized"""
        return self.initialized
    
    async def ask_question(
        self,
        question: str,
        k: int = None,
        filter_criteria: Optional[Dict[str, Any]] = None,
        provider: Optional[str] = None,
        include_sources: bool = True
    ) -> Dict[str, Any]:
        """
        Answer a question using RAG
        
        Args:
            question: User's question
            k: Number of relevant chunks to retrieve (default from settings)
            filter_criteria: Optional filters for content (e.g., category, tags)
            provider: LLM provider to use
            include_sources: Whether to include source information
        
        Returns:
            Dict with answer, sources, and metadata
        """
        if not self.is_initialized():
            await self.initialize()
        
        start_time = datetime.now()
        
        try:
            k = k or settings.rag_retrieval_k
            
            # Step 1: Retrieve relevant context from vector store
            relevant_chunks = await vector_store_manager.search_similar_content(
                query=question,
                k=k,
                filter_criteria=filter_criteria
            )
            
            if not relevant_chunks:
                return {
                    "answer": "I don't have enough information in the blog content to answer your question. Please try rephrasing your question or ask about topics covered in the blog posts.",
                    "sources": [],
                    "confidence": "low",
                    "retrieved_chunks": 0,
                    "processing_time": (datetime.now() - start_time).total_seconds()
                }
            
            # Step 2: Prepare context from retrieved chunks
            context_parts = []
            sources = []
            
            for i, chunk in enumerate(relevant_chunks):
                # Add chunk text to context
                context_parts.append(f"Content {i+1}:\n{chunk['text']}")
                
                # Collect source information
                if include_sources:
                    metadata = chunk.get("metadata", {})
                    source_info = {
                        "post_id": metadata.get("post_id"),
                        "title": metadata.get("title"),
                        "category": metadata.get("category"),
                        "tags": metadata.get("tags", []),
                        "similarity": chunk.get("similarity", 0),
                        "chunk_index": metadata.get("chunk_index", 0)
                    }
                    sources.append(source_info)
            
            context = "\n\n".join(context_parts)
            
            # Step 3: Generate answer using LLM
            answer = await self._generate_rag_answer(
                question=question,
                context=context,
                provider=provider
            )
            
            # Step 4: Determine confidence based on similarity scores
            avg_similarity = sum(chunk.get("similarity", 0) for chunk in relevant_chunks) / len(relevant_chunks)
            confidence = self._determine_confidence(avg_similarity, len(relevant_chunks))
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            result = {
                "answer": answer,
                "confidence": confidence,
                "retrieved_chunks": len(relevant_chunks),
                "processing_time": processing_time,
                "question": question
            }
            
            if include_sources:
                result["sources"] = sources
            
            logger.info(f"RAG question answered in {processing_time:.2f}s with {len(relevant_chunks)} chunks")
            return result
            
        except Exception as e:
            logger.error(f"Failed to answer question with RAG: {e}")
            return {
                "answer": f"I encountered an error while processing your question: {str(e)}",
                "sources": [],
                "confidence": "low",
                "retrieved_chunks": 0,
                "processing_time": (datetime.now() - start_time).total_seconds(),
                "error": str(e)
            }
    
    async def _generate_rag_answer(
        self,
        question: str,
        context: str,
        provider: Optional[str] = None
    ) -> str:
        """Generate answer using LLM with retrieved context"""
        
        # Create RAG prompt
        prompt = self._create_rag_prompt(question, context)
        
        try:
            # Use LLM to generate answer
            answer = await LLMClient.generate_completion(
                prompt=prompt,
                model=settings.llm_model,
                provider=provider or settings.llm_provider,
                max_tokens=settings.rag_max_tokens,
                temperature=settings.rag_temperature
            )
            
            return answer.strip()
            
        except Exception as e:
            logger.error(f"Failed to generate RAG answer: {e}")
            raise
    
    def _create_rag_prompt(self, question: str, context: str) -> str:
        """Create prompt for RAG answer generation"""
        
        prompt = f"""You are a helpful assistant that answers questions based on blog content. Use only the provided context to answer the user's question. If the context doesn't contain enough information to answer the question, say so clearly.

Context from blog posts:
{context}

User Question: {question}

Instructions:
1. Answer the question using only the information provided in the context above
2. Be accurate and specific - don't make up information not present in the context  
3. If the context doesn't contain sufficient information, clearly state that
4. If you mention specific concepts or techniques, reference them as they appear in the blog content
5. Keep your answer concise but comprehensive
6. Use a helpful and informative tone

Answer:"""
        
        return prompt
    
    def _determine_confidence(self, avg_similarity: float, num_chunks: int) -> str:
        """Determine confidence level based on similarity scores and number of chunks"""
        
        # Factors for confidence:
        # - Higher similarity scores = higher confidence
        # - More retrieved chunks = potentially higher confidence
        # - Very low similarity = low confidence regardless of chunk count
        
        if avg_similarity >= 0.8 and num_chunks >= 3:
            return "high"
        elif avg_similarity >= 0.6 and num_chunks >= 2:
            return "medium"
        elif avg_similarity >= 0.4:
            return "medium"
        else:
            return "low"
    
    async def get_related_questions(
        self,
        topic: str,
        k: int = 10,
        filter_criteria: Optional[Dict[str, Any]] = None
    ) -> List[str]:
        """
        Generate suggested questions based on available content
        
        Args:
            topic: Topic or area of interest
            k: Number of chunks to analyze for question generation
            filter_criteria: Optional filters for content
        
        Returns:
            List of suggested questions
        """
        if not self.is_initialized():
            await self.initialize()
        
        try:
            # Retrieve relevant chunks for the topic
            relevant_chunks = await vector_store_manager.search_similar_content(
                query=topic,
                k=k,
                filter_criteria=filter_criteria
            )
            
            if not relevant_chunks:
                return []
            
            # Extract key topics from chunks
            topics_text = "\n".join([chunk["text"][:200] + "..." for chunk in relevant_chunks[:5]])
            
            # Generate questions using LLM
            prompt = f"""Based on the following blog content snippets, generate 5-7 relevant questions that readers might ask. Make the questions specific and answerable based on the content shown.

Content snippets:
{topics_text}

Generate questions that are:
1. Specific and actionable
2. Relevant to the content above  
3. Likely to be asked by readers
4. Varied in scope (some technical, some general)

Questions:
1."""
            
            response = await LLMClient.generate_completion(
                prompt=prompt,
                model=settings.llm_model,
                provider=settings.llm_provider,
                max_tokens=500,
                temperature=0.7
            )
            
            # Parse questions from response
            questions = []
            lines = response.strip().split('\n')
            
            for line in lines:
                line = line.strip()
                # Look for numbered questions
                if line and (line[0].isdigit() or line.startswith('-') or line.startswith('•')):
                    # Clean up the question
                    question = line
                    # Remove numbering
                    if line[0].isdigit():
                        question = '. '.join(line.split('. ')[1:])
                    elif line.startswith(('-', '•')):
                        question = line[1:].strip()
                    
                    if question and len(question) > 10:
                        questions.append(question)
            
            logger.info(f"Generated {len(questions)} related questions for topic: {topic}")
            return questions[:7]  # Limit to 7 questions
            
        except Exception as e:
            logger.error(f"Failed to generate related questions: {e}")
            return []
    
    async def get_conversation_history_context(
        self,
        conversation_history: List[Dict[str, str]],
        current_question: str,
        k: int = 3
    ) -> str:
        """
        Generate context from conversation history for follow-up questions
        
        Args:
            conversation_history: List of {"question": str, "answer": str} dicts
            current_question: Current user question
            k: Number of relevant chunks to retrieve
        
        Returns:
            Combined context string
        """
        try:
            # Combine recent conversation for context
            recent_context = ""
            for i, turn in enumerate(conversation_history[-3:]):  # Last 3 turns
                recent_context += f"Previous Q{i+1}: {turn['question']}\nPrevious A{i+1}: {turn['answer']}\n\n"
            
            # Get fresh context for current question
            current_context_chunks = await vector_store_manager.search_similar_content(
                query=current_question,
                k=k
            )
            
            current_context = "\n\n".join([chunk["text"] for chunk in current_context_chunks])
            
            # Combine contexts
            full_context = f"""Previous conversation:
{recent_context}

Current relevant content:
{current_context}"""
            
            return full_context
            
        except Exception as e:
            logger.error(f"Failed to get conversation context: {e}")
            return ""
    
    async def ask_followup_question(
        self,
        question: str,
        conversation_history: List[Dict[str, str]],
        provider: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Answer a follow-up question with conversation context
        
        Args:
            question: User's follow-up question
            conversation_history: Previous conversation turns
            provider: LLM provider to use
        
        Returns:
            Dict with answer and metadata
        """
        if not self.is_initialized():
            await self.initialize()
        
        start_time = datetime.now()
        
        try:
            # Get context including conversation history
            context = await self.get_conversation_history_context(
                conversation_history, question, k=settings.rag_retrieval_k
            )
            
            # Create follow-up prompt
            prompt = f"""You are continuing a conversation about blog content. Use the previous conversation context and current relevant content to answer the follow-up question.

{context}

Current question: {question}

Instructions:
1. Consider the previous conversation context when answering
2. Use the current relevant content to provide accurate information
3. If referring to previous answers, be clear about the connection
4. If the question asks for clarification or expansion, build on previous responses
5. Be helpful and maintain conversation flow

Answer:"""
            
            # Generate answer
            answer = await LLMClient.generate_completion(
                prompt=prompt,
                model=settings.llm_model,
                provider=provider or settings.llm_provider,
                max_tokens=settings.rag_max_tokens,
                temperature=settings.rag_temperature
            )
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            return {
                "answer": answer.strip(),
                "confidence": "medium",  # Follow-up questions typically have medium confidence
                "processing_time": processing_time,
                "question": question,
                "conversation_context": len(conversation_history)
            }
            
        except Exception as e:
            logger.error(f"Failed to answer follow-up question: {e}")
            return {
                "answer": f"I encountered an error while processing your follow-up question: {str(e)}",
                "confidence": "low",
                "processing_time": (datetime.now() - start_time).total_seconds(),
                "error": str(e)
            }
    
    async def get_service_stats(self) -> Dict[str, Any]:
        """Get RAG service statistics"""
        try:
            # Get vector store stats
            vector_stats = await vector_store_manager.get_stats() if vector_store_manager.is_initialized() else {}
            
            # Get embedding service stats
            embedding_stats = embedding_service.get_model_info()
            
            return {
                "rag_enabled": settings.enable_rag,
                "service_initialized": self.initialized,
                "vector_store": vector_stats,
                "embedding_service": embedding_stats,
                "rag_settings": {
                    "retrieval_k": settings.rag_retrieval_k,
                    "temperature": settings.rag_temperature,
                    "max_tokens": settings.rag_max_tokens,
                    "chunk_size": settings.chunk_size,
                    "chunk_overlap": settings.chunk_overlap
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to get RAG service stats: {e}")
            return {"error": str(e)}


# Global RAG service instance
rag_service = RAGService()