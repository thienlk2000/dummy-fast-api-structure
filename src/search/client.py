from typing import Optional
from elasticsearch import AsyncElasticsearch
from src.core.config import settings
import logging

logger = logging.getLogger(__name__)


class ElasticsearchClient:
    _instance: Optional[AsyncElasticsearch] = None
    
    @classmethod
    def get_client(cls) -> AsyncElasticsearch:
        """Get singleton Elasticsearch client instance"""
        if cls._instance is None:
            cls._instance = cls._create_client()
        return cls._instance
    
    @classmethod
    def _create_client(cls) -> AsyncElasticsearch:
        """Create Elasticsearch client with configuration"""
        client_config = {
            "hosts": [settings.elasticsearch_url],
            "verify_certs": False,  # Set to True in production with proper certs
        }
        
        # Add authentication if provided
        if settings.elasticsearch_username and settings.elasticsearch_password:
            client_config["http_auth"] = (
                settings.elasticsearch_username,
                settings.elasticsearch_password
            )
        
        return AsyncElasticsearch(**client_config)
    
    @classmethod
    async def close(cls):
        """Close the Elasticsearch connection"""
        if cls._instance:
            await cls._instance.close()
            cls._instance = None
    
    @classmethod
    async def health_check(cls) -> bool:
        """Check if Elasticsearch is healthy"""
        try:
            client = cls.get_client()
            health = await client.cluster.health()
            return health["status"] in ["green", "yellow"]
        except Exception as e:
            logger.error(f"Elasticsearch health check failed: {e}")
            return False
    
    @classmethod
    async def create_index_if_not_exists(cls, index_name: str, mapping: dict):
        """Create index if it doesn't exist"""
        try:
            client = cls.get_client()
            exists = await client.indices.exists(index=index_name)
            
            if not exists:
                await client.indices.create(
                    index=index_name,
                    body={
                        "mappings": mapping,
                        "settings": {
                            "number_of_shards": 1,
                            "number_of_replicas": 0,
                            "analysis": {
                                "analyzer": {
                                    "custom_text_analyzer": {
                                        "type": "custom",
                                        "tokenizer": "standard",
                                        "filter": [
                                            "lowercase",
                                            "stop",
                                            "snowball"
                                        ]
                                    }
                                }
                            }
                        }
                    }
                )
                logger.info(f"Created Elasticsearch index: {index_name}")
            else:
                logger.info(f"Elasticsearch index already exists: {index_name}")
                
        except Exception as e:
            logger.error(f"Failed to create index {index_name}: {e}")
            raise


# Convenience function to get client
def get_elasticsearch_client() -> AsyncElasticsearch:
    return ElasticsearchClient.get_client()