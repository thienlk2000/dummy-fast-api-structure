#!/usr/bin/env python3
"""
FastAPI router for Kafka management endpoints
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from fastapi.responses import JSONResponse
from typing import List, Dict, Any
import asyncio
import logging

from src.core.config import settings
from src.auth.dependencies import get_current_user
from src.blog.models import User
from .producer_service import BlogPostProducerService
from .consumer_service import BlogPostConsumerService
from .schemas import BlogPostMessage, ConsumerHealthCheck

router = APIRouter(prefix="/kafka", tags=["kafka"])
logger = logging.getLogger(__name__)

# Global instances
producer_service = BlogPostProducerService()
consumer_service = BlogPostConsumerService()


@router.get("/health")
async def get_kafka_health():
    """Get Kafka consumer health status"""
    try:
        health_status = consumer_service.get_health_status()
        return health_status
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=500, detail="Health check failed")


@router.post("/produce/blog-post")
async def produce_blog_post(
    blog_post_data: BlogPostMessage,
    current_user: User = Depends(get_current_user)
):
    """Produce a blog post message to Kafka topic"""
    try:
        # Set author_id from current user if not provided
        if not blog_post_data.author_id:
            blog_post_data.author_id = current_user.id
        
        message_key = f"blog_post_{blog_post_data.title}_{current_user.id}"
        
        await producer_service.send_blog_post_message(
            blog_post_data.dict(),
            message_key
        )
        
        return {
            "success": True,
            "message": "Blog post message sent to Kafka",
            "title": blog_post_data.title,
            "topic": settings.kafka_blog_topic
        }
        
    except Exception as e:
        logger.error(f"Failed to produce blog post message: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to send message: {str(e)}")


@router.post("/produce/bulk-blog-posts")
async def produce_bulk_blog_posts(
    blog_posts: List[BlogPostMessage],
    current_user: User = Depends(get_current_user)
):
    """Produce multiple blog post messages to Kafka topic"""
    try:
        # Set author_id for all posts if not provided
        messages = []
        for post in blog_posts:
            if not post.author_id:
                post.author_id = current_user.id
            messages.append(post.dict())
        
        await producer_service.send_bulk_messages(messages)
        
        return {
            "success": True,
            "message": f"Sent {len(messages)} blog post messages to Kafka",
            "count": len(messages),
            "topic": settings.kafka_blog_topic
        }
        
    except Exception as e:
        logger.error(f"Failed to produce bulk messages: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to send messages: {str(e)}")


@router.post("/consumer/start")
async def start_consumer(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    """Start the Kafka consumer in background"""
    try:
        if not settings.enable_kafka_consumer:
            raise HTTPException(status_code=400, detail="Kafka consumer is disabled")
        
        # Check if consumer is already running
        health = consumer_service.get_health_status()
        if health.get("kafka_consumer", {}).get("consumer_running", False):
            return {
                "success": False,
                "message": "Consumer is already running"
            }
        
        # Start consumer in background
        background_tasks.add_task(consumer_service.start_consuming)
        
        return {
            "success": True,
            "message": "Kafka consumer started in background",
            "topic": settings.kafka_blog_topic,
            "consumer_group": settings.kafka_consumer_group
        }
        
    except Exception as e:
        logger.error(f"Failed to start consumer: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to start consumer: {str(e)}")


@router.post("/consumer/stop")
async def stop_consumer(current_user: User = Depends(get_current_user)):
    """Stop the Kafka consumer"""
    try:
        await consumer_service.stop_consuming()
        
        return {
            "success": True,
            "message": "Kafka consumer stopped"
        }
        
    except Exception as e:
        logger.error(f"Failed to stop consumer: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to stop consumer: {str(e)}")


@router.get("/consumer/status")
async def get_consumer_status():
    """Get detailed consumer status"""
    try:
        health_status = consumer_service.get_health_status()
        
        return {
            "enabled": settings.enable_kafka_consumer,
            "topic": settings.kafka_blog_topic,
            "consumer_group": settings.kafka_consumer_group,
            "bootstrap_servers": settings.kafka_bootstrap_servers,
            "health": health_status
        }
        
    except Exception as e:
        logger.error(f"Failed to get consumer status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get status")


@router.get("/config")
async def get_kafka_config(current_user: User = Depends(get_current_user)):
    """Get Kafka configuration (admin only)"""
    try:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        config = {
            "enabled": settings.enable_kafka_consumer,
            "bootstrap_servers": settings.kafka_bootstrap_servers,
            "blog_topic": settings.kafka_blog_topic,
            "consumer_group": settings.kafka_consumer_group,
            "auto_offset_reset": settings.kafka_auto_offset_reset,
            "enable_auto_commit": settings.kafka_enable_auto_commit,
            "auto_commit_interval_ms": settings.kafka_auto_commit_interval_ms,
            "session_timeout_ms": settings.kafka_session_timeout_ms,
            "heartbeat_interval_ms": settings.kafka_heartbeat_interval_ms,
            "max_poll_records": settings.kafka_max_poll_records
        }
        
        return config
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get Kafka config: {e}")
        raise HTTPException(status_code=500, detail="Failed to get configuration")


@router.post("/test/sample-message")
async def send_sample_message(current_user: User = Depends(get_current_user)):
    """Send a sample blog post message for testing"""
    try:
        sample_message = BlogPostMessage(
            title="Sample Blog Post from Kafka",
            content="This is a sample blog post sent via Kafka for testing the consumer integration.",
            author_id=current_user.id,
            summary="A test message to verify Kafka integration",
            tags=["kafka", "test", "integration"],
            published=True,
            source="kafka_test_endpoint",
            metadata={"test": True, "created_by": current_user.username}
        )
        
        await producer_service.send_blog_post_message(
            sample_message.dict(),
            f"sample_test_{current_user.id}"
        )
        
        return {
            "success": True,
            "message": "Sample blog post message sent",
            "data": sample_message.dict()
        }
        
    except Exception as e:
        logger.error(f"Failed to send sample message: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to send sample: {str(e)}")


# Startup event to initialize services
@router.on_event("startup")
async def startup_kafka_services():
    """Initialize Kafka services on startup"""
    try:
        if settings.enable_kafka_consumer:
            logger.info("Initializing Kafka services...")
            producer_service.initialize()
            await consumer_service.initialize()
            logger.info("Kafka services initialized successfully")
        else:
            logger.info("Kafka consumer is disabled, skipping initialization")
            
    except Exception as e:
        logger.error(f"Failed to initialize Kafka services: {e}")


# Shutdown event to cleanup services
@router.on_event("shutdown")
async def shutdown_kafka_services():
    """Cleanup Kafka services on shutdown"""
    try:
        logger.info("Shutting down Kafka services...")
        producer_service.close()
        await consumer_service.stop_consuming()
        logger.info("Kafka services shutdown complete")
        
    except Exception as e:
        logger.error(f"Error during Kafka services shutdown: {e}")