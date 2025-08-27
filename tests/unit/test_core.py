import pytest
from unittest.mock import patch, Mock
from src.core.config import settings, Settings
from src.core.events import startup_event, shutdown_event


class TestConfig:
    """Test configuration settings"""
    
    def test_settings_initialization(self):
        """Test that settings are properly initialized"""
        assert settings.app_name is not None
        assert settings.app_version is not None
        assert isinstance(settings.debug, bool)
        assert isinstance(settings.allowed_origins, list)
    
    def test_database_settings(self):
        """Test database configuration"""
        assert hasattr(settings, 'database_url')
        # In test environment, should use test database
        assert 'test' in settings.database_url.lower() or 'sqlite' in settings.database_url.lower()
    
    def test_ai_settings(self):
        """Test AI/LLM settings"""
        assert hasattr(settings, 'llm_provider')
        assert hasattr(settings, 'llm_model')
        assert hasattr(settings, 'llm_max_tokens')
        assert hasattr(settings, 'llm_temperature')
        assert isinstance(settings.enable_ai_categorization, bool)
    
    def test_elasticsearch_settings(self):
        """Test Elasticsearch settings"""
        assert hasattr(settings, 'elasticsearch_url')
        assert hasattr(settings, 'elasticsearch_index_prefix')
        assert settings.elasticsearch_url.startswith('http')
    
    def test_rag_settings(self):
        """Test RAG/Vector database settings"""
        assert hasattr(settings, 'enable_rag')
        assert hasattr(settings, 'vector_db_type')
        assert hasattr(settings, 'embedding_model')
        assert hasattr(settings, 'chunk_size')
        assert hasattr(settings, 'chunk_overlap')
        assert isinstance(settings.rag_retrieval_k, int)
        assert settings.rag_retrieval_k > 0
    
    def test_external_api_settings(self):
        """Test external API settings"""
        assert hasattr(settings, 'enable_external_enrichment')
        assert hasattr(settings, 'max_external_requests_per_minute')
        assert hasattr(settings, 'content_api_timeout')
        assert settings.wikipedia_api_url.startswith('https')
        assert settings.github_api_url.startswith('https')
    
    def test_environment_override(self):
        """Test that environment variables can override settings"""
        with patch.dict('os.environ', {'APP_NAME': 'Test Override App'}):
            test_settings = Settings()
            assert test_settings.app_name == 'Test Override App'


class TestEvents:
    """Test application event handlers"""
    
    @pytest.mark.asyncio
    async def test_startup_event_success(self):
        """Test successful startup event"""
        with patch('src.search.service.blog_search_service.initialize') as mock_search_init, \
             patch('src.rag.rag_service.rag_service.initialize') as mock_rag_init, \
             patch('src.rag.ingestion_service.ingestion_service.initialize') as mock_ingestion_init, \
             patch('src.agent.routing_agent.routing_agent.initialize') as mock_agent_init:
            
            mock_search_init.return_value = None
            mock_rag_init.return_value = None
            mock_ingestion_init.return_value = None
            mock_agent_init.return_value = None
            
            # Should not raise an exception
            await startup_event()
            
            # Verify search service initialization was called
            mock_search_init.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_startup_event_with_search_failure(self):
        """Test startup event when search service fails"""
        with patch('src.search.service.blog_search_service.initialize') as mock_search_init:
            mock_search_init.side_effect = Exception("Search service unavailable")
            
            # Should not raise an exception (graceful degradation)
            await startup_event()
    
    @pytest.mark.asyncio
    async def test_startup_event_with_rag_disabled(self):
        """Test startup event when RAG is disabled"""
        with patch('src.search.service.blog_search_service.initialize') as mock_search_init, \
             patch('src.core.config.settings') as mock_settings:
            
            mock_settings.enable_rag = False
            mock_search_init.return_value = None
            
            await startup_event()
            
            mock_search_init.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_shutdown_event_success(self):
        """Test successful shutdown event"""
        with patch('src.search.client.ElasticsearchClient.close') as mock_es_close, \
             patch('src.ai.external_client.external_api_client.close') as mock_api_close:
            
            mock_es_close.return_value = None
            mock_api_close.return_value = None
            
            # Should not raise an exception
            await shutdown_event()
            
            mock_es_close.assert_called_once()
            mock_api_close.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_shutdown_event_with_failure(self):
        """Test shutdown event when cleanup fails"""
        with patch('src.search.client.ElasticsearchClient.close') as mock_es_close:
            mock_es_close.side_effect = Exception("Cleanup failed")
            
            # Should not raise an exception (graceful shutdown)
            await shutdown_event()


class TestSettings:
    """Test individual setting validations"""
    
    def test_chunk_size_validation(self):
        """Test that chunk size is reasonable"""
        assert settings.chunk_size > 0
        assert settings.chunk_size <= 10000  # Reasonable upper bound
    
    def test_chunk_overlap_validation(self):
        """Test that chunk overlap is less than chunk size"""
        assert settings.chunk_overlap >= 0
        assert settings.chunk_overlap < settings.chunk_size
    
    def test_retrieval_k_validation(self):
        """Test RAG retrieval k parameter"""
        assert settings.rag_retrieval_k > 0
        assert settings.rag_retrieval_k <= 50  # Reasonable upper bound
    
    def test_temperature_validation(self):
        """Test LLM temperature settings"""
        assert 0 <= settings.llm_temperature <= 2
        assert 0 <= settings.rag_temperature <= 2
    
    def test_token_limits_validation(self):
        """Test token limit settings"""
        assert settings.llm_max_tokens > 0
        assert settings.rag_max_tokens > 0
        assert settings.llm_max_tokens <= 4000  # Reasonable for most models
        assert settings.rag_max_tokens <= 4000
    
    def test_timeout_validation(self):
        """Test timeout settings"""
        assert settings.content_api_timeout > 0
        assert settings.content_api_timeout <= 300  # 5 minutes max
    
    def test_rate_limit_validation(self):
        """Test rate limiting settings"""
        assert settings.max_external_requests_per_minute > 0
        assert settings.max_external_requests_per_minute <= 1000  # Reasonable upper bound


class TestConfigurationEdgeCases:
    """Test edge cases and error conditions in configuration"""
    
    def test_missing_required_settings(self):
        """Test behavior when required settings are missing"""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(Exception):
                # Should raise an error for missing DATABASE_URL
                Settings()
    
    def test_invalid_boolean_settings(self):
        """Test handling of invalid boolean values"""
        with patch.dict('os.environ', {'DEBUG': 'invalid_boolean'}):
            test_settings = Settings()
            # Should handle gracefully, defaulting to False
            assert isinstance(test_settings.debug, bool)
    
    def test_invalid_integer_settings(self):
        """Test handling of invalid integer values"""
        with patch.dict('os.environ', {'LLM_MAX_TOKENS': 'not_a_number'}):
            with pytest.raises(Exception):
                Settings()
    
    def test_invalid_float_settings(self):
        """Test handling of invalid float values"""
        with patch.dict('os.environ', {'LLM_TEMPERATURE': 'not_a_float'}):
            with pytest.raises(Exception):
                Settings()
    
    def test_negative_values_handling(self):
        """Test handling of negative values for positive-only settings"""
        with patch.dict('os.environ', {'CHUNK_SIZE': '-100'}):
            test_settings = Settings()
            # Should either raise error or use default positive value
            assert test_settings.chunk_size > 0
    
    def test_url_validation(self):
        """Test URL format validation"""
        # Valid URLs should work
        with patch.dict('os.environ', {'ELASTICSEARCH_URL': 'http://localhost:9200'}):
            test_settings = Settings()
            assert test_settings.elasticsearch_url.startswith('http')
        
        # Invalid URLs should be handled
        with patch.dict('os.environ', {'ELASTICSEARCH_URL': 'not_a_url'}):
            test_settings = Settings()
            # Should either raise error or use default
            assert isinstance(test_settings.elasticsearch_url, str)