#!/usr/bin/env python3
"""
Sample Kafka producer script to send test blog post messages
Use this script to test the Kafka integration
"""

import sys
import os
import asyncio
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import List

# Add the src directory to the Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from src.kafka.producer_service import BlogPostProducerService
from src.kafka.schemas import BlogPostMessage


def setup_logging():
    """Setup logging configuration"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def create_sample_blog_posts() -> List[BlogPostMessage]:
    """Create sample blog post messages"""
    sample_posts = [
        {
            "title": "Getting Started with FastAPI",
            "content": """
            FastAPI is a modern, fast web framework for building APIs with Python 3.7+ based on standard Python type hints.
            
            Key features:
            - Fast performance
            - Easy to use
            - Automatic API documentation
            - Type hints support
            - Async support
            """,
            "author_id": 1,
            "summary": "An introduction to FastAPI and its key features",
            "tags": ["fastapi", "python", "web-development", "api"],
            "published": True,
            "source": "kafka_sample_producer",
            "metadata": {
                "difficulty": "beginner",
                "estimated_reading_time": "5 minutes"
            }
        },
        {
            "title": "Building Scalable Applications with Kafka",
            "content": """
            Apache Kafka is a distributed streaming platform that can handle trillions of events per day.
            
            Use cases:
            - Real-time data streaming
            - Message queuing
            - Event sourcing
            - Log aggregation
            
            This post will cover how to integrate Kafka with Python applications.
            """,
            "author_id": 1,
            "summary": "Learn how to build scalable applications using Apache Kafka",
            "tags": ["kafka", "streaming", "scalability", "python", "architecture"],
            "published": True,
            "source": "kafka_sample_producer",
            "metadata": {
                "difficulty": "intermediate",
                "estimated_reading_time": "8 minutes"
            }
        },
        {
            "title": "Machine Learning with RAG Systems",
            "content": """
            Retrieval Augmented Generation (RAG) combines the power of large language models with external knowledge bases.
            
            Components of a RAG system:
            1. Document ingestion and chunking
            2. Vector embedding generation
            3. Similarity search
            4. Context retrieval
            5. Answer generation
            
            This architecture enables more accurate and contextual AI responses.
            """,
            "author_id": 1,
            "summary": "Understanding RAG systems and their implementation",
            "tags": ["machine-learning", "rag", "llm", "ai", "vector-search"],
            "published": False,  # Draft post
            "source": "kafka_sample_producer",
            "metadata": {
                "difficulty": "advanced",
                "estimated_reading_time": "12 minutes"
            }
        },
        {
            "title": "Elasticsearch for Full-Text Search",
            "content": """
            Elasticsearch is a distributed search engine built on Apache Lucene. It provides real-time search capabilities
            and can handle large amounts of data efficiently.
            
            Key concepts:
            - Indices and documents
            - Mapping and analyzers
            - Query DSL
            - Aggregations
            - Clustering and sharding
            
            Learn how to integrate Elasticsearch with your web applications for powerful search functionality.
            """,
            "author_id": 1,
            "summary": "Implementing full-text search with Elasticsearch",
            "tags": ["elasticsearch", "search", "lucene", "indexing", "database"],
            "published": True,
            "source": "kafka_sample_producer",
            "metadata": {
                "difficulty": "intermediate",
                "estimated_reading_time": "10 minutes"
            }
        }
    ]
    
    return [BlogPostMessage(**post) for post in sample_posts]


async def send_sample_messages():
    """Send sample blog post messages to Kafka"""
    logger = logging.getLogger(__name__)
    
    try:
        # Initialize producer
        producer_service = BlogPostProducerService()
        producer_service.initialize()
        
        # Create sample messages
        sample_posts = create_sample_blog_posts()
        
        logger.info(f"Sending {len(sample_posts)} sample blog post messages...")
        
        # Send messages one by one
        for i, post in enumerate(sample_posts, 1):
            try:
                message_key = f"sample_post_{i}_{datetime.utcnow().timestamp()}"
                await producer_service.send_blog_post_message(
                    post.dict(),
                    message_key
                )
                logger.info(f"Sent message {i}/{len(sample_posts)}: '{post.title}'")
                
                # Small delay between messages
                await asyncio.sleep(1)
                
            except Exception as e:
                logger.error(f"Failed to send message {i}: {e}")
                continue
        
        logger.info("All sample messages sent successfully!")
        
        # Close producer
        producer_service.close()
        
    except Exception as e:
        logger.error(f"Producer failed: {e}")
        raise


async def send_bulk_messages():
    """Send all messages in bulk"""
    logger = logging.getLogger(__name__)
    
    try:
        # Initialize producer
        producer_service = BlogPostProducerService()
        producer_service.initialize()
        
        # Create sample messages
        sample_posts = create_sample_blog_posts()
        messages = [post.dict() for post in sample_posts]
        
        logger.info(f"Sending {len(messages)} messages in bulk...")
        
        await producer_service.send_bulk_messages(messages)
        
        logger.info("Bulk messages sent successfully!")
        
        # Close producer
        producer_service.close()
        
    except Exception as e:
        logger.error(f"Bulk producer failed: {e}")
        raise


async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Send sample blog post messages to Kafka")
    parser.add_argument(
        "--mode",
        choices=["single", "bulk"],
        default="single",
        help="Send messages individually or in bulk"
    )
    
    args = parser.parse_args()
    
    print(f"FastAPI Blog Kafka Producer - {args.mode.title()} Mode")
    print("=" * 50)
    
    setup_logging()
    
    try:
        if args.mode == "bulk":
            await send_bulk_messages()
        else:
            await send_sample_messages()
            
        print("\nProducer completed successfully!")
        
    except KeyboardInterrupt:
        print("\nProducer stopped by user")
    except Exception as e:
        print(f"\nProducer failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())