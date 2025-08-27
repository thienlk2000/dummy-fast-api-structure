#!/usr/bin/env python3
"""
Kafka message schemas for blog data
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class BlogPostMessage(BaseModel):
    """Schema for blog post messages from Kafka"""
    
    # Required fields
    title: str = Field(..., description="Blog post title")
    content: str = Field(..., description="Blog post content")
    author_id: int = Field(..., description="Author user ID")
    
    # Optional fields with defaults
    summary: Optional[str] = Field(None, description="Blog post summary")
    slug: Optional[str] = Field(None, description="URL slug for the post")
    category_id: Optional[int] = Field(None, description="Category ID")
    tags: Optional[List[str]] = Field(default_factory=list, description="Post tags")
    meta_description: Optional[str] = Field(None, description="SEO meta description")
    featured_image: Optional[str] = Field(None, description="Featured image URL")
    published: bool = Field(default=False, description="Whether post is published")
    
    # Metadata
    external_id: Optional[str] = Field(None, description="External system ID")
    source: Optional[str] = Field(None, description="Source system")
    created_at: Optional[datetime] = Field(None, description="Creation timestamp")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metadata")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class BlogPostProcessingResult(BaseModel):
    """Result of processing a blog post message"""
    
    success: bool = Field(..., description="Whether processing succeeded")
    blog_post_id: Optional[int] = Field(None, description="Created blog post ID")
    elasticsearch_indexed: bool = Field(default=False, description="Whether indexed in Elasticsearch")
    rag_ingested: bool = Field(default=False, description="Whether ingested into RAG system")
    error_message: Optional[str] = Field(None, description="Error message if failed")
    processing_time: Optional[float] = Field(None, description="Processing time in seconds")
    
    # Details about what was processed
    ai_categorized: bool = Field(default=False, description="Whether AI categorization was applied")
    tags_suggested: bool = Field(default=False, description="Whether AI tag suggestions were used")
    category_name: Optional[str] = Field(None, description="Final category name")
    final_tags: Optional[List[str]] = Field(None, description="Final tags applied")


class KafkaConsumerConfig(BaseModel):
    """Configuration for Kafka consumer"""
    
    bootstrap_servers: List[str] = Field(..., description="Kafka bootstrap servers")
    group_id: str = Field(..., description="Consumer group ID")
    topic: str = Field(..., description="Topic to consume from")
    auto_offset_reset: str = Field(default="earliest", description="Offset reset strategy")
    enable_auto_commit: bool = Field(default=True, description="Enable auto commit")
    auto_commit_interval_ms: int = Field(default=1000, description="Auto commit interval")
    session_timeout_ms: int = Field(default=30000, description="Session timeout")
    heartbeat_interval_ms: int = Field(default=10000, description="Heartbeat interval")
    max_poll_records: int = Field(default=100, description="Max records per poll")


class KafkaMessageMetadata(BaseModel):
    """Metadata for Kafka message processing"""
    
    topic: str = Field(..., description="Kafka topic")
    partition: int = Field(..., description="Kafka partition")
    offset: int = Field(..., description="Message offset")
    timestamp: datetime = Field(..., description="Message timestamp")
    key: Optional[str] = Field(None, description="Message key")
    headers: Optional[Dict[str, str]] = Field(default_factory=dict, description="Message headers")


class ProcessingError(BaseModel):
    """Error details for failed message processing"""
    
    error_type: str = Field(..., description="Type of error")
    error_message: str = Field(..., description="Error message")
    stack_trace: Optional[str] = Field(None, description="Stack trace")
    retry_count: int = Field(default=0, description="Number of retries attempted")
    max_retries: int = Field(default=3, description="Maximum retry attempts")
    should_retry: bool = Field(default=True, description="Whether to retry processing")
    dead_letter_topic: Optional[str] = Field(None, description="Dead letter topic for failed messages")


class ConsumerHealthCheck(BaseModel):
    """Health check status for Kafka consumer"""
    
    is_healthy: bool = Field(..., description="Overall health status")
    consumer_running: bool = Field(..., description="Whether consumer is running")
    last_message_time: Optional[datetime] = Field(None, description="Last message processed time")
    messages_processed: int = Field(default=0, description="Total messages processed")
    messages_failed: int = Field(default=0, description="Total messages failed")
    success_rate: float = Field(default=0.0, description="Processing success rate")
    current_lag: Optional[int] = Field(None, description="Current consumer lag")
    assigned_partitions: Optional[List[int]] = Field(None, description="Currently assigned partitions")