import asyncio
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from time import time

from src.core.config import settings
from src.ai.client import LLMClient
from src.ai.schemas import (
    CategorizationRequest, CategorizationResponse,
    TopicAnalysisRequest, TopicAnalysisResponse,
    TagSuggestionRequest, TagSuggestionResponse, TagSuggestion,
    ContentAnalysisRequest, ContentAnalysisResponse,
    MetaDescriptionRequest, MetaDescriptionResponse,
    TitleImprovementRequest, TitleImprovementResponse,
    ExcerptGenerationRequest, ExcerptGenerationResponse,
    ContentSimilarityRequest, ContentSimilarityResponse,
    BatchCategorizationRequest, BatchCategorizationResponse,
    CategoryCreationSuggestion, TechnicalLevel, ContentType, ContentSentiment,
    EnhancedCategorizationRequest, EnhancedCategorizationResponse,
    CategoryValidationRequest, CategoryValidationResponse,
    ContentEnrichmentRequest, ContentEnrichmentResponse
)
from src.ai.prompts import (
    CATEGORY_PREDICTION_PROMPT, TOPIC_EXTRACTION_PROMPT,
    CATEGORY_CREATION_PROMPT, TAG_SUGGESTION_PROMPT,
    CONTENT_ANALYSIS_PROMPT, META_DESCRIPTION_PROMPT,
    TITLE_IMPROVEMENT_PROMPT, EXCERPT_GENERATION_PROMPT,
    CONTENT_SIMILARITY_PROMPT
)
from src.ai.utils import (
    clean_text_for_analysis, extract_json_from_response,
    validate_category_name, create_slug, validate_tag_name,
    calculate_reading_time, sanitize_llm_response,
    rate_limit_requests, get_content_statistics
)

logger = logging.getLogger(__name__)


class AICategorizationService:
    """Service for AI-powered blog categorization and content analysis"""
    
    def __init__(self):
        self.llm_client = LLMClient()
        self._request_count = 0
        self._successful_requests = 0
        self._failed_requests = 0
        self._total_response_time = 0.0
    
    async def categorize_blog_post(self, request: CategorizationRequest) -> CategorizationResponse:
        """Categorize a blog post using LLM"""
        if not settings.enable_ai_categorization:
            raise ValueError("AI categorization is disabled")
        
        start_time = time()
        self._request_count += 1
        
        try:
            # Clean and prepare content
            clean_title = clean_text_for_analysis(request.title, 200)
            clean_content = clean_text_for_analysis(request.content, 3000)
            
            # Prepare categories list
            categories_str = ", ".join(request.existing_categories) if request.existing_categories else "None"
            
            # Format prompt
            prompt = CATEGORY_PREDICTION_PROMPT.format(
                categories=categories_str,
                title=clean_title,
                content=clean_content
            )
            
            # Get LLM response
            response = await self.llm_client.generate_completion(
                prompt=prompt,
                model=request.model,
                provider=request.provider
            )
            
            # Clean and validate response
            suggested_category = sanitize_llm_response(response).strip()
            
            # Validate category name
            if not validate_category_name(suggested_category):
                suggested_category = "Uncategorized"
            
            # Check if it's a new category
            is_new_category = (
                request.existing_categories and 
                suggested_category.lower() not in [cat.lower() for cat in request.existing_categories]
            )
            
            processing_time = time() - start_time
            self._successful_requests += 1
            self._total_response_time += processing_time
            
            return CategorizationResponse(
                suggested_category=suggested_category,
                confidence_score=0.8,  # Could be enhanced with actual confidence scoring
                reasoning=f"Categorized based on content analysis of title and body text",
                alternative_categories=[],
                is_new_category=is_new_category,
                processing_time=processing_time
            )
            
        except Exception as e:
            self._failed_requests += 1
            logger.error(f"Categorization failed: {e}")
            processing_time = time() - start_time
            
            # Return fallback response
            return CategorizationResponse(
                suggested_category="Uncategorized",
                confidence_score=0.0,
                reasoning=f"Categorization failed: {str(e)}",
                alternative_categories=[],
                is_new_category=False,
                processing_time=processing_time
            )
    
    async def analyze_topic(self, request: TopicAnalysisRequest) -> TopicAnalysisResponse:
        """Analyze blog post topics and extract metadata"""
        start_time = time()
        
        try:
            # Clean content
            clean_title = clean_text_for_analysis(request.title, 200)
            clean_content = clean_text_for_analysis(request.content, 3000)
            
            # Format prompt
            prompt = TOPIC_EXTRACTION_PROMPT.format(
                title=clean_title,
                content=clean_content
            )
            
            # Get LLM response
            response = await self.llm_client.generate_completion(
                prompt=prompt,
                model=request.model,
                provider=request.provider
            )
            
            # Parse JSON response
            data = extract_json_from_response(response)
            
            processing_time = time() - start_time
            
            return TopicAnalysisResponse(
                primary_topic=data.get("primary_topic", "General"),
                secondary_topics=data.get("secondary_topics", []),
                keywords=data.get("keywords", []),
                technical_level=TechnicalLevel(data.get("technical_level", "Intermediate")),
                content_type=ContentType(data.get("content_type", "Analysis")),
                summary=data.get("summary", "Content analysis summary not available"),
                processing_time=processing_time
            )
            
        except Exception as e:
            logger.error(f"Topic analysis failed: {e}")
            processing_time = time() - start_time
            
            # Calculate basic statistics as fallback
            stats = get_content_statistics(request.content)
            
            return TopicAnalysisResponse(
                primary_topic="General",
                secondary_topics=[],
                keywords=[],
                technical_level=TechnicalLevel.INTERMEDIATE,
                content_type=ContentType.ANALYSIS,
                summary=f"Content with {stats['word_count']} words and {stats['reading_time_minutes']} minute reading time",
                processing_time=processing_time
            )
    
    async def suggest_tags(self, request: TagSuggestionRequest) -> TagSuggestionResponse:
        """Suggest tags for a blog post"""
        start_time = time()
        
        try:
            # Clean content
            clean_title = clean_text_for_analysis(request.title, 200)
            clean_content = clean_text_for_analysis(request.content, 2000)
            
            # Prepare existing tags
            existing_tags_str = ", ".join(request.existing_tags) if request.existing_tags else "None"
            
            # Format prompt
            prompt = TAG_SUGGESTION_PROMPT.format(
                title=clean_title,
                content=clean_content,
                existing_tags=existing_tags_str
            )
            
            # Get LLM response
            response = await self.llm_client.generate_completion(
                prompt=prompt,
                provider=request.provider
            )
            
            # Parse JSON response
            try:
                tags_data = json.loads(response)
                if not isinstance(tags_data, list):
                    tags_data = []
            except:
                tags_data = []
            
            # Process tags
            suggested_tags = []
            for tag_info in tags_data[:request.max_tags]:
                if isinstance(tag_info, dict):
                    name = tag_info.get("name", "").strip()
                    if validate_tag_name(name):
                        suggested_tags.append(TagSuggestion(
                            name=name,
                            slug=tag_info.get("slug", create_slug(name)),
                            existing=tag_info.get("existing", False),
                            relevance_score=0.8  # Could be enhanced
                        ))
            
            processing_time = time() - start_time
            
            return TagSuggestionResponse(
                suggested_tags=suggested_tags,
                processing_time=processing_time
            )
            
        except Exception as e:
            logger.error(f"Tag suggestion failed: {e}")
            processing_time = time() - start_time
            
            return TagSuggestionResponse(
                suggested_tags=[],
                processing_time=processing_time
            )
    
    async def analyze_content(self, request: ContentAnalysisRequest) -> ContentAnalysisResponse:
        """Comprehensive content analysis"""
        start_time = time()
        
        try:
            # Clean content
            clean_title = clean_text_for_analysis(request.title, 200)
            clean_content = clean_text_for_analysis(request.content, 3000)
            
            # Format prompt
            prompt = CONTENT_ANALYSIS_PROMPT.format(
                title=clean_title,
                content=clean_content
            )
            
            # Get LLM response
            response = await self.llm_client.generate_completion(
                prompt=prompt,
                provider=request.provider
            )
            
            # Parse JSON response
            data = extract_json_from_response(response)
            
            processing_time = time() - start_time
            
            return ContentAnalysisResponse(
                quality_score=data.get("quality_score", 5),
                target_audience=data.get("target_audience", "General audience"),
                structure_assessment=data.get("structure_assessment", "Needs assessment"),
                seo_potential=data.get("seo_potential", "Medium"),
                engagement_potential=data.get("engagement_potential", "Medium"),
                improvements=data.get("improvements", []),
                recommended_category=data.get("recommended_category"),
                recommended_tags=data.get("recommended_tags", []),
                sentiment=ContentSentiment(data.get("sentiment", "Neutral")),
                reading_time_minutes=data.get("reading_time_minutes", calculate_reading_time(request.content)),
                key_takeaways=data.get("key_takeaways", []),
                processing_time=processing_time
            )
            
        except Exception as e:
            logger.error(f"Content analysis failed: {e}")
            processing_time = time() - start_time
            
            # Fallback analysis
            stats = get_content_statistics(request.content)
            
            return ContentAnalysisResponse(
                quality_score=5,
                target_audience="General audience",
                structure_assessment="Analysis unavailable",
                seo_potential="Medium",
                engagement_potential="Medium",
                improvements=[],
                sentiment=ContentSentiment.NEUTRAL,
                reading_time_minutes=stats["reading_time_minutes"],
                key_takeaways=[],
                processing_time=processing_time
            )
    
    async def generate_meta_description(self, request: MetaDescriptionRequest) -> MetaDescriptionResponse:
        """Generate SEO meta description"""
        start_time = time()
        
        try:
            # Clean content
            clean_title = clean_text_for_analysis(request.title, 100)
            clean_content = clean_text_for_analysis(request.content, 500)
            
            # Format prompt
            prompt = META_DESCRIPTION_PROMPT.format(
                title=clean_title,
                content=clean_content
            )
            
            # Get LLM response
            response = await self.llm_client.generate_completion(
                prompt=prompt,
                provider=request.provider,
                max_tokens=100
            )
            
            # Clean response
            meta_description = sanitize_llm_response(response)[:request.max_length]
            
            processing_time = time() - start_time
            
            return MetaDescriptionResponse(
                meta_description=meta_description,
                character_count=len(meta_description),
                processing_time=processing_time
            )
            
        except Exception as e:
            logger.error(f"Meta description generation failed: {e}")
            processing_time = time() - start_time
            
            # Fallback meta description
            fallback = f"{request.title} - Learn more about this topic."
            
            return MetaDescriptionResponse(
                meta_description=fallback[:request.max_length],
                character_count=len(fallback[:request.max_length]),
                processing_time=processing_time
            )
    
    async def batch_categorize(self, request: BatchCategorizationRequest) -> BatchCategorizationResponse:
        """Batch categorize multiple blog posts"""
        start_time = time()
        
        results = []
        successful = 0
        failed = 0
        errors = []
        
        # Create categorization requests
        categorization_tasks = []
        for i, post in enumerate(request.blog_posts):
            try:
                cat_request = CategorizationRequest(
                    title=post.get("title", ""),
                    content=post.get("content", ""),
                    existing_categories=request.existing_categories,
                    provider=request.provider
                )
                categorization_tasks.append(self.categorize_blog_post(cat_request))
            except Exception as e:
                errors.append(f"Post {i}: {str(e)}")
                failed += 1
        
        # Process with rate limiting
        if categorization_tasks:
            responses = await rate_limit_requests(
                categorization_tasks,
                max_concurrent=request.max_concurrent
            )
            
            for i, response in enumerate(responses):
                if isinstance(response, Exception):
                    failed += 1
                    errors.append(f"Post {i}: {str(response)}")
                    results.append({
                        "post_index": i,
                        "success": False,
                        "error": str(response)
                    })
                else:
                    successful += 1
                    results.append({
                        "post_index": i,
                        "success": True,
                        "category": response.suggested_category,
                        "confidence": response.confidence_score,
                        "is_new_category": response.is_new_category
                    })
        
        total_processing_time = time() - start_time
        
        return BatchCategorizationResponse(
            results=results,
            total_processed=len(request.blog_posts),
            successful=successful,
            failed=failed,
            total_processing_time=total_processing_time,
            errors=errors
        )
    
    async def create_category_suggestion(self, title: str, content: str, existing_categories: List[str]) -> CategoryCreationSuggestion:
        """Suggest new category creation"""
        try:
            # Clean content
            clean_title = clean_text_for_analysis(title, 200)
            clean_content = clean_text_for_analysis(content, 2000)
            
            # Format prompt
            prompt = CATEGORY_CREATION_PROMPT.format(
                title=clean_title,
                content=clean_content,
                existing_categories=", ".join(existing_categories) if existing_categories else "None"
            )
            
            # Get LLM response
            response = await self.llm_client.generate_completion(prompt=prompt)
            
            # Parse JSON response
            data = extract_json_from_response(response)
            
            return CategoryCreationSuggestion(
                name=data.get("name", "New Category"),
                slug=data.get("slug", create_slug(data.get("name", "new-category"))),
                description=data.get("description", "A new category for blog posts."),
                color=None  # Could add color suggestion logic
            )
            
        except Exception as e:
            logger.error(f"Category creation suggestion failed: {e}")
            
            # Fallback suggestion
            return CategoryCreationSuggestion(
                name="General",
                slug="general",
                description="General category for diverse content"
            )
    
    async def enhanced_categorize_blog_post(self, request: EnhancedCategorizationRequest) -> EnhancedCategorizationResponse:
        """Enhanced categorization with external validation and enrichment"""
        # Start with regular categorization
        basic_request = CategorizationRequest(
            title=request.title,
            content=request.content,
            existing_categories=request.existing_categories,
            provider=request.provider,
            model=request.model
        )
        
        basic_response = await self.categorize_blog_post(basic_request)
        
        # Initialize enhanced response
        enhanced_response = EnhancedCategorizationResponse(
            suggested_category=basic_response.suggested_category,
            confidence_score=basic_response.confidence_score,
            reasoning=basic_response.reasoning,
            alternative_categories=basic_response.alternative_categories,
            is_new_category=basic_response.is_new_category,
            processing_time=basic_response.processing_time
        )
        
        try:
            # External validation if requested
            if request.validate_externally and settings.enable_external_enrichment:
                from src.ai.external_client import external_api_client
                
                validation_result = await external_api_client.validate_category_relevance(
                    basic_response.suggested_category,
                    request.content
                )
                
                enhanced_response.external_validation = CategoryValidationResponse(
                    category=validation_result["category"],
                    relevance_score=validation_result["relevance_score"],
                    is_relevant=validation_result["is_relevant"],
                    wikipedia_results=validation_result.get("wikipedia_results", 0),
                    github_results=validation_result.get("github_results", 0),
                    reasoning=f"External validation score: {validation_result['relevance_score']:.2f}"
                )
                
                # Adjust confidence based on external validation
                if enhanced_response.external_validation.is_relevant:
                    enhanced_response.confidence_score = min(
                        enhanced_response.confidence_score * 1.2,
                        1.0
                    )
            
            # Content enrichment if requested
            if request.enrich_with_external_data and settings.enable_external_enrichment:
                from src.ai.external_client import external_api_client
                
                enrichment_data = await external_api_client.enrich_content_with_external_data(
                    request.title,
                    request.content,
                    include_wikipedia=True,
                    include_news=False,
                    include_github=True
                )
                
                if enrichment_data["enriched"]:
                    enhanced_response.enrichment_data = ContentEnrichmentResponse(**enrichment_data)
        
        except Exception as e:
            logger.error(f"Enhanced categorization failed: {e}")
            enhanced_response.reasoning += f" (External services unavailable: {str(e)})"
        
        return enhanced_response
    
    async def validate_category_with_external_sources(self, request: CategoryValidationRequest) -> CategoryValidationResponse:
        """Validate category using external sources"""
        start_time = time()
        
        try:
            if not settings.enable_external_enrichment:
                return CategoryValidationResponse(
                    category=request.category,
                    relevance_score=0.5,
                    is_relevant=True,
                    wikipedia_results=0,
                    github_results=0,
                    reasoning="External validation disabled",
                    processing_time=time() - start_time
                )
            
            from src.ai.external_client import external_api_client
            
            validation_result = await external_api_client.validate_category_relevance(
                request.category,
                request.content
            )
            
            processing_time = time() - start_time
            
            return CategoryValidationResponse(
                category=request.category,
                relevance_score=validation_result["relevance_score"],
                is_relevant=validation_result["is_relevant"],
                wikipedia_results=validation_result.get("wikipedia_results", 0),
                github_results=validation_result.get("github_results", 0),
                reasoning=f"External validation based on Wikipedia and GitHub relevance",
                processing_time=processing_time
            )
            
        except Exception as e:
            logger.error(f"Category validation failed: {e}")
            processing_time = time() - start_time
            
            return CategoryValidationResponse(
                category=request.category,
                relevance_score=0.5,
                is_relevant=True,  # Default to relevant if validation fails
                wikipedia_results=0,
                github_results=0,
                reasoning=f"Validation failed: {str(e)}",
                processing_time=processing_time
            )
    
    async def enrich_content_with_external_data(self, request: ContentEnrichmentRequest) -> ContentEnrichmentResponse:
        """Enrich blog content with external data"""
        start_time = time()
        
        try:
            if not settings.enable_external_enrichment:
                return ContentEnrichmentResponse(
                    enriched=False,
                    title=request.title,
                    related_content=RelatedContent(),
                    error="External enrichment disabled",
                    processing_time=time() - start_time
                )
            
            from src.ai.external_client import external_api_client
            
            enrichment_data = await external_api_client.enrich_content_with_external_data(
                request.title,
                request.content,
                include_wikipedia=request.include_wikipedia,
                include_news=request.include_news,
                include_github=request.include_github
            )
            
            processing_time = time() - start_time
            enrichment_data["processing_time"] = processing_time
            
            return ContentEnrichmentResponse(**enrichment_data)
            
        except Exception as e:
            logger.error(f"Content enrichment failed: {e}")
            processing_time = time() - start_time
            
            return ContentEnrichmentResponse(
                enriched=False,
                title=request.title,
                related_content=RelatedContent(),
                error=str(e),
                processing_time=processing_time
            )
    
    def get_service_stats(self) -> Dict[str, Any]:
        """Get AI service statistics"""
        avg_response_time = (
            self._total_response_time / max(1, self._successful_requests)
        )
        
        return {
            "total_requests": self._request_count,
            "successful_requests": self._successful_requests,
            "failed_requests": self._failed_requests,
            "success_rate": self._successful_requests / max(1, self._request_count) * 100,
            "average_response_time": round(avg_response_time, 2),
            "is_enabled": settings.enable_ai_categorization,
            "current_provider": settings.llm_provider,
            "current_model": settings.llm_model,
            "external_enrichment_enabled": settings.enable_external_enrichment
        }


# Global service instance
ai_categorization_service = AICategorizationService()