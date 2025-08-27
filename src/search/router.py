from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.orm import Session

from src.db.database import get_db
from src.search.schemas import (
    SearchQuery, SearchResponse, SearchSuggestionQuery, SearchSuggestionResponse,
    SearchStats, BulkIndexingResult, SearchFilter, SearchSortField, SearchSortOrder
)
from src.search.service import blog_search_service
from src.search.client import ElasticsearchClient

router = APIRouter()


@router.get("/health")
async def search_health_check():
    """Check if Elasticsearch is healthy"""
    is_healthy = await ElasticsearchClient.health_check()
    
    if not is_healthy:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Elasticsearch is not available"
        )
    
    return {"status": "healthy", "service": "elasticsearch"}


@router.post("/search", response_model=SearchResponse)
async def search_blog_posts(
    query: str = Query(..., min_length=1, max_length=500, description="Search query"),
    
    # Pagination
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(10, ge=1, le=100, description="Results per page"),
    
    # Sorting
    sort_field: SearchSortField = Query(SearchSortField.RELEVANCE, description="Sort field"),
    sort_order: SearchSortOrder = Query(SearchSortOrder.DESC, description="Sort order"),
    
    # Display options
    highlight: bool = Query(True, description="Enable highlighting"),
    include_content: bool = Query(False, description="Include full content"),
    
    # Filters
    categories: Optional[str] = Query(None, description="Comma-separated category slugs"),
    tags: Optional[str] = Query(None, description="Comma-separated tag slugs"),
    authors: Optional[str] = Query(None, description="Comma-separated author usernames"),
    date_from: Optional[str] = Query(None, description="Filter from date (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="Filter to date (YYYY-MM-DD)"),
    is_featured: Optional[bool] = Query(None, description="Filter featured posts"),
    min_views: Optional[int] = Query(None, ge=0, description="Minimum view count"),
    max_views: Optional[int] = Query(None, ge=0, description="Maximum view count")
):
    """Search blog posts with advanced filtering and sorting"""
    try:
        # Parse filters
        filters = SearchFilter()
        
        if categories:
            filters.categories = [cat.strip() for cat in categories.split(',') if cat.strip()]
        
        if tags:
            filters.tags = [tag.strip() for tag in tags.split(',') if tag.strip()]
        
        if authors:
            filters.authors = [author.strip() for author in authors.split(',') if author.strip()]
        
        if date_from:
            from datetime import datetime
            try:
                filters.date_from = datetime.strptime(date_from, '%Y-%m-%d')
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid date_from format. Use YYYY-MM-DD"
                )
        
        if date_to:
            from datetime import datetime
            try:
                filters.date_to = datetime.strptime(date_to, '%Y-%m-%d')
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid date_to format. Use YYYY-MM-DD"
                )
        
        filters.is_featured = is_featured
        filters.min_views = min_views
        filters.max_views = max_views
        
        # Create search query
        search_query = SearchQuery(
            query=query,
            filters=filters,
            page=page,
            page_size=page_size,
            sort_field=sort_field,
            sort_order=sort_order,
            highlight=highlight,
            include_content=include_content
        )
        
        # Execute search
        results = await blog_search_service.search_blog_posts(search_query)
        return results
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Search failed: {str(e)}"
        )


@router.get("/search", response_model=SearchResponse)
async def search_blog_posts_get(
    q: str = Query(..., min_length=1, max_length=500, description="Search query"),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    sort: SearchSortField = Query(SearchSortField.RELEVANCE),
    order: SearchSortOrder = Query(SearchSortOrder.DESC),
    highlight: bool = Query(True),
    categories: Optional[str] = Query(None),
    tags: Optional[str] = Query(None),
    featured: Optional[bool] = Query(None)
):
    """GET version of search for simple queries (SEO-friendly URLs)"""
    filters = SearchFilter()
    
    if categories:
        filters.categories = [cat.strip() for cat in categories.split(',') if cat.strip()]
    
    if tags:
        filters.tags = [tag.strip() for tag in tags.split(',') if tag.strip()]
    
    filters.is_featured = featured
    
    search_query = SearchQuery(
        query=q,
        filters=filters,
        page=page,
        page_size=size,
        sort_field=sort,
        sort_order=order,
        highlight=highlight,
        include_content=False
    )
    
    return await blog_search_service.search_blog_posts(search_query)


@router.get("/suggest", response_model=SearchSuggestionResponse)
async def get_search_suggestions(
    q: str = Query(..., min_length=1, max_length=100, description="Query for suggestions"),
    size: int = Query(5, ge=1, le=20, description="Number of suggestions")
):
    """Get search suggestions/autocomplete"""
    try:
        suggestion_query = SearchSuggestionQuery(query=q, size=size)
        return await blog_search_service.suggest(suggestion_query)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Suggestion failed: {str(e)}"
        )


@router.get("/stats", response_model=SearchStats)
async def get_search_statistics():
    """Get search index statistics"""
    try:
        return await blog_search_service.get_search_stats()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get search stats: {str(e)}"
        )


@router.post("/reindex", response_model=BulkIndexingResult)
async def reindex_all_posts(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Reindex all blog posts (admin operation)"""
    try:
        # Import here to avoid circular imports
        from src.blog.service import get_blog_posts
        from src.search.utils import create_blog_post_document
        
        # Get all blog posts
        all_posts = get_blog_posts(db, skip=0, limit=10000, published_only=False)
        
        # Convert to search documents
        search_documents = []
        for post in all_posts:
            search_doc = create_blog_post_document(
                blog_post=post,
                author=post.author,
                category=post.category,
                tags=post.tags
            )
            search_documents.append(search_doc)
        
        # Reindex in background
        background_tasks.add_task(
            blog_search_service.reindex_all,
            search_documents
        )
        
        return BulkIndexingResult(
            success_count=len(search_documents),
            error_count=0,
            took=0  # Background task, so immediate response
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Reindexing failed: {str(e)}"
        )


@router.post("/index/{post_id}")
async def index_single_post(
    post_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Index a single blog post"""
    try:
        # Import here to avoid circular imports
        from src.blog.service import get_blog_post
        from src.search.utils import create_blog_post_document
        
        # Get the blog post
        post = get_blog_post(db, post_id)
        if not post:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Blog post not found"
            )
        
        # Create search document
        search_doc = create_blog_post_document(
            blog_post=post,
            author=post.author,
            category=post.category,
            tags=post.tags
        )
        
        # Index in background
        background_tasks.add_task(
            blog_search_service.index_blog_post,
            search_doc
        )
        
        return {"message": f"Blog post {post_id} queued for indexing"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Indexing failed: {str(e)}"
        )


@router.delete("/index/{post_id}")
async def remove_post_from_index(
    post_id: int,
    background_tasks: BackgroundTasks
):
    """Remove a blog post from search index"""
    try:
        # Delete from index in background
        background_tasks.add_task(
            blog_search_service.delete_blog_post,
            post_id
        )
        
        return {"message": f"Blog post {post_id} queued for removal from index"}
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Index removal failed: {str(e)}"
        )


# Popular/trending searches endpoint
@router.get("/popular")
async def get_popular_searches():
    """Get popular search terms (would require analytics implementation)"""
    # This would require implementing search analytics
    return {
        "popular_searches": [
            "FastAPI",
            "Python",
            "Web Development",
            "API Design",
            "Database"
        ]
    }


# Search by category endpoint
@router.get("/category/{category_slug}", response_model=SearchResponse)
async def search_by_category(
    category_slug: str,
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    sort: SearchSortField = Query(SearchSortField.CREATED_AT)
):
    """Search posts within a specific category"""
    filters = SearchFilter(categories=[category_slug])
    
    search_query = SearchQuery(
        query="*",  # Match all within category
        filters=filters,
        page=page,
        page_size=size,
        sort_field=sort,
        highlight=False
    )
    
    return await blog_search_service.search_blog_posts(search_query)


# Search by tag endpoint
@router.get("/tag/{tag_slug}", response_model=SearchResponse)
async def search_by_tag(
    tag_slug: str,
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    sort: SearchSortField = Query(SearchSortField.CREATED_AT)
):
    """Search posts with a specific tag"""
    filters = SearchFilter(tags=[tag_slug])
    
    search_query = SearchQuery(
        query="*",  # Match all with tag
        filters=filters,
        page=page,
        page_size=size,
        sort_field=sort,
        highlight=False
    )
    
    return await blog_search_service.search_blog_posts(search_query)