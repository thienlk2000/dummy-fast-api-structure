# Kafka Integration for FastAPI Blog Application

This document describes the Kafka integration that enables real-time blog post processing and ingestion.

## Overview

The Kafka integration allows the FastAPI blog application to:
- Consume blog post messages from Kafka topics
- Automatically save posts to the database
- Index posts in Elasticsearch for search
- Ingest posts into the RAG system for AI chat
- Apply AI-powered categorization and tagging

## Architecture

```
Kafka Topic (blog-posts)
        ↓
  Kafka Consumer
        ↓
  Blog Post Processing
    ↓    ↓    ↓
Database  ES  RAG
```

## Components

### 1. Kafka Client (`src/kafka/client.py`)
- **KafkaConsumerClient**: Handles message consumption with error handling and graceful shutdown
- **KafkaProducerClient**: Sends messages to Kafka topics

### 2. Consumer Service (`src/kafka/consumer_service.py`)
- **BlogPostConsumerService**: Main service that processes blog post messages
- Integrates with all application services (blog, search, AI, RAG)
- Handles transaction management and error recovery

### 3. Producer Service (`src/kafka/producer_service.py`)
- **BlogPostProducerService**: Utility for sending blog post messages
- Supports both single and bulk message sending

### 4. Schemas (`src/kafka/schemas.py`)
- **BlogPostMessage**: Pydantic schema for blog post messages
- **KafkaConsumerConfig**: Consumer configuration
- Various health check and metadata schemas

### 5. API Router (`src/kafka/router.py`)
- REST endpoints for Kafka management
- Health monitoring and status endpoints
- Producer testing endpoints

## Configuration

Add these settings to your `.env` file:

```env
# Kafka Settings
KAFKA_BOOTSTRAP_SERVERS=["localhost:9092"]
KAFKA_BLOG_TOPIC=blog-posts
KAFKA_CONSUMER_GROUP=fastapi-blog-consumer
KAFKA_AUTO_OFFSET_RESET=earliest
KAFKA_ENABLE_AUTO_COMMIT=true
KAFKA_AUTO_COMMIT_INTERVAL_MS=1000
KAFKA_SESSION_TIMEOUT_MS=30000
KAFKA_HEARTBEAT_INTERVAL_MS=10000
KAFKA_MAX_POLL_RECORDS=100
ENABLE_KAFKA_CONSUMER=true
```

## Setup and Usage

### 1. Start Kafka with Docker

```bash
# Start Kafka, Zookeeper, and Kafka UI
make kafka-setup

# Or manually:
docker-compose -f docker/kafka-compose.yml up -d
```

This will start:
- **Kafka**: Port 9092
- **Zookeeper**: Port 2181  
- **Kafka UI**: http://localhost:8080 (for monitoring)
- **Schema Registry**: Port 8081

### 2. Install Dependencies

```bash
pip install kafka-python aiokafka
# Or use requirements.txt
pip install -r requirements.txt
```

### 3. Run the Consumer

#### Option A: Standalone Consumer Script
```bash
make kafka-consumer
# Or directly:
python scripts/kafka_consumer.py
```

#### Option B: Via FastAPI Application
```bash
# Start the main application
make run-dev

# In another terminal, start consumer via API
curl -X POST "http://localhost:8000/api/v1/kafka/consumer/start"
```

### 4. Send Test Messages

```bash
# Send sample messages individually
make kafka-producer-sample

# Send messages in bulk
make kafka-producer-bulk

# Or via API
curl -X POST "http://localhost:8000/api/v1/kafka/test/sample-message" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## Message Format

Blog post messages should follow this JSON schema:

```json
{
  "title": "Your Blog Post Title",
  "content": "Full blog post content here...",
  "author_id": 1,
  "summary": "Optional summary",
  "slug": "optional-url-slug",
  "category_id": null,
  "tags": ["tag1", "tag2"],
  "meta_description": "SEO description",
  "featured_image": "https://example.com/image.jpg",
  "published": true,
  "external_id": "external-system-id",
  "source": "source-system-name",
  "created_at": "2023-01-01T12:00:00Z",
  "metadata": {
    "custom_field": "value"
  }
}
```

## Processing Pipeline

When a message is received, the consumer:

1. **Validates** the message against the BlogPostMessage schema
2. **Checks** that the author exists in the database
3. **Applies AI categorization** (if enabled and no category provided)
4. **Suggests tags** using AI (if enabled)
5. **Saves** the blog post to the database
6. **Indexes** the post in Elasticsearch for search
7. **Ingests** the post into the RAG system for AI chat
8. **Commits** the database transaction
9. **Returns** processing results

## Error Handling

The consumer implements several error handling strategies:

- **Retry Logic**: Failed messages can be retried with exponential backoff
- **Dead Letter Queue**: Messages that fail repeatedly can be sent to a dead letter topic
- **Transaction Rollback**: Database changes are rolled back on errors
- **Graceful Shutdown**: Consumer shuts down cleanly on SIGINT/SIGTERM
- **Health Monitoring**: Continuous monitoring of consumer health and performance

## API Endpoints

### Consumer Management
- `GET /api/v1/kafka/health` - Consumer health status
- `POST /api/v1/kafka/consumer/start` - Start consumer in background
- `POST /api/v1/kafka/consumer/stop` - Stop consumer
- `GET /api/v1/kafka/consumer/status` - Detailed consumer status

### Message Production
- `POST /api/v1/kafka/produce/blog-post` - Send single message
- `POST /api/v1/kafka/produce/bulk-blog-posts` - Send multiple messages
- `POST /api/v1/kafka/test/sample-message` - Send test message

### Configuration
- `GET /api/v1/kafka/config` - Get Kafka configuration (admin only)

## Monitoring

### Health Checks
The consumer provides detailed health information:

```json
{
  "service_initialized": true,
  "kafka_consumer": {
    "is_healthy": true,
    "consumer_running": true,
    "messages_processed": 150,
    "messages_failed": 2,
    "success_rate": 0.98,
    "last_message_time": "2023-01-01T12:30:00Z"
  },
  "blog_service": true,
  "search_service": true,
  "ai_service": true,
  "rag_service": true
}
```

### Kafka UI
Access the Kafka UI at http://localhost:8080 to monitor:
- Topics and partitions
- Consumer groups and lag
- Message throughput
- Broker health

## Production Considerations

### Security
- Use SASL/SCRAM or mTLS for authentication
- Configure network policies and firewalls
- Use Schema Registry for message validation

### Performance
- Tune consumer configuration based on throughput needs
- Consider partition strategy for scaling
- Monitor consumer lag and adjust resources

### Reliability
- Set up monitoring and alerting
- Implement proper error handling and dead letter queues
- Use multiple replicas for fault tolerance
- Regular backup of consumer offsets

### Scaling
- Multiple consumer instances can share the same consumer group
- Increase topic partitions for parallel processing
- Use load balancing for producer instances

## Troubleshooting

### Common Issues

1. **Consumer Not Starting**
   - Check Kafka connectivity: `telnet localhost 9092`
   - Verify topic exists: Use Kafka UI or CLI tools
   - Check configuration in `.env` file

2. **Messages Not Being Processed**
   - Check consumer group lag in Kafka UI
   - Verify message format matches schema
   - Check application logs for errors

3. **Database/Elasticsearch Errors**
   - Ensure services are running and accessible
   - Check authentication and permissions
   - Verify database schema is up to date

4. **Performance Issues**
   - Monitor consumer lag
   - Check database query performance
   - Tune consumer configuration parameters

### Debugging Commands

```bash
# Check Kafka container status
docker ps | grep kafka

# View consumer logs
docker logs fastapi-blog-kafka

# Test Kafka connectivity
kafka-console-producer --bootstrap-server localhost:9092 --topic blog-posts
kafka-console-consumer --bootstrap-server localhost:9092 --topic blog-posts --from-beginning

# Check consumer group status
kafka-consumer-groups --bootstrap-server localhost:9092 --describe --group fastapi-blog-consumer
```

## Development

### Running Tests
```bash
# Test Kafka integration
pytest tests/unit/test_kafka.py -v

# Test with actual Kafka instance
pytest tests/integration/test_kafka_integration.py -v
```

### Adding New Message Types
1. Define new schema in `schemas.py`
2. Add processing logic to consumer service
3. Create new producer methods
4. Add API endpoints if needed
5. Update documentation

## Migration Guide

If you're adding Kafka to an existing installation:

1. **Install Dependencies**: Update requirements.txt and reinstall
2. **Update Configuration**: Add Kafka settings to .env
3. **Start Kafka**: Use Docker Compose or existing Kafka cluster
4. **Create Topic**: The topic is auto-created, or create manually
5. **Test Integration**: Send sample messages to verify setup
6. **Monitor**: Use health endpoints and Kafka UI

This completes the Kafka integration setup for the FastAPI blog application!