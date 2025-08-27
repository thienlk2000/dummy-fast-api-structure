#!/usr/bin/env python3
"""
Kafka consumer service for processing blog post messages
"""

import logging
import asyncio
from typing import Optional
from datetime import datetime
import time

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from src.core.config import settings
from src.core.database import SessionLocal
from src.blog.service import BlogService
from src.blog.models import User, Category
from src.blog.schemas import BlogPostCreate
from src.search.service import SearchService
from src.ai.service import AIService
from src.rag.ingestion_service import IngestionService
from .client import KafkaConsumerClient
from .schemas import (
    BlogPostMessage, KafkaConsumerConfig, KafkaMessageMetadata,
    BlogPostProcessingResult
)

logger = logging.getLogger(__name__)


class BlogPostConsumerService:
    """Service for consuming and processing blog post messages from Kafka"""
    
    def __init__(self):
        self.consumer_client: Optional[KafkaConsumerClient] = None
        self.blog_service: Optional[BlogService] = None
        self.search_service: Optional[SearchService] = None
        self.ai_service: Optional[AIService] = None
        self.ingestion_service: Optional[IngestionService] = None
        self.is_initialized = False
    
    async def initialize(self) -> None:
        """Initialize all services and dependencies"""
        if self.is_initialized:
            return
            
        try:
            # Setup Kafka consumer
            consumer_config = KafkaConsumerConfig(
                bootstrap_servers=settings.kafka_bootstrap_servers,
                group_id=settings.kafka_consumer_group,
                topic=settings.kafka_blog_topic,
                auto_offset_reset=settings.kafka_auto_offset_reset,
                enable_auto_commit=settings.kafka_enable_auto_commit,
                auto_commit_interval_ms=settings.kafka_auto_commit_interval_ms,
                session_timeout_ms=settings.kafka_session_timeout_ms,
                heartbeat_interval_ms=settings.kafka_heartbeat_interval_ms,
                max_poll_records=settings.kafka_max_poll_records
            )
            
            self.consumer_client = KafkaConsumerClient(consumer_config)
            self.consumer_client.set_message_handler(self.process_blog_post_message)
            
            # Initialize services
            self.blog_service = BlogService()
            
            # Initialize optional services based on configuration
            if hasattr(settings, 'elasticsearch_url'):
                try:
                    self.search_service = SearchService()
                    logger.info("Search service initialized")
                except Exception as e:
                    logger.warning(f"Failed to initialize search service: {e}")
            
            if settings.enable_ai_categorization:
                try:
                    self.ai_service = AIService()
                    logger.info("AI service initialized")
                except Exception as e:
                    logger.warning(f"Failed to initialize AI service: {e}")
            
            if settings.enable_rag:
                try:
                    self.ingestion_service = IngestionService()
                    logger.info("RAG ingestion service initialized")
                except Exception as e:
                    logger.warning(f"Failed to initialize RAG ingestion service: {e}")
            
            self.is_initialized = True
            logger.info("Blog post consumer service initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize consumer service: {e}")
            raise
    
    async def start_consuming(self) -> None:
        """Start consuming messages from Kafka"""
        if not self.is_initialized:
            await self.initialize()
        
        if not settings.enable_kafka_consumer:
            logger.warning("Kafka consumer is disabled in configuration")
            return
        
        logger.info("Starting blog post message consumption...")
        await self.consumer_client.start_consuming()
    
    async def stop_consuming(self) -> None:
        """Stop consuming messages"""
        if self.consumer_client:
            await self.consumer_client.stop_consuming()
        logger.info("Blog post consumer service stopped")
    
    async def process_blog_post_message(
        self, 
        message: BlogPostMessage, 
        metadata: KafkaMessageMetadata
    ) -> BlogPostProcessingResult:
        """Process a single blog post message"""
        start_time = time.time()
        result = BlogPostProcessingResult(success=False)
        
        db: Optional[Session] = None
        
        try:
            logger.info(f"Processing blog post message: {message.title}")
            
            # Get database session
            db = SessionLocal()
            
            # Validate author exists
            author = db.query(User).filter(User.id == message.author_id).first()
            if not author:
                raise ValueError(f"Author with ID {message.author_id} not found")
            
            # Process category
            category_id = None
            category_name = None
            if message.category_id:
                category = db.query(Category).filter(Category.id == message.category_id).first()
                if category:
                    category_id = category.id
                    category_name = category.name
            
            # AI-powered enhancements
            final_tags = message.tags or []
            ai_categorized = False
            tags_suggested = False
            
            if self.ai_service and settings.enable_ai_categorization:
                try:
                    # AI category analysis if no category provided
                    if not category_id:
                        category_analysis = await self.ai_service.analyze_category({
                            "title": message.title,
                            "content": message.content,
                            "existing_categories": [c.name for c in db.query(Category).all()]
                        })
                        
                        if category_analysis.primary_category:
                            # Find or create category
                            category = db.query(Category).filter(
                                Category.name == category_analysis.primary_category
                            ).first()
                            
                            if not category:
                                category = Category(
                                    name=category_analysis.primary_category,
                                    description=f"Auto-created from AI analysis"
                                )
                                db.add(category)
                                db.flush()
                            
                            category_id = category.id
                            category_name = category.name
                            ai_categorized = True
                    
                    # AI tag suggestions
                    tag_suggestions = await self.ai_service.suggest_tags({
                        "title": message.title,
                        "content": message.content,
                        "existing_tags": final_tags
                    })
                    
                    if tag_suggestions.suggested_tags:
                        # Merge with existing tags, avoiding duplicates
                        final_tags = list(set(final_tags + tag_suggestions.suggested_tags))
                        tags_suggested = True
                        
                except Exception as e:
                    logger.warning(f"AI processing failed: {e}")
            
            # Create blog post
            blog_post_data = BlogPostCreate(
                title=message.title,
                content=message.content,
                summary=message.summary,
                slug=message.slug,
                category_id=category_id,
                tags=final_tags,
                meta_description=message.meta_description,
                featured_image=message.featured_image,
                published=message.published
            )
            
            # Save to database
            blog_post = await self.blog_service.create_post(
                post_data=blog_post_data,
                author_id=message.author_id,
                db=db
            )
            
            result.blog_post_id = blog_post.id
            result.ai_categorized = ai_categorized
            result.tags_suggested = tags_suggested
            result.category_name = category_name
            result.final_tags = final_tags
            
            logger.info(f"Blog post created with ID: {blog_post.id}")
            
            # Index in Elasticsearch
            if self.search_service:
                try:
                    await self.search_service.index_blog_post({
                        "id": blog_post.id,
                        "title": blog_post.title,
                        "content": blog_post.content,
                        "summary": blog_post.summary,
                        "tags": final_tags,
                        "category": category_name,
                        "author": author.username,
                        "created_at": blog_post.created_at,
                        "updated_at": blog_post.updated_at,
                        "published": blog_post.published
                    })
                    result.elasticsearch_indexed = True
                    logger.info(f"Blog post {blog_post.id} indexed in Elasticsearch")
                    
                except Exception as e:
                    logger.error(f"Failed to index in Elasticsearch: {e}")
            
            # Ingest into RAG system
            if self.ingestion_service and settings.enable_rag:
                try:
                    ingest_request = {
                        "document_id": str(blog_post.id),
                        "title": blog_post.title,
                        "content": blog_post.content,
                        "metadata": {
                            "author": author.username,
                            "category": category_name,
                            "tags": final_tags,
                            "published": blog_post.published,
                            "created_at": blog_post.created_at.isoformat(),
                            "source": "kafka_consumer"
                        }
                    }
                    
                    ingest_response = await self.ingestion_service.ingest_document(ingest_request)
                    result.rag_ingested = ingest_response.success
                    logger.info(f"Blog post {blog_post.id} ingested into RAG system")
                    
                except Exception as e:
                    logger.error(f"Failed to ingest into RAG system: {e}")
            
            # Commit database transaction
            db.commit()
            result.success = True
            
        except Exception as e:
            logger.error(f"Error processing blog post message: {e}")
            result.error_message = str(e)
            
            if db:
                db.rollback()
            
        finally:
            if db:
                db.close()
            
            result.processing_time = time.time() - start_time
            
            # Log processing result
            logger.info(
                f"Message processing completed - Success: {result.success}, "
                f"Time: {result.processing_time:.2f}s, "
                f"DB ID: {result.blog_post_id}, "
                f"ES Indexed: {result.elasticsearch_indexed}, "
                f"RAG Ingested: {result.rag_ingested}"
            )
        
        return result
    
    def get_health_status(self) -> dict:
        """Get consumer service health status"""
        health_data = {
            "service_initialized": self.is_initialized,
            "kafka_consumer": None,
            "blog_service": self.blog_service is not None,
            "search_service": self.search_service is not None,
            "ai_service": self.ai_service is not None,
            "rag_service": self.ingestion_service is not None
        }
        
        if self.consumer_client:
            consumer_health = self.consumer_client.get_health_check()
            health_data["kafka_consumer"] = consumer_health.dict()
        
        return health_data


# Standalone function to run the consumer
async def run_consumer():
    """Run the Kafka consumer service"""
    consumer_service = BlogPostConsumerService()
    
    try:
        await consumer_service.start_consuming()
    except KeyboardInterrupt:
        logger.info("Received interrupt signal, shutting down...")
    except Exception as e:
        logger.error(f"Consumer service error: {e}")
    finally:
        await consumer_service.stop_consuming()


if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run the consumer
    asyncio.run(run_consumer())