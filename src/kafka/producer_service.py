#!/usr/bin/env python3
"""
Kafka producer service for sending blog post messages
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime

from src.core.config import settings
from .client import KafkaProducerClient
from .schemas import BlogPostMessage

logger = logging.getLogger(__name__)


class BlogPostProducerService:
    """Service for producing blog post messages to Kafka"""
    
    def __init__(self):
        self.producer_client: Optional[KafkaProducerClient] = None
        self.is_initialized = False
    
    def initialize(self) -> None:
        """Initialize the producer client"""
        if self.is_initialized:
            return
        
        try:
            self.producer_client = KafkaProducerClient(settings.kafka_bootstrap_servers)
            self.producer_client.setup_producer()
            self.is_initialized = True
            logger.info("Blog post producer service initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize producer service: {e}")
            raise
    
    async def send_blog_post_message(
        self, 
        blog_post_data: Dict[str, Any],
        message_key: Optional[str] = None
    ) -> None:
        """Send a blog post message to Kafka"""
        if not self.is_initialized:
            self.initialize()
        
        try:
            # Validate and serialize message
            blog_message = BlogPostMessage(**blog_post_data)
            message_dict = blog_message.dict()
            
            # Add processing metadata
            message_dict["_kafka_metadata"] = {
                "sent_at": datetime.utcnow().isoformat(),
                "producer": "fastapi-blog-producer"
            }
            
            # Send to Kafka
            await self.producer_client.send_message(
                topic=settings.kafka_blog_topic,
                message=message_dict,
                key=message_key
            )
            
            logger.info(f"Blog post message sent: {blog_message.title}")
            
        except Exception as e:
            logger.error(f"Failed to send blog post message: {e}")
            raise
    
    async def send_bulk_messages(self, messages: list[Dict[str, Any]]) -> None:
        """Send multiple blog post messages"""
        if not self.is_initialized:
            self.initialize()
        
        for i, message_data in enumerate(messages):
            try:
                message_key = f"bulk_message_{i}_{datetime.utcnow().timestamp()}"
                await self.send_blog_post_message(message_data, message_key)
                
            except Exception as e:
                logger.error(f"Failed to send bulk message {i}: {e}")
                continue
        
        logger.info(f"Sent {len(messages)} bulk messages")
    
    def close(self) -> None:
        """Close the producer client"""
        if self.producer_client:
            self.producer_client.close()
            logger.info("Producer service closed")