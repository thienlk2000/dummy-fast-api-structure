from typing import Optional
from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.db.database import get_db
from src.blog import service


def get_existing_blog_post(post_id: int, db: Session = Depends(get_db)):
    """Dependency to get an existing blog post or raise 404"""
    post = service.get_blog_post(db, post_id)
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Blog post not found"
        )
    return post


def get_existing_category(category_id: int, db: Session = Depends(get_db)):
    """Dependency to get an existing category or raise 404"""
    category = service.get_category(db, category_id)
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found"
        )
    return category


def get_existing_tag(tag_id: int, db: Session = Depends(get_db)):
    """Dependency to get an existing tag or raise 404"""
    tag = service.get_tag(db, tag_id)
    if not tag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found"
        )
    return tag


def validate_blog_post_owner(post_id: int, user_id: int, db: Session = Depends(get_db)):
    """Dependency to validate that the user owns the blog post"""
    post = service.get_blog_post(db, post_id)
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Blog post not found"
        )
    
    if post.author_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this blog post"
        )
    
    return post


def validate_published_blog_post(post_id: int, db: Session = Depends(get_db)):
    """Dependency to get a published blog post for public access"""
    post = service.get_blog_post(db, post_id)
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Blog post not found"
        )
    
    if not post.is_published:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Blog post not found"
        )
    
    return post


def validate_slug_uniqueness(slug: str, exclude_id: Optional[int] = None, db: Session = Depends(get_db)):
    """Dependency to validate slug uniqueness"""
    existing = service.get_blog_post_by_slug(db, slug)
    if existing and (exclude_id is None or existing.id != exclude_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Slug already exists"
        )
    return slug