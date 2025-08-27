#!/usr/bin/env python3
"""
Kafka client for consuming and producing messages
"""

import json
import logging
import asyncio
from typing import Dict, List, Optional, Callable, Any
from datetime import datetime
import signal
import sys

try:
    from kafka import KafkaConsumer, KafkaProducer
    from kafka.errors import KafkaError, CommitFailedError, KafkaTimeoutError
except ImportError:
    KafkaConsumer = None
    KafkaProducer = None
    KafkaError = Exception
    CommitFailedError = Exception
    KafkaTimeoutError = Exception

from .schemas import (
    BlogPostMessage, KafkaConsumerConfig, KafkaMessageMetadata,
    ProcessingError, ConsumerHealthCheck
)

logger = logging.getLogger(__name__)


class KafkaConsumerClient:
    """Kafka consumer client for blog posts"""
    
    def __init__(self, config: KafkaConsumerConfig):
        if KafkaConsumer is None:
            raise ImportError("kafka-python package is required for Kafka functionality")
            
        self.config = config
        self.consumer: Optional[KafkaConsumer] = None
        self.is_running = False
        self.message_handler: Optional[Callable] = None
        
        # Health tracking
        self.messages_processed = 0
        self.messages_failed = 0
        self.last_message_time: Optional[datetime] = None
        self.assigned_partitions: List[int] = []
        
        # Graceful shutdown
        self._shutdown_event = asyncio.Event()
        
    def setup_consumer(self) -> None:
        """Setup Kafka consumer with configuration"""
        try:
            self.consumer = KafkaConsumer(
                self.config.topic,
                bootstrap_servers=self.config.bootstrap_servers,
                group_id=self.config.group_id,
                auto_offset_reset=self.config.auto_offset_reset,
                enable_auto_commit=self.config.enable_auto_commit,
                auto_commit_interval_ms=self.config.auto_commit_interval_ms,
                session_timeout_ms=self.config.session_timeout_ms,
                heartbeat_interval_ms=self.config.heartbeat_interval_ms,
                max_poll_records=self.config.max_poll_records,
                value_deserializer=lambda x: json.loads(x.decode('utf-8')),
                key_deserializer=lambda x: x.decode('utf-8') if x else None
            )
            logger.info(f"Kafka consumer setup complete for topic: {self.config.topic}")
            
        except Exception as e:
            logger.error(f"Failed to setup Kafka consumer: {e}")
            raise
    
    def set_message_handler(self, handler: Callable[[BlogPostMessage, KafkaMessageMetadata], Any]) -> None:
        """Set the message processing handler"""
        self.message_handler = handler
    
    async def start_consuming(self) -> None:
        """Start consuming messages from Kafka"""
        if self.consumer is None:
            self.setup_consumer()
            
        if self.message_handler is None:
            raise ValueError("Message handler must be set before starting consumer")
        
        self.is_running = True
        logger.info("Starting Kafka consumer...")
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        try:
            # Get partition assignment
            self.consumer.poll(timeout_ms=1000)  # Initial poll to get assignment
            self.assigned_partitions = [tp.partition for tp in self.consumer.assignment()]
            logger.info(f"Assigned partitions: {self.assigned_partitions}")
            
            while self.is_running and not self._shutdown_event.is_set():
                try:
                    # Poll for messages
                    message_batch = self.consumer.poll(timeout_ms=1000)
                    
                    if not message_batch:
                        await asyncio.sleep(0.1)
                        continue
                    
                    # Process messages
                    await self._process_message_batch(message_batch)
                    
                    # Commit offsets if manual commit is enabled
                    if not self.config.enable_auto_commit:
                        try:
                            self.consumer.commit()
                        except CommitFailedError as e:
                            logger.error(f"Failed to commit offsets: {e}")
                    
                except KafkaTimeoutError:
                    logger.warning("Kafka polling timeout, retrying...")
                    continue
                except Exception as e:
                    logger.error(f"Error during message consumption: {e}")
                    await asyncio.sleep(1)
                    
        except Exception as e:
            logger.error(f"Consumer error: {e}")
            raise
        finally:
            await self.stop_consuming()
    
    async def _process_message_batch(self, message_batch: Dict) -> None:
        """Process a batch of messages"""
        for topic_partition, messages in message_batch.items():
            for message in messages:
                try:
                    await self._process_single_message(message)
                    self.messages_processed += 1
                    self.last_message_time = datetime.utcnow()
                    
                except Exception as e:
                    self.messages_failed += 1
                    logger.error(f"Failed to process message: {e}")
                    
                    # Handle failed message (could implement retry logic or dead letter queue)
                    await self._handle_processing_error(message, e)
    
    async def _process_single_message(self, message) -> None:
        """Process a single Kafka message"""
        try:
            # Parse message data
            blog_post_data = BlogPostMessage(**message.value)
            
            # Create metadata
            metadata = KafkaMessageMetadata(
                topic=message.topic,
                partition=message.partition,
                offset=message.offset,
                timestamp=datetime.fromtimestamp(message.timestamp / 1000),
                key=message.key,
                headers={k.decode(): v.decode() for k, v in (message.headers or [])}
            )
            
            # Call the message handler
            await self.message_handler(blog_post_data, metadata)
            
            logger.debug(f"Processed message from partition {message.partition}, offset {message.offset}")
            
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            raise
    
    async def _handle_processing_error(self, message, error: Exception) -> None:
        """Handle processing errors (retry, dead letter, etc.)"""
        error_details = ProcessingError(
            error_type=type(error).__name__,
            error_message=str(error),
            retry_count=0,  # Could implement retry tracking
            should_retry=True  # Could implement retry logic
        )
        
        logger.error(f"Processing error for message {message.offset}: {error_details.dict()}")
        
        # Here you could implement:
        # - Retry logic with exponential backoff
        # - Dead letter queue for failed messages
        # - Error metrics/monitoring
    
    async def stop_consuming(self) -> None:
        """Stop consuming messages gracefully"""
        logger.info("Stopping Kafka consumer...")
        self.is_running = False
        
        if self.consumer:
            try:
                self.consumer.close()
                logger.info("Kafka consumer closed successfully")
            except Exception as e:
                logger.error(f"Error closing Kafka consumer: {e}")
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self._shutdown_event.set()
        self.is_running = False
    
    def get_health_check(self) -> ConsumerHealthCheck:
        """Get consumer health status"""
        success_rate = 0.0
        total_messages = self.messages_processed + self.messages_failed
        if total_messages > 0:
            success_rate = self.messages_processed / total_messages
        
        # Get current lag (simplified - in production you'd query Kafka for actual lag)
        current_lag = None
        if self.consumer:
            try:
                # This is a simplified lag calculation
                current_lag = 0  # Would need actual implementation
            except Exception:
                pass
        
        return ConsumerHealthCheck(
            is_healthy=self.is_running and self.consumer is not None,
            consumer_running=self.is_running,
            last_message_time=self.last_message_time,
            messages_processed=self.messages_processed,
            messages_failed=self.messages_failed,
            success_rate=success_rate,
            current_lag=current_lag,
            assigned_partitions=self.assigned_partitions
        )


class KafkaProducerClient:
    """Kafka producer client for sending messages"""
    
    def __init__(self, bootstrap_servers: List[str]):
        if KafkaProducer is None:
            raise ImportError("kafka-python package is required for Kafka functionality")
            
        self.bootstrap_servers = bootstrap_servers
        self.producer: Optional[KafkaProducer] = None
        
    def setup_producer(self) -> None:
        """Setup Kafka producer"""
        try:
            self.producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda x: json.dumps(x, default=str).encode('utf-8'),
                key_serializer=lambda x: x.encode('utf-8') if x else None,
                acks='all',  # Wait for all replicas to acknowledge
                retries=3,
                retry_backoff_ms=100,
                batch_size=16384,
                linger_ms=10,  # Small delay to batch messages
                compression_type='gzip'
            )
            logger.info("Kafka producer setup complete")
            
        except Exception as e:
            logger.error(f"Failed to setup Kafka producer: {e}")
            raise
    
    async def send_message(self, topic: str, message: Dict[str, Any], key: Optional[str] = None) -> None:
        """Send a message to Kafka topic"""
        if self.producer is None:
            self.setup_producer()
        
        try:
            future = self.producer.send(topic, value=message, key=key)
            record_metadata = future.get(timeout=10)
            logger.debug(f"Message sent to {record_metadata.topic} partition {record_metadata.partition} offset {record_metadata.offset}")
            
        except KafkaTimeoutError:
            logger.error("Kafka send timeout")
            raise
        except Exception as e:
            logger.error(f"Failed to send message to Kafka: {e}")
            raise
    
    def close(self) -> None:
        """Close the producer"""
        if self.producer:
            self.producer.close()
            logger.info("Kafka producer closed")