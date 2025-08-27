from fastapi import FastAPI
import logging

from src.search.client import ElasticsearchClient
from src.search.service import blog_search_service

logger = logging.getLogger(__name__)


async def startup_event():
    """Application startup event handler"""
    try:
        # Initialize search service
        await blog_search_service.initialize()
        logger.info("Search service initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize search service: {e}")
        # Don't fail the application if search is unavailable
        pass
    
    # Initialize RAG services
    try:
        from src.core.config import settings
        if settings.enable_rag:
            from src.rag.rag_service import rag_service
            from src.rag.ingestion_service import ingestion_service
            
            await rag_service.initialize()
            logger.info("RAG service initialized successfully")
            
            await ingestion_service.initialize()
            logger.info("Ingestion service initialized successfully")
            
            # Initialize routing agent
            from src.agent.routing_agent import routing_agent
            await routing_agent.initialize()
            logger.info("Routing agent initialized successfully")
    
    except Exception as e:
        logger.error(f"Failed to initialize RAG services: {e}")
        # Don't fail the application if RAG is unavailable
        pass


async def shutdown_event():
    """Application shutdown event handler"""
    try:
        # Close Elasticsearch connection
        await ElasticsearchClient.close()
        logger.info("Elasticsearch connection closed")
        
        # Close external API client
        from src.ai.external_client import external_api_client
        await external_api_client.close()
        logger.info("External API client closed")
        
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


def setup_event_handlers(app: FastAPI):
    """Setup application event handlers"""
    app.add_event_handler("startup", startup_event)
    app.add_event_handler("shutdown", shutdown_event)