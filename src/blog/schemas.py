from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime


# Tag schemas
class TagBase(BaseModel):
    name: str = Field(..., max_length=50)
    slug: str = Field(..., max_length=60)
    description: Optional[str] = None


class TagCreate(TagBase):
    pass


class TagUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=50)
    slug: Optional[str] = Field(None, max_length=60)
    description: Optional[str] = None


class Tag(TagBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


# Category schemas
class CategoryBase(BaseModel):
    name: str = Field(..., max_length=100)
    slug: str = Field(..., max_length=120)
    description: Optional[str] = None
    color: Optional[str] = Field(None, regex=r'^#[0-9a-fA-F]{6}$')  # Hex color validation


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    slug: Optional[str] = Field(None, max_length=120)
    description: Optional[str] = None
    color: Optional[str] = Field(None, regex=r'^#[0-9a-fA-F]{6}$')


class Category(CategoryBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


# Comment schemas
class CommentBase(BaseModel):
    content: str
    author_name: str = Field(..., max_length=100)
    author_email: str = Field(..., max_length=100)


class CommentCreate(CommentBase):
    blog_post_id: int
    parent_id: Optional[int] = None


class CommentUpdate(BaseModel):
    content: Optional[str] = None
    is_approved: Optional[bool] = None


class Comment(CommentBase):
    id: int
    is_approved: bool
    blog_post_id: int
    parent_id: Optional[int]
    created_at: datetime
    replies: List['Comment'] = []
    
    class Config:
        from_attributes = True


# Blog Post schemas
class BlogPostBase(BaseModel):
    title: str = Field(..., max_length=200)
    slug: str = Field(..., max_length=250)
    excerpt: Optional[str] = None
    content: str
    meta_description: Optional[str] = Field(None, max_length=160)
    featured_image: Optional[str] = Field(None, max_length=500)
    is_featured: Optional[bool] = False


class BlogPostCreate(BlogPostBase):
    category_id: Optional[int] = None
    tag_ids: Optional[List[int]] = []


class BlogPostUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    slug: Optional[str] = Field(None, max_length=250)
    excerpt: Optional[str] = None
    content: Optional[str] = None
    meta_description: Optional[str] = Field(None, max_length=160)
    featured_image: Optional[str] = Field(None, max_length=500)
    is_published: Optional[bool] = None
    is_featured: Optional[bool] = None
    category_id: Optional[int] = None
    tag_ids: Optional[List[int]] = None


class BlogPostInDB(BlogPostBase):
    id: int
    author_id: int
    category_id: Optional[int]
    is_published: bool
    view_count: int
    created_at: datetime
    updated_at: datetime
    published_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class BlogPost(BlogPostInDB):
    author: Optional['UserSimple'] = None
    category: Optional[Category] = None
    tags: List[Tag] = []
    comments: List[Comment] = []


class BlogPostSimple(BaseModel):
    id: int
    title: str
    slug: str
    excerpt: Optional[str]
    featured_image: Optional[str]
    is_published: bool
    is_featured: bool
    view_count: int
    created_at: datetime
    published_at: Optional[datetime]
    author: Optional['UserSimple'] = None
    category: Optional[Category] = None
    tags: List[Tag] = []
    
    class Config:
        from_attributes = True


# User simple schema for relationships
class UserSimple(BaseModel):
    id: int
    username: str
    full_name: Optional[str]
    
    class Config:
        from_attributes = True


# Blog statistics
class BlogStats(BaseModel):
    total_posts: int
    published_posts: int
    draft_posts: int
    total_views: int
    total_comments: int
    total_categories: int
    total_tags: int


# Update forward references
Comment.model_rebuild()
BlogPost.model_rebuild()
BlogPostSimple.model_rebuild()