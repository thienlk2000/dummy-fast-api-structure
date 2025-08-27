from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Query
from sqlalchemy.orm import Session

from src.core.config import settings
from src.db.database import get_db
from src.ai.service import ai_categorization_service
from src.ai.schemas import (
    CategorizationRequest, CategorizationResponse,
    TopicAnalysisRequest, TopicAnalysisResponse,
    TagSuggestionRequest, TagSuggestionResponse,
    ContentAnalysisRequest, ContentAnalysisResponse,
    MetaDescriptionRequest, MetaDescriptionResponse,
    TitleImprovementRequest, TitleImprovementResponse,
    ExcerptGenerationRequest, ExcerptGenerationResponse,
    BatchCategorizationRequest, BatchCategorizationResponse,
    AIServiceStats, AIProviderHealth, LLMProvider,
    EnhancedCategorizationRequest, EnhancedCategorizationResponse,
    CategoryValidationRequest, CategoryValidationResponse,
    ContentEnrichmentRequest, ContentEnrichmentResponse,
    ExternalAPISearchRequest, ExternalAPISearchResponse,
    ExternalAPIHealthCheck
)
from src.ai.client import LLMClient
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health")
async def ai_health_check():
    """Check AI service health and provider availability"""
    if not settings.enable_ai_categorization:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI categorization is disabled"
        )
    
    # Check provider availability
    providers_health = []
    
    for provider in [LLMProvider.OPENAI, LLMProvider.ANTHROPIC]:
        is_available = LLMClient.is_available(provider)
        is_configured = True
        
        if provider == LLMProvider.OPENAI:
            is_configured = bool(settings.openai_api_key)
        elif provider == LLMProvider.ANTHROPIC:
            is_configured = bool(settings.anthropic_api_key)
        
        providers_health.append({
            "provider": provider,
            "is_available": is_available,
            "is_configured": is_configured,
            "is_current": provider == settings.llm_provider
        })
    
    return {
        "status": "healthy",
        "service": "ai_categorization",
        "enabled": settings.enable_ai_categorization,
        "current_provider": settings.llm_provider,
        "current_model": settings.llm_model,
        "providers": providers_health
    }


@router.post("/categorize", response_model=CategorizationResponse)
async def categorize_blog_post(
    request: CategorizationRequest
):
    """Categorize a blog post using AI"""
    try:
        return await ai_categorization_service.categorize_blog_post(request)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Categorization failed: {str(e)}"
        )


@router.post("/categorize/simple")
async def categorize_simple(
    title: str = Query(..., description="Blog post title"),
    content: str = Query(..., description="Blog post content"),
    provider: Optional[LLMProvider] = Query(None, description="LLM provider")
):
    """Simple categorization endpoint for quick testing"""
    try:
        # Get existing categories from database
        from src.blog.service import get_categories
        from src.db.database import SessionLocal
        
        db = SessionLocal()
        try:
            existing_categories = [cat.name for cat in get_categories(db, limit=100)]
        finally:
            db.close()
        
        request = CategorizationRequest(
            title=title,
            content=content,
            existing_categories=existing_categories,
            provider=provider
        )
        
        result = await ai_categorization_service.categorize_blog_post(request)
        
        return {
            "category": result.suggested_category,
            "confidence": result.confidence_score,
            "is_new_category": result.is_new_category,
            "processing_time": result.processing_time
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze/topic", response_model=TopicAnalysisResponse)
async def analyze_topic(
    request: TopicAnalysisRequest
):
    """Analyze blog post topic and extract metadata"""
    try:
        return await ai_categorization_service.analyze_topic(request)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Topic analysis failed: {str(e)}"
        )


@router.post("/suggest/tags", response_model=TagSuggestionResponse)
async def suggest_tags(
    request: TagSuggestionRequest
):
    """Suggest tags for a blog post"""
    try:
        return await ai_categorization_service.suggest_tags(request)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Tag suggestion failed: {str(e)}"
        )


@router.post("/analyze/content", response_model=ContentAnalysisResponse)
async def analyze_content(
    request: ContentAnalysisRequest
):
    """Comprehensive content analysis"""
    try:
        return await ai_categorization_service.analyze_content(request)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Content analysis failed: {str(e)}"
        )


@router.post("/generate/meta-description", response_model=MetaDescriptionResponse)
async def generate_meta_description(
    request: MetaDescriptionRequest
):
    """Generate SEO meta description"""
    try:
        return await ai_categorization_service.generate_meta_description(request)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Meta description generation failed: {str(e)}"
        )


@router.post("/batch/categorize", response_model=BatchCategorizationResponse)
async def batch_categorize(
    request: BatchCategorizationRequest,
    background_tasks: BackgroundTasks
):
    """Batch categorize multiple blog posts"""
    try:
        if len(request.blog_posts) > 100:
            # For large batches, run in background
            background_tasks.add_task(
                ai_categorization_service.batch_categorize,
                request
            )
            return BatchCategorizationResponse(
                results=[],
                total_processed=len(request.blog_posts),
                successful=0,
                failed=0,
                total_processing_time=0,
                errors=["Large batch queued for background processing"]
            )
        
        return await ai_categorization_service.batch_categorize(request)
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Batch categorization failed: {str(e)}"
        )


@router.get("/stats")
async def get_ai_service_stats():
    """Get AI service statistics"""
    try:
        return ai_categorization_service.get_service_stats()
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get service stats: {str(e)}"
        )


@router.post("/blog/{post_id}/categorize")
async def categorize_existing_blog_post(
    post_id: int,
    provider: Optional[LLMProvider] = Query(None, description="LLM provider"),
    update_post: bool = Query(False, description="Whether to update the blog post"),
    db: Session = Depends(get_db)
):
    """Categorize an existing blog post by ID"""
    try:
        # Import here to avoid circular imports
        from src.blog.service import get_blog_post, get_categories
        
        # Get the blog post
        blog_post = get_blog_post(db, post_id)
        if not blog_post:
            raise HTTPException(status_code=404, detail="Blog post not found")
        
        # Get existing categories
        existing_categories = [cat.name for cat in get_categories(db, limit=100)]
        
        # Create categorization request
        request = CategorizationRequest(
            title=blog_post.title,
            content=blog_post.content,
            existing_categories=existing_categories,
            provider=provider
        )
        
        # Get categorization
        result = await ai_categorization_service.categorize_blog_post(request)
        
        # Optionally update the blog post
        if update_post and result.suggested_category != "Uncategorized":
            # Find or create category
            from src.blog.service import get_category_by_slug, create_category
            from src.blog.schemas import CategoryCreate
            
            category_slug = result.suggested_category.lower().replace(" ", "-")
            category = get_category_by_slug(db, category_slug)
            
            if not category:
                # Create new category
                category_data = CategoryCreate(
                    name=result.suggested_category,
                    slug=category_slug,
                    description=f"Auto-generated category: {result.suggested_category}"
                )
                category = create_category(db, category_data)
            
            # Update blog post category
            blog_post.category_id = category.id
            db.commit()
            db.refresh(blog_post)
        
        return {
            "post_id": post_id,
            "current_category": blog_post.category.name if blog_post.category else None,
            "suggested_category": result.suggested_category,
            "confidence": result.confidence_score,
            "is_new_category": result.is_new_category,
            "updated": update_post,
            "processing_time": result.processing_time
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to categorize blog post: {str(e)}"
        )


@router.post("/blog/batch/categorize-all")
async def categorize_all_uncategorized_posts(
    background_tasks: BackgroundTasks,
    provider: Optional[LLMProvider] = Query(None, description="LLM provider"),
    update_posts: bool = Query(True, description="Whether to update blog posts"),
    limit: int = Query(50, ge=1, le=200, description="Maximum posts to process"),
    db: Session = Depends(get_db)
):
    """Categorize all uncategorized blog posts"""
    try:
        # Import here to avoid circular imports
        from src.blog.service import get_blog_posts
        
        # Get uncategorized posts
        uncategorized_posts = get_blog_posts(
            db,
            skip=0,
            limit=limit,
            published_only=False,
            category_id=None  # Posts without category
        )
        
        # Filter posts that actually have no category
        posts_to_categorize = [post for post in uncategorized_posts if post.category_id is None]
        
        if not posts_to_categorize:
            return {
                "message": "No uncategorized posts found",
                "total_posts": 0,
                "queued_for_processing": 0
            }
        
        # Prepare batch data
        blog_posts_data = []
        for post in posts_to_categorize:
            blog_posts_data.append({
                "id": post.id,
                "title": post.title,
                "content": post.content
            })
        
        # Get existing categories
        from src.blog.service import get_categories
        existing_categories = [cat.name for cat in get_categories(db, limit=100)]
        
        # Create batch request
        batch_request = BatchCategorizationRequest(
            blog_posts=blog_posts_data,
            existing_categories=existing_categories,
            provider=provider,
            max_concurrent=5
        )
        
        # Process in background for large batches
        if len(posts_to_categorize) > 10:
            background_tasks.add_task(
                process_batch_categorization_with_updates,
                batch_request,
                update_posts,
                db
            )
            
            return {
                "message": "Large batch queued for background processing",
                "total_posts": len(posts_to_categorize),
                "queued_for_processing": len(posts_to_categorize)
            }
        else:
            # Process immediately for small batches
            result = await ai_categorization_service.batch_categorize(batch_request)
            
            # Update posts if requested
            if update_posts:
                await update_posts_with_categories(result, db)
            
            return {
                "message": "Batch processing completed",
                "total_posts": len(posts_to_categorize),
                "successful": result.successful,
                "failed": result.failed,
                "processing_time": result.total_processing_time
            }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Batch categorization failed: {str(e)}"
        )


@router.get("/models")
async def get_available_models():
    """Get available LLM models for each provider"""
    models = {}
    
    for provider in [LLMProvider.OPENAI, LLMProvider.ANTHROPIC]:
        if LLMClient.is_available(provider):
            models[provider] = LLMClient.get_available_models(provider)
    
    return {
        "current_provider": settings.llm_provider,
        "current_model": settings.llm_model,
        "available_models": models
    }


@router.post("/test/provider")
async def test_llm_provider(
    provider: LLMProvider = Query(..., description="Provider to test"),
    model: Optional[str] = Query(None, description="Model to test")
):
    """Test LLM provider with a simple request"""
    try:
        test_prompt = "Categorize this blog post title: 'Introduction to FastAPI Development'"
        
        response = await LLMClient.generate_completion(
            prompt=test_prompt,
            model=model,
            provider=provider,
            max_tokens=50
        )
        
        return {
            "provider": provider,
            "model": model or settings.llm_model,
            "test_successful": True,
            "response": response[:100] + "..." if len(response) > 100 else response
        }
        
    except Exception as e:
        return {
            "provider": provider,
            "model": model or settings.llm_model,
            "test_successful": False,
            "error": str(e)
        }


# Helper functions
async def process_batch_categorization_with_updates(
    batch_request: BatchCategorizationRequest,
    update_posts: bool,
    db: Session
):
    """Background task to process batch categorization with database updates"""
    try:
        result = await ai_categorization_service.batch_categorize(batch_request)
        
        if update_posts:
            await update_posts_with_categories(result, db)
            
    except Exception as e:
        logger.error(f"Background batch categorization failed: {e}")


async def update_posts_with_categories(
    batch_result: BatchCategorizationResponse,
    db: Session
):
    """Update blog posts with categorization results"""
    try:
        from src.blog.service import get_blog_post, get_category_by_slug, create_category
        from src.blog.schemas import CategoryCreate
        
        for result in batch_result.results:
            if result.get("success") and result.get("category") != "Uncategorized":
                post_id = result.get("post_id")
                category_name = result.get("category")
                
                if post_id and category_name:
                    # Get blog post
                    blog_post = get_blog_post(db, post_id)
                    if blog_post:
                        # Find or create category
                        category_slug = category_name.lower().replace(" ", "-")
                        category = get_category_by_slug(db, category_slug)
                        
                        if not category:
                            category_data = CategoryCreate(
                                name=category_name,
                                slug=category_slug,
                                description=f"Auto-generated category: {category_name}"
                            )
                            category = create_category(db, category_data)
                        
                        # Update blog post
                        blog_post.category_id = category.id
                        db.commit()
                        
    except Exception as e:
        logger.error(f"Failed to update posts with categories: {e}")


@router.post("/categorize/enhanced", response_model=EnhancedCategorizationResponse)
async def enhanced_categorize_blog_post(
    request: EnhancedCategorizationRequest
):
    """Enhanced categorization with external validation and enrichment"""
    try:
        return await ai_categorization_service.enhanced_categorize_blog_post(request)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Enhanced categorization failed: {str(e)}"
        )


@router.post("/validate/category", response_model=CategoryValidationResponse)
async def validate_category(
    request: CategoryValidationRequest
):
    """Validate category relevance using external sources"""
    try:
        return await ai_categorization_service.validate_category_with_external_sources(
            request.category,
            request.content,
            request.check_wikipedia,
            request.check_github
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Category validation failed: {str(e)}"
        )


@router.post("/enrich/content", response_model=ContentEnrichmentResponse)
async def enrich_content(
    request: ContentEnrichmentRequest
):
    """Enrich blog content with external data"""
    try:
        return await ai_categorization_service.enrich_content_with_external_data(
            request.title,
            request.content,
            request.include_wikipedia,
            request.include_news,
            request.include_github,
            request.max_results_per_source
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Content enrichment failed: {str(e)}"
        )


@router.get("/external/search", response_model=ExternalAPISearchResponse)
async def search_external_apis(
    query: str = Query(..., min_length=1, max_length=200, description="Search query"),
    source: str = Query(..., description="API source (wikipedia, github, news)"),
    limit: int = Query(5, ge=1, le=20, description="Maximum results to return")
):
    """Search external APIs for content"""
    try:
        from src.ai.external_client import external_api_client
        
        start_time = datetime.now()
        
        if source == "wikipedia":
            results = await external_api_client.search_wikipedia(query, limit)
        elif source == "github":
            results = await external_api_client.search_github_repos(query, limit)
        elif source == "news":
            results = await external_api_client.fetch_related_news(query, limit)
        else:
            raise HTTPException(
                status_code=400,
                detail="Invalid source. Must be one of: wikipedia, github, news"
            )
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        # Convert results to ExternalContentItem format
        formatted_results = []
        for item in results:
            formatted_results.append({
                "title": item.get("title", item.get("name", "")),
                "description": item.get("extract", item.get("description", "")),
                "url": item.get("url", ""),
                "source": source,
                "metadata": {k: v for k, v in item.items() if k not in ["title", "name", "extract", "description", "url"]}
            })
        
        return ExternalAPISearchResponse(
            query=query,
            source=source,
            results=formatted_results,
            total_results=len(formatted_results),
            processing_time=processing_time
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"External API search failed: {str(e)}"
        )


@router.get("/external/health")
async def check_external_apis_health():
    """Check health of external APIs"""
    try:
        from src.ai.external_client import external_api_client
        from datetime import datetime
        
        health_checks = []
        
        # Test Wikipedia API
        try:
            start_time = datetime.now()
            await external_api_client.search_wikipedia("test", limit=1)
            response_time = (datetime.now() - start_time).total_seconds()
            
            health_checks.append(ExternalAPIHealthCheck(
                service="wikipedia",
                is_available=True,
                is_configured=True,
                response_time=response_time,
                last_check=datetime.now()
            ))
        except Exception as e:
            health_checks.append(ExternalAPIHealthCheck(
                service="wikipedia",
                is_available=False,
                is_configured=True,
                last_check=datetime.now(),
                error_message=str(e)
            ))
        
        # Test GitHub API
        try:
            start_time = datetime.now()
            await external_api_client.search_github_repos("test", limit=1)
            response_time = (datetime.now() - start_time).total_seconds()
            
            health_checks.append(ExternalAPIHealthCheck(
                service="github",
                is_available=True,
                is_configured=True,
                response_time=response_time,
                last_check=datetime.now()
            ))
        except Exception as e:
            health_checks.append(ExternalAPIHealthCheck(
                service="github",
                is_available=False,
                is_configured=True,
                last_check=datetime.now(),
                error_message=str(e)
            ))
        
        # Test News API
        news_configured = bool(settings.news_api_key)
        try:
            if news_configured:
                start_time = datetime.now()
                await external_api_client.fetch_related_news("test", limit=1)
                response_time = (datetime.now() - start_time).total_seconds()
                
                health_checks.append(ExternalAPIHealthCheck(
                    service="news",
                    is_available=True,
                    is_configured=True,
                    response_time=response_time,
                    last_check=datetime.now()
                ))
            else:
                health_checks.append(ExternalAPIHealthCheck(
                    service="news",
                    is_available=False,
                    is_configured=False,
                    last_check=datetime.now(),
                    error_message="News API key not configured"
                ))
        except Exception as e:
            health_checks.append(ExternalAPIHealthCheck(
                service="news",
                is_available=False,
                is_configured=news_configured,
                last_check=datetime.now(),
                error_message=str(e)
            ))
        
        return {
            "status": "healthy" if all(check.is_available for check in health_checks if check.is_configured) else "degraded",
            "external_enrichment_enabled": settings.enable_external_enrichment,
            "services": health_checks
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"External API health check failed: {str(e)}"
        )