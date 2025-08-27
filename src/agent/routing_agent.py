import logging
from typing import Dict, Any, List, Literal, Optional
from datetime import datetime
import asyncio

from langgraph.graph import StateGraph, END
from langgraph.graph.message import MessagesState
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from pydantic import BaseModel, Field

from src.core.config import settings
from src.ai.client import LLMClient
from src.search.service import blog_search_service
from src.rag.rag_service import rag_service

logger = logging.getLogger(__name__)


class AgentState(BaseModel):
    """State for the routing agent"""
    user_message: str = Field(..., description="User's original message")
    intent: Optional[str] = Field(None, description="Detected user intent")
    routing_decision: Optional[str] = Field(None, description="Search or RAG decision")
    search_results: Optional[Dict[str, Any]] = Field(None, description="Elasticsearch search results")
    rag_response: Optional[Dict[str, Any]] = Field(None, description="RAG response")
    final_response: Optional[str] = Field(None, description="Final response to user")
    confidence: Optional[str] = Field(None, description="Confidence in routing decision")
    processing_steps: List[str] = Field(default_factory=list, description="Processing steps taken")
    error: Optional[str] = Field(None, description="Error message if any")


class RoutingAgent:
    """LangGraph-based agent for intelligent routing between search and RAG"""
    
    def __init__(self):
        self.graph: Optional[StateGraph] = None
        self.compiled_graph = None
        self.initialized = False
    
    async def initialize(self):
        """Initialize the routing agent graph"""
        try:
            # Create the state graph
            self.graph = StateGraph(AgentState)
            
            # Add nodes
            self.graph.add_node("analyze_intent", self._analyze_intent)
            self.graph.add_node("route_decision", self._route_decision)
            self.graph.add_node("elasticsearch_search", self._elasticsearch_search)
            self.graph.add_node("rag_answer", self._rag_answer)
            self.graph.add_node("synthesize_response", self._synthesize_response)
            
            # Set entry point
            self.graph.set_entry_point("analyze_intent")
            
            # Add edges
            self.graph.add_edge("analyze_intent", "route_decision")
            
            # Conditional routing from route_decision
            self.graph.add_conditional_edges(
                "route_decision",
                self._routing_condition,
                {
                    "search": "elasticsearch_search",
                    "rag": "rag_answer",
                    "error": END
                }
            )
            
            # Both search and RAG lead to synthesis
            self.graph.add_edge("elasticsearch_search", "synthesize_response")
            self.graph.add_edge("rag_answer", "synthesize_response")
            self.graph.add_edge("synthesize_response", END)
            
            # Compile the graph
            self.compiled_graph = self.graph.compile()
            
            self.initialized = True
            logger.info("Routing agent initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize routing agent: {e}")
            raise
    
    def is_initialized(self) -> bool:
        """Check if agent is initialized"""
        return self.initialized and self.compiled_graph is not None
    
    async def process_message(
        self,
        user_message: str,
        search_filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Process user message through the routing agent"""
        
        if not self.is_initialized():
            await self.initialize()
        
        start_time = datetime.now()
        
        try:
            # Initial state
            initial_state = AgentState(
                user_message=user_message,
                processing_steps=[]
            )
            
            # Store search filters for later use
            if search_filters:
                initial_state.processing_steps.append(f"Search filters provided: {search_filters}")
            
            # Run the graph
            result = await self._run_graph_async(initial_state, search_filters)
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # Format response
            response = {
                "response": result.final_response,
                "routing_decision": result.routing_decision,
                "intent": result.intent,
                "confidence": result.confidence,
                "processing_steps": result.processing_steps,
                "processing_time": processing_time,
                "user_message": user_message
            }
            
            # Add specific results based on routing decision
            if result.routing_decision == "search" and result.search_results:
                response["search_results"] = result.search_results
            elif result.routing_decision == "rag" and result.rag_response:
                response["rag_sources"] = result.rag_response.get("sources", [])
                response["rag_confidence"] = result.rag_response.get("confidence")
            
            if result.error:
                response["error"] = result.error
            
            logger.info(f"Agent processed message in {processing_time:.2f}s, routed to: {result.routing_decision}")
            return response
            
        except Exception as e:
            logger.error(f"Failed to process message: {e}")
            processing_time = (datetime.now() - start_time).total_seconds()
            
            return {
                "response": f"I encountered an error while processing your message: {str(e)}",
                "routing_decision": "error",
                "error": str(e),
                "processing_time": processing_time,
                "user_message": user_message
            }
    
    async def _run_graph_async(self, initial_state: AgentState, search_filters: Optional[Dict[str, Any]] = None):
        """Run the graph asynchronously"""
        # Convert to dict for graph execution
        state_dict = initial_state.dict()
        if search_filters:
            state_dict["search_filters"] = search_filters
        
        # Execute graph
        result_dict = await asyncio.get_event_loop().run_in_executor(
            None, 
            lambda: self.compiled_graph.invoke(state_dict)
        )
        
        # Convert back to AgentState
        return AgentState(**result_dict)
    
    async def _analyze_intent(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze user intent from the message"""
        try:
            user_message = state["user_message"]
            
            # Create intent analysis prompt
            prompt = f"""Analyze the following user message and determine their intent. 

User message: "{user_message}"

Classify the intent as one of the following:
1. SEARCH - User wants to find specific blog posts, browse content, or filter by criteria (categories, tags, dates, etc.)
2. QUESTION - User has a specific question that needs an answer based on blog content knowledge
3. AMBIGUOUS - Intent is unclear or could be both

Examples of SEARCH intents:
- "Show me posts about Python"
- "Find articles from last month"  
- "What blog posts do you have on machine learning?"
- "List all tutorials"
- "Search for FastAPI posts"

Examples of QUESTION intents:
- "How do I implement authentication?"
- "What are the best practices for API design?"
- "Explain how RAG works"
- "Why should I use FastAPI over Django?"
- "What is the difference between async and sync?"

Respond with just one word: SEARCH, QUESTION, or AMBIGUOUS"""

            # Get intent classification
            intent_response = await LLMClient.generate_completion(
                prompt=prompt,
                model=settings.llm_model,
                provider=settings.llm_provider,
                max_tokens=10,
                temperature=0.1
            )
            
            intent = intent_response.strip().upper()
            
            # Validate intent
            if intent not in ["SEARCH", "QUESTION", "AMBIGUOUS"]:
                intent = "AMBIGUOUS"
            
            state["intent"] = intent
            state["processing_steps"].append(f"Intent analyzed: {intent}")
            
            logger.info(f"Intent analysis: '{user_message}' -> {intent}")
            return state
            
        except Exception as e:
            logger.error(f"Intent analysis failed: {e}")
            state["intent"] = "AMBIGUOUS"
            state["error"] = f"Intent analysis failed: {str(e)}"
            return state
    
    async def _route_decision(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Make routing decision based on intent and message analysis"""
        try:
            intent = state.get("intent", "AMBIGUOUS")
            user_message = state["user_message"]
            
            # Decision logic based on intent and keywords
            if intent == "SEARCH":
                routing_decision = "search"
                confidence = "high"
                reasoning = "Intent clearly indicates search/browse behavior"
                
            elif intent == "QUESTION":
                routing_decision = "rag"
                confidence = "high"
                reasoning = "Intent clearly indicates need for knowledge-based answer"
                
            else:  # AMBIGUOUS
                # Use keyword-based fallback for ambiguous cases
                search_keywords = [
                    "show", "list", "find", "search", "posts", "articles", 
                    "browse", "category", "tag", "recent", "latest", "all"
                ]
                question_keywords = [
                    "how", "what", "why", "when", "where", "explain", 
                    "difference", "best", "should", "can", "implement", "work"
                ]
                
                message_lower = user_message.lower()
                search_score = sum(1 for keyword in search_keywords if keyword in message_lower)
                question_score = sum(1 for keyword in question_keywords if keyword in message_lower)
                
                if search_score > question_score:
                    routing_decision = "search"
                    confidence = "medium"
                    reasoning = f"Keyword analysis favors search (score: {search_score} vs {question_score})"
                elif question_score > search_score:
                    routing_decision = "rag"
                    confidence = "medium"  
                    reasoning = f"Keyword analysis favors Q&A (score: {question_score} vs {search_score})"
                else:
                    # Default to RAG for tie-breaker (better for knowledge questions)
                    routing_decision = "rag"
                    confidence = "low"
                    reasoning = "Ambiguous intent, defaulting to Q&A approach"
            
            state["routing_decision"] = routing_decision
            state["confidence"] = confidence
            state["processing_steps"].append(f"Routing decision: {routing_decision} ({confidence} confidence) - {reasoning}")
            
            logger.info(f"Routing decision: {routing_decision} with {confidence} confidence")
            return state
            
        except Exception as e:
            logger.error(f"Routing decision failed: {e}")
            state["routing_decision"] = "error"
            state["error"] = f"Routing decision failed: {str(e)}"
            return state
    
    def _routing_condition(self, state: Dict[str, Any]) -> str:
        """Determine which path to take based on routing decision"""
        routing_decision = state.get("routing_decision")
        
        if routing_decision == "search":
            return "search"
        elif routing_decision == "rag":
            return "rag"
        else:
            return "error"
    
    async def _elasticsearch_search(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Perform Elasticsearch search"""
        try:
            user_message = state["user_message"]
            search_filters = state.get("search_filters", {})
            
            # Extract search query and filters from user message
            search_query = self._extract_search_query(user_message)
            
            # Perform search
            search_results = await blog_search_service.search_posts(
                query=search_query,
                limit=search_filters.get("limit", 10),
                category=search_filters.get("category"),
                tags=search_filters.get("tags"),
                date_from=search_filters.get("date_from"),
                date_to=search_filters.get("date_to"),
                published_only=True
            )
            
            state["search_results"] = search_results
            state["processing_steps"].append(f"Elasticsearch search completed: {len(search_results.get('hits', []))} results")
            
            logger.info(f"Elasticsearch search found {len(search_results.get('hits', []))} results")
            return state
            
        except Exception as e:
            logger.error(f"Elasticsearch search failed: {e}")
            state["search_results"] = {"hits": [], "total": 0}
            state["error"] = f"Search failed: {str(e)}"
            return state
    
    async def _rag_answer(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Get answer using RAG"""
        try:
            user_message = state["user_message"]
            search_filters = state.get("search_filters", {})
            
            # Prepare filter criteria for RAG
            filter_criteria = None
            if search_filters:
                filter_criteria = {}
                if "category" in search_filters and search_filters["category"]:
                    filter_criteria["category"] = search_filters["category"]
                # Add other filters as needed
            
            # Get RAG response
            rag_response = await rag_service.ask_question(
                question=user_message,
                k=settings.rag_retrieval_k,
                filter_criteria=filter_criteria,
                provider=settings.llm_provider,
                include_sources=True
            )
            
            state["rag_response"] = rag_response
            state["processing_steps"].append(f"RAG response generated with {rag_response.get('retrieved_chunks', 0)} chunks")
            
            logger.info(f"RAG response generated with confidence: {rag_response.get('confidence')}")
            return state
            
        except Exception as e:
            logger.error(f"RAG answer failed: {e}")
            state["rag_response"] = {
                "answer": f"I encountered an error while processing your question: {str(e)}",
                "confidence": "low",
                "retrieved_chunks": 0
            }
            state["error"] = f"RAG failed: {str(e)}"
            return state
    
    async def _synthesize_response(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Synthesize final response based on search results or RAG answer"""
        try:
            routing_decision = state["routing_decision"]
            
            if routing_decision == "search":
                # Format search results
                search_results = state.get("search_results", {})
                hits = search_results.get("hits", [])
                total = search_results.get("total", 0)
                
                if hits:
                    response_parts = [f"I found {total} blog posts related to your search:"]
                    
                    for i, hit in enumerate(hits[:5], 1):  # Show top 5 results
                        title = hit.get("title", "Untitled")
                        category = hit.get("category", {}).get("name", "Uncategorized") if hit.get("category") else "Uncategorized"
                        created_date = hit.get("created_at", "").split("T")[0] if hit.get("created_at") else ""
                        
                        response_parts.append(f"{i}. **{title}** (Category: {category}, Date: {created_date})")
                    
                    if total > 5:
                        response_parts.append(f"\n... and {total - 5} more results.")
                    
                    response_parts.append("\nWould you like me to answer a specific question about any of these topics instead?")
                    
                    final_response = "\n".join(response_parts)
                else:
                    final_response = "I didn't find any blog posts matching your search. You might want to try different keywords or ask me a specific question about the topics you're interested in."
                    
            elif routing_decision == "rag":
                # Use RAG answer
                rag_response = state.get("rag_response", {})
                final_response = rag_response.get("answer", "I wasn't able to generate an answer to your question.")
                
                # Add source information if available
                sources = rag_response.get("sources", [])
                if sources:
                    final_response += f"\n\n*Based on {len(sources)} blog post(s)*"
                    
            else:
                final_response = "I encountered an issue processing your request. Please try rephrasing your message."
            
            state["final_response"] = final_response
            state["processing_steps"].append("Response synthesized successfully")
            
            return state
            
        except Exception as e:
            logger.error(f"Response synthesis failed: {e}")
            state["final_response"] = f"I encountered an error while preparing my response: {str(e)}"
            state["error"] = f"Synthesis failed: {str(e)}"
            return state
    
    def _extract_search_query(self, user_message: str) -> str:
        """Extract search query from user message"""
        # Simple extraction - remove common search words
        common_words = ["show", "find", "search", "list", "give", "me", "all", "posts", "articles", "about", "on", "for"]
        
        words = user_message.lower().split()
        filtered_words = [word for word in words if word not in common_words and len(word) > 2]
        
        # If we filtered too much, return original message
        if len(filtered_words) < 1:
            return user_message
        
        return " ".join(filtered_words)
    
    async def get_agent_stats(self) -> Dict[str, Any]:
        """Get agent statistics and status"""
        return {
            "agent_initialized": self.initialized,
            "routing_capabilities": ["elasticsearch_search", "rag_answer"],
            "supported_intents": ["SEARCH", "QUESTION", "AMBIGUOUS"],
            "graph_nodes": [
                "analyze_intent",
                "route_decision", 
                "elasticsearch_search",
                "rag_answer",
                "synthesize_response"
            ],
            "dependencies": {
                "search_service": blog_search_service.is_initialized(),
                "rag_service": rag_service.is_initialized(),
                "llm_client": True  # Assuming always available
            }
        }


# Global routing agent instance
routing_agent = RoutingAgent()