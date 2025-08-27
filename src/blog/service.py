from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, desc, asc
from datetime import datetime
import re
import asyncio
import logging

from src.blog import models, schemas

logger = logging.getLogger(__name__)


def create_slug(title: str) -> str:
    """Create URL-friendly slug from title"""
    slug = re.sub(r'[^\w\s-]', '', title.lower())
    slug = re.sub(r'[-\s]+', '-', slug)
    return slug.strip('-')


# Blog Post services
def get_blog_post(db: Session, post_id: int) -> Optional[models.BlogPost]:
    return db.query(models.BlogPost).options(
        joinedload(models.BlogPost.author),
        joinedload(models.BlogPost.category),
        joinedload(models.BlogPost.tags),
        joinedload(models.BlogPost.comments)
    ).filter(models.BlogPost.id == post_id).first()


def get_blog_post_by_slug(db: Session, slug: str) -> Optional[models.BlogPost]:
    return db.query(models.BlogPost).options(
        joinedload(models.BlogPost.author),
        joinedload(models.BlogPost.category),
        joinedload(models.BlogPost.tags),
        joinedload(models.BlogPost.comments)
    ).filter(models.BlogPost.slug == slug).first()


def get_blog_posts(
    db: Session, 
    skip: int = 0, 
    limit: int = 100,
    published_only: bool = True,
    category_id: Optional[int] = None,
    tag_id: Optional[int] = None,
    author_id: Optional[int] = None,
    featured_only: bool = False,
    search: Optional[str] = None,
    order_by: str = 'created_at',
    order_direction: str = 'desc'
) -> List[models.BlogPost]:
    query = db.query(models.BlogPost).options(
        joinedload(models.BlogPost.author),
        joinedload(models.BlogPost.category),
        joinedload(models.BlogPost.tags)
    )
    
    if published_only:
        query = query.filter(models.BlogPost.is_published == True)
    
    if category_id:
        query = query.filter(models.BlogPost.category_id == category_id)
    
    if tag_id:
        query = query.filter(models.BlogPost.tags.any(models.Tag.id == tag_id))
    
    if author_id:
        query = query.filter(models.BlogPost.author_id == author_id)
    
    if featured_only:
        query = query.filter(models.BlogPost.is_featured == True)
    
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                models.BlogPost.title.ilike(search_term),
                models.BlogPost.content.ilike(search_term),
                models.BlogPost.excerpt.ilike(search_term)
            )
        )
    
    # Order by
    if hasattr(models.BlogPost, order_by):
        order_column = getattr(models.BlogPost, order_by)
        if order_direction.lower() == 'desc':
            query = query.order_by(desc(order_column))
        else:
            query = query.order_by(asc(order_column))
    
    return query.offset(skip).limit(limit).all()


def create_blog_post(
    db: Session, 
    post: schemas.BlogPostCreate, 
    author_id: int
) -> models.BlogPost:
    # Generate slug if not provided or ensure uniqueness
    slug = post.slug or create_slug(post.title)
    original_slug = slug
    counter = 1
    
    while db.query(models.BlogPost).filter(models.BlogPost.slug == slug).first():
        slug = f"{original_slug}-{counter}"
        counter += 1
    
    db_post = models.BlogPost(
        title=post.title,
        slug=slug,
        excerpt=post.excerpt,
        content=post.content,
        meta_description=post.meta_description,
        featured_image=post.featured_image,
        is_featured=post.is_featured or False,
        author_id=author_id,
        category_id=post.category_id
    )
    
    db.add(db_post)
    db.flush()  # Get the ID without committing
    
    # Add tags
    if post.tag_ids:
        tags = db.query(models.Tag).filter(models.Tag.id.in_(post.tag_ids)).all()
        db_post.tags = tags
    
    db.commit()
    db.refresh(db_post)
    
    # Index in Elasticsearch (async)
    try:
        asyncio.create_task(sync_blog_post_to_search(db_post))
    except Exception as e:
        logger.error(f"Failed to sync blog post {db_post.id} to search: {e}")
    
    return db_post


def update_blog_post(
    db: Session, 
    post_id: int, 
    post_update: schemas.BlogPostUpdate
) -> Optional[models.BlogPost]:
    db_post = db.query(models.BlogPost).filter(models.BlogPost.id == post_id).first()
    if not db_post:
        return None
    
    update_data = post_update.dict(exclude_unset=True)
    
    # Handle slug update
    if 'slug' in update_data or 'title' in update_data:
        new_slug = update_data.get('slug') or create_slug(update_data.get('title', db_post.title))
        if new_slug != db_post.slug:
            # Ensure slug uniqueness
            original_slug = new_slug
            counter = 1
            while db.query(models.BlogPost).filter(
                and_(models.BlogPost.slug == new_slug, models.BlogPost.id != post_id)
            ).first():
                new_slug = f"{original_slug}-{counter}"
                counter += 1
            update_data['slug'] = new_slug
    
    # Handle publishing
    if 'is_published' in update_data and update_data['is_published'] and not db_post.published_at:
        update_data['published_at'] = datetime.utcnow()
    elif 'is_published' in update_data and not update_data['is_published']:
        update_data['published_at'] = None
    
    # Handle tags
    if 'tag_ids' in update_data:
        tag_ids = update_data.pop('tag_ids')
        if tag_ids is not None:
            tags = db.query(models.Tag).filter(models.Tag.id.in_(tag_ids)).all()
            db_post.tags = tags
    
    # Update other fields
    for key, value in update_data.items():
        setattr(db_post, key, value)
    
    db_post.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(db_post)
    
    # Index in Elasticsearch (async)
    try:
        asyncio.create_task(sync_blog_post_to_search(db_post))
    except Exception as e:
        logger.error(f"Failed to sync updated blog post {db_post.id} to search: {e}")
    
    return db_post


def delete_blog_post(db: Session, post_id: int) -> bool:
    db_post = db.query(models.BlogPost).filter(models.BlogPost.id == post_id).first()
    if db_post:
        db.delete(db_post)
        db.commit()
        
        # Remove from Elasticsearch (async)
        try:
            asyncio.create_task(remove_blog_post_from_search(post_id))
        except Exception as e:
            logger.error(f"Failed to remove blog post {post_id} from search: {e}")
        
        return True
    return False


def increment_view_count(db: Session, post_id: int) -> bool:
    db_post = db.query(models.BlogPost).filter(models.BlogPost.id == post_id).first()
    if db_post:
        db_post.view_count += 1
        db.commit()
        return True
    return False


# Category services
def get_categories(db: Session, skip: int = 0, limit: int = 100) -> List[models.Category]:
    return db.query(models.Category).offset(skip).limit(limit).all()


def get_category(db: Session, category_id: int) -> Optional[models.Category]:
    return db.query(models.Category).filter(models.Category.id == category_id).first()


def get_category_by_slug(db: Session, slug: str) -> Optional[models.Category]:
    return db.query(models.Category).filter(models.Category.slug == slug).first()


def create_category(db: Session, category: schemas.CategoryCreate) -> models.Category:
    slug = category.slug or create_slug(category.name)
    db_category = models.Category(
        name=category.name,
        slug=slug,
        description=category.description,
        color=category.color
    )
    db.add(db_category)
    db.commit()
    db.refresh(db_category)
    return db_category


def update_category(
    db: Session, 
    category_id: int, 
    category_update: schemas.CategoryUpdate
) -> Optional[models.Category]:
    db_category = db.query(models.Category).filter(models.Category.id == category_id).first()
    if db_category:
        update_data = category_update.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_category, key, value)
        db.commit()
        db.refresh(db_category)
    return db_category


def delete_category(db: Session, category_id: int) -> bool:
    db_category = db.query(models.Category).filter(models.Category.id == category_id).first()
    if db_category:
        db.delete(db_category)
        db.commit()
        return True
    return False


# Tag services
def get_tags(db: Session, skip: int = 0, limit: int = 100) -> List[models.Tag]:
    return db.query(models.Tag).offset(skip).limit(limit).all()


def get_tag(db: Session, tag_id: int) -> Optional[models.Tag]:
    return db.query(models.Tag).filter(models.Tag.id == tag_id).first()


def get_tag_by_slug(db: Session, slug: str) -> Optional[models.Tag]:
    return db.query(models.Tag).filter(models.Tag.slug == slug).first()


def create_tag(db: Session, tag: schemas.TagCreate) -> models.Tag:
    slug = tag.slug or create_slug(tag.name)
    db_tag = models.Tag(
        name=tag.name,
        slug=slug,
        description=tag.description
    )
    db.add(db_tag)
    db.commit()
    db.refresh(db_tag)
    return db_tag


def update_tag(
    db: Session, 
    tag_id: int, 
    tag_update: schemas.TagUpdate
) -> Optional[models.Tag]:
    db_tag = db.query(models.Tag).filter(models.Tag.id == tag_id).first()
    if db_tag:
        update_data = tag_update.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_tag, key, value)
        db.commit()
        db.refresh(db_tag)
    return db_tag


def delete_tag(db: Session, tag_id: int) -> bool:
    db_tag = db.query(models.Tag).filter(models.Tag.id == tag_id).first()
    if db_tag:
        db.delete(db_tag)
        db.commit()
        return True
    return False


# Comment services
def get_comments_by_post(
    db: Session, 
    post_id: int, 
    approved_only: bool = True,
    skip: int = 0, 
    limit: int = 100
) -> List[models.Comment]:
    query = db.query(models.Comment).filter(models.Comment.blog_post_id == post_id)
    
    if approved_only:
        query = query.filter(models.Comment.is_approved == True)
    
    # Get only root comments (no parent)
    query = query.filter(models.Comment.parent_id.is_(None))
    
    return query.order_by(models.Comment.created_at.desc()).offset(skip).limit(limit).all()


def create_comment(db: Session, comment: schemas.CommentCreate) -> models.Comment:
    db_comment = models.Comment(
        content=comment.content,
        author_name=comment.author_name,
        author_email=comment.author_email,
        blog_post_id=comment.blog_post_id,
        parent_id=comment.parent_id
    )
    db.add(db_comment)
    db.commit()
    db.refresh(db_comment)
    return db_comment


def approve_comment(db: Session, comment_id: int) -> Optional[models.Comment]:
    db_comment = db.query(models.Comment).filter(models.Comment.id == comment_id).first()
    if db_comment:
        db_comment.is_approved = True
        db.commit()
        db.refresh(db_comment)
    return db_comment


def delete_comment(db: Session, comment_id: int) -> bool:
    db_comment = db.query(models.Comment).filter(models.Comment.id == comment_id).first()
    if db_comment:
        db.delete(db_comment)
        db.commit()
        return True
    return False


# Statistics
def get_blog_stats(db: Session) -> schemas.BlogStats:
    total_posts = db.query(models.BlogPost).count()
    published_posts = db.query(models.BlogPost).filter(models.BlogPost.is_published == True).count()
    draft_posts = total_posts - published_posts
    
    total_views = db.query(models.BlogPost).with_entities(
        db.func.sum(models.BlogPost.view_count)
    ).scalar() or 0
    
    total_comments = db.query(models.Comment).count()
    total_categories = db.query(models.Category).count()
    total_tags = db.query(models.Tag).count()
    
    return schemas.BlogStats(
        total_posts=total_posts,
        published_posts=published_posts,
        draft_posts=draft_posts,
        total_views=total_views,
        total_comments=total_comments,
        total_categories=total_categories,
        total_tags=total_tags
    )


# Search integration functions
async def sync_blog_post_to_search(blog_post: models.BlogPost):
    """Sync blog post to Elasticsearch index"""
    try:
        from src.search.service import blog_search_service
        from src.search.utils import create_blog_post_document
        
        # Create search document
        search_doc = create_blog_post_document(
            blog_post=blog_post,
            author=blog_post.author,
            category=blog_post.category,
            tags=blog_post.tags
        )
        
        # Index the document
        await blog_search_service.index_blog_post(search_doc)
        logger.info(f"Successfully synced blog post {blog_post.id} to search index")
        
    except Exception as e:
        logger.error(f"Failed to sync blog post {blog_post.id} to search: {e}")


async def remove_blog_post_from_search(post_id: int):
    """Remove blog post from Elasticsearch index"""
    try:
        from src.search.service import blog_search_service
        
        await blog_search_service.delete_blog_post(post_id)
        logger.info(f"Successfully removed blog post {post_id} from search index")
        
    except Exception as e:
        logger.error(f"Failed to remove blog post {post_id} from search: {e}")


def sync_all_blog_posts_to_search(db: Session):
    """Sync all blog posts to search index (for initial indexing or reindexing)"""
    try:
        from src.search.service import blog_search_service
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
        
        # Bulk index (this should be called in an async context)
        return search_documents
        
    except Exception as e:
        logger.error(f"Failed to prepare blog posts for search sync: {e}")
        return []