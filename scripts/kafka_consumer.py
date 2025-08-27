#!/usr/bin/env python3
"""
Standalone Kafka consumer script for blog posts
Run this script to start consuming blog post messages from Kafka
"""

import sys
import os
import asyncio
import logging
from pathlib import Path

# Add the src directory to the Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from src.kafka.consumer_service import run_consumer


def setup_logging():
    """Setup logging configuration"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('logs/kafka_consumer.log', mode='a')
        ]
    )
    
    # Set specific loggers to appropriate levels
    logging.getLogger('kafka').setLevel(logging.WARNING)
    logging.getLogger('elasticsearch').setLevel(logging.WARNING)


async def main():
    """Main entry point for the Kafka consumer"""
    print("Starting FastAPI Blog Kafka Consumer...")
    print("Press Ctrl+C to stop the consumer")
    
    setup_logging()
    logger = logging.getLogger(__name__)
    
    try:
        await run_consumer()
    except KeyboardInterrupt:
        logger.info("Consumer stopped by user")
    except Exception as e:
        logger.error(f"Consumer failed with error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    # Create logs directory if it doesn't exist
    os.makedirs("logs", exist_ok=True)
    
    # Run the consumer
    asyncio.run(main())