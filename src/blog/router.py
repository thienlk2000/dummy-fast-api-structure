from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from src.db.database import get_db
from src.blog import schemas, service

router = APIRouter()


# Blog Posts endpoints
@router.get("/posts/", response_model=List[schemas.BlogPostSimple])
async def get_blog_posts(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    published_only: bool = Query(True),
    category_id: Optional[int] = Query(None),
    tag_id: Optional[int] = Query(None),
    author_id: Optional[int] = Query(None),
    featured_only: bool = Query(False),
    search: Optional[str] = Query(None, max_length=100),
    order_by: str = Query('created_at'),
    order_direction: str = Query('desc', regex='^(asc|desc)$'),
    db: Session = Depends(get_db)
):
    posts = service.get_blog_posts(
        db=db,
        skip=skip,
        limit=limit,
        published_only=published_only,
        category_id=category_id,
        tag_id=tag_id,
        author_id=author_id,
        featured_only=featured_only,
        search=search,
        order_by=order_by,
        order_direction=order_direction
    )
    return posts


@router.get("/posts/{post_id}", response_model=schemas.BlogPost)
async def get_blog_post(
    post_id: int,
    db: Session = Depends(get_db),
    increment_views: bool = Query(True)
):
    post = service.get_blog_post(db, post_id=post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Blog post not found")
    
    if increment_views and post.is_published:
        service.increment_view_count(db, post_id)
    
    return post


@router.get("/posts/slug/{slug}", response_model=schemas.BlogPost)
async def get_blog_post_by_slug(
    slug: str,
    db: Session = Depends(get_db),
    increment_views: bool = Query(True)
):
    post = service.get_blog_post_by_slug(db, slug=slug)
    if post is None:
        raise HTTPException(status_code=404, detail="Blog post not found")
    
    if increment_views and post.is_published:
        service.increment_view_count(db, post.id)
    
    return post


@router.post("/posts/", response_model=schemas.BlogPost, status_code=status.HTTP_201_CREATED)
async def create_blog_post(
    post: schemas.BlogPostCreate,
    author_id: int,  # This should come from authentication in real implementation
    auto_categorize: bool = Query(False, description="Automatically categorize using AI"),
    db: Session = Depends(get_db)
):
    # Create the blog post first
    created_post = service.create_blog_post(db=db, post=post, author_id=author_id)
    
    # Auto-categorize if requested and enabled
    if auto_categorize and not post.category_id:
        try:
            from src.core.config import settings
            from src.ai.service import ai_categorization_service
            from src.ai.schemas import CategorizationRequest
            
            if settings.enable_ai_categorization:
                # Get existing categories
                existing_categories = [cat.name for cat in service.get_categories(db, limit=100)]
                
                # Create categorization request
                cat_request = CategorizationRequest(
                    title=created_post.title,
                    content=created_post.content,
                    existing_categories=existing_categories
                )
                
                # Get AI categorization
                cat_result = await ai_categorization_service.categorize_blog_post(cat_request)
                
                if cat_result.suggested_category != "Uncategorized":
                    # Find or create category
                    category_slug = cat_result.suggested_category.lower().replace(" ", "-")
                    category = service.get_category_by_slug(db, category_slug)
                    
                    if not category:
                        # Create new category
                        from src.blog.schemas import CategoryCreate
                        category_data = CategoryCreate(
                            name=cat_result.suggested_category,
                            slug=category_slug,
                            description=f"Auto-generated category: {cat_result.suggested_category}"
                        )
                        category = service.create_category(db, category_data)
                    
                    # Update blog post with category
                    created_post.category_id = category.id
                    db.commit()
                    db.refresh(created_post)
        except Exception as e:
            # Log error but don't fail the post creation
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Auto-categorization failed for post {created_post.id}: {e}")
    
    return created_post


@router.put("/posts/{post_id}", response_model=schemas.BlogPost)
async def update_blog_post(
    post_id: int,
    post_update: schemas.BlogPostUpdate,
    db: Session = Depends(get_db)
):
    updated_post = service.update_blog_post(db, post_id=post_id, post_update=post_update)
    if updated_post is None:
        raise HTTPException(status_code=404, detail="Blog post not found")
    return updated_post


@router.delete("/posts/{post_id}")
async def delete_blog_post(post_id: int, db: Session = Depends(get_db)):
    deleted = service.delete_blog_post(db, post_id=post_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Blog post not found")
    return {"message": "Blog post deleted successfully"}


# Categories endpoints
@router.get("/categories/", response_model=List[schemas.Category])
async def get_categories(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db)
):
    return service.get_categories(db, skip=skip, limit=limit)


@router.get("/categories/{category_id}", response_model=schemas.Category)
async def get_category(category_id: int, db: Session = Depends(get_db)):
    category = service.get_category(db, category_id=category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


@router.get("/categories/slug/{slug}", response_model=schemas.Category)
async def get_category_by_slug(slug: str, db: Session = Depends(get_db)):
    category = service.get_category_by_slug(db, slug=slug)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


@router.post("/categories/", response_model=schemas.Category, status_code=status.HTTP_201_CREATED)
async def create_category(
    category: schemas.CategoryCreate,
    db: Session = Depends(get_db)
):
    # Check if category with same name or slug already exists
    existing = service.get_category_by_slug(db, category.slug)
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Category with this slug already exists"
        )
    return service.create_category(db=db, category=category)


@router.put("/categories/{category_id}", response_model=schemas.Category)
async def update_category(
    category_id: int,
    category_update: schemas.CategoryUpdate,
    db: Session = Depends(get_db)
):
    updated_category = service.update_category(db, category_id=category_id, category_update=category_update)
    if updated_category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return updated_category


@router.delete("/categories/{category_id}")
async def delete_category(category_id: int, db: Session = Depends(get_db)):
    deleted = service.delete_category(db, category_id=category_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Category not found")
    return {"message": "Category deleted successfully"}


# Tags endpoints
@router.get("/tags/", response_model=List[schemas.Tag])
async def get_tags(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db)
):
    return service.get_tags(db, skip=skip, limit=limit)


@router.get("/tags/{tag_id}", response_model=schemas.Tag)
async def get_tag(tag_id: int, db: Session = Depends(get_db)):
    tag = service.get_tag(db, tag_id=tag_id)
    if tag is None:
        raise HTTPException(status_code=404, detail="Tag not found")
    return tag


@router.get("/tags/slug/{slug}", response_model=schemas.Tag)
async def get_tag_by_slug(slug: str, db: Session = Depends(get_db)):
    tag = service.get_tag_by_slug(db, slug=slug)
    if tag is None:
        raise HTTPException(status_code=404, detail="Tag not found")
    return tag


@router.post("/tags/", response_model=schemas.Tag, status_code=status.HTTP_201_CREATED)
async def create_tag(
    tag: schemas.TagCreate,
    db: Session = Depends(get_db)
):
    # Check if tag with same name or slug already exists
    existing = service.get_tag_by_slug(db, tag.slug)
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Tag with this slug already exists"
        )
    return service.create_tag(db=db, tag=tag)


@router.put("/tags/{tag_id}", response_model=schemas.Tag)
async def update_tag(
    tag_id: int,
    tag_update: schemas.TagUpdate,
    db: Session = Depends(get_db)
):
    updated_tag = service.update_tag(db, tag_id=tag_id, tag_update=tag_update)
    if updated_tag is None:
        raise HTTPException(status_code=404, detail="Tag not found")
    return updated_tag


@router.delete("/tags/{tag_id}")
async def delete_tag(tag_id: int, db: Session = Depends(get_db)):
    deleted = service.delete_tag(db, tag_id=tag_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Tag not found")
    return {"message": "Tag deleted successfully"}


# Comments endpoints
@router.get("/posts/{post_id}/comments", response_model=List[schemas.Comment])
async def get_comments(
    post_id: int,
    approved_only: bool = Query(True),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    return service.get_comments_by_post(
        db,
        post_id=post_id,
        approved_only=approved_only,
        skip=skip,
        limit=limit
    )


@router.post("/comments/", response_model=schemas.Comment, status_code=status.HTTP_201_CREATED)
async def create_comment(
    comment: schemas.CommentCreate,
    db: Session = Depends(get_db)
):
    # Verify that the blog post exists
    post = service.get_blog_post(db, comment.blog_post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Blog post not found")
    
    # Verify parent comment exists if provided
    if comment.parent_id:
        parent = db.query(service.models.Comment).filter(
            service.models.Comment.id == comment.parent_id
        ).first()
        if not parent:
            raise HTTPException(status_code=404, detail="Parent comment not found")
    
    return service.create_comment(db=db, comment=comment)


@router.put("/comments/{comment_id}/approve")
async def approve_comment(comment_id: int, db: Session = Depends(get_db)):
    comment = service.approve_comment(db, comment_id=comment_id)
    if comment is None:
        raise HTTPException(status_code=404, detail="Comment not found")
    return {"message": "Comment approved successfully"}


@router.delete("/comments/{comment_id}")
async def delete_comment(comment_id: int, db: Session = Depends(get_db)):
    deleted = service.delete_comment(db, comment_id=comment_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Comment not found")
    return {"message": "Comment deleted successfully"}


# Statistics endpoint
@router.get("/stats", response_model=schemas.BlogStats)
async def get_blog_statistics(db: Session = Depends(get_db)):
    return service.get_blog_stats(db)


# AI-powered categorization endpoints
@router.post("/posts/{post_id}/categorize")
async def auto_categorize_blog_post(
    post_id: int,
    update_post: bool = Query(True, description="Whether to update the blog post with suggested category"),
    db: Session = Depends(get_db)
):
    """Auto-categorize a blog post using AI"""
    try:
        from src.core.config import settings
        from src.ai.service import ai_categorization_service
        from src.ai.schemas import CategorizationRequest
        
        if not settings.enable_ai_categorization:
            raise HTTPException(
                status_code=503,
                detail="AI categorization is currently disabled"
            )
        
        # Get the blog post
        blog_post = service.get_blog_post(db, post_id)
        if not blog_post:
            raise HTTPException(status_code=404, detail="Blog post not found")
        
        # Get existing categories
        existing_categories = [cat.name for cat in service.get_categories(db, limit=100)]
        
        # Create categorization request
        cat_request = CategorizationRequest(
            title=blog_post.title,
            content=blog_post.content,
            existing_categories=existing_categories
        )
        
        # Get AI categorization
        cat_result = await ai_categorization_service.categorize_blog_post(cat_request)
        
        # Update blog post if requested
        category_updated = False
        if update_post and cat_result.suggested_category != "Uncategorized":
            # Find or create category
            category_slug = cat_result.suggested_category.lower().replace(" ", "-")
            category = service.get_category_by_slug(db, category_slug)
            
            if not category:
                # Create new category
                category_data = schemas.CategoryCreate(
                    name=cat_result.suggested_category,
                    slug=category_slug,
                    description=f"Auto-generated category: {cat_result.suggested_category}"
                )
                category = service.create_category(db, category_data)
            
            # Update blog post with category
            blog_post.category_id = category.id
            db.commit()
            db.refresh(blog_post)
            category_updated = True
        
        return {
            "post_id": post_id,
            "current_category": blog_post.category.name if blog_post.category else None,
            "suggested_category": cat_result.suggested_category,
            "confidence_score": cat_result.confidence_score,
            "is_new_category": cat_result.is_new_category,
            "category_updated": category_updated,
            "processing_time": cat_result.processing_time
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Auto-categorization failed: {str(e)}"
        )


@router.post("/posts/{post_id}/analyze")
async def analyze_blog_post_content(
    post_id: int,
    db: Session = Depends(get_db)
):
    """Analyze blog post content using AI"""
    try:
        from src.core.config import settings
        from src.ai.service import ai_categorization_service
        from src.ai.schemas import ContentAnalysisRequest
        
        if not settings.enable_ai_categorization:
            raise HTTPException(
                status_code=503,
                detail="AI analysis is currently disabled"
            )
        
        # Get the blog post
        blog_post = service.get_blog_post(db, post_id)
        if not blog_post:
            raise HTTPException(status_code=404, detail="Blog post not found")
        
        # Create analysis request
        analysis_request = ContentAnalysisRequest(
            title=blog_post.title,
            content=blog_post.content
        )
        
        # Get AI analysis
        analysis_result = await ai_categorization_service.analyze_content(analysis_request)
        
        return {
            "post_id": post_id,
            "analysis": analysis_result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Content analysis failed: {str(e)}"
        )