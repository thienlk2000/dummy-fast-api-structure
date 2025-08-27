from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Table
from sqlalchemy.orm import relationship
from datetime import datetime

from src.db.database import Base

# Association table for many-to-many relationship between blog posts and tags
blog_post_tags = Table(
    'blog_post_tags',
    Base.metadata,
    Column('blog_post_id', Integer, ForeignKey('blog_posts.id'), primary_key=True),
    Column('tag_id', Integer, ForeignKey('tags.id'), primary_key=True)
)


class BlogPost(Base):
    __tablename__ = "blog_posts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), index=True, nullable=False)
    slug = Column(String(250), unique=True, index=True, nullable=False)
    excerpt = Column(Text)  # Short description for previews
    content = Column(Text, nullable=False)
    meta_description = Column(String(160))  # SEO meta description
    featured_image = Column(String(500))  # URL to featured image
    is_published = Column(Boolean, default=False)
    is_featured = Column(Boolean, default=False)
    view_count = Column(Integer, default=0)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    published_at = Column(DateTime, nullable=True)

    # Relationships
    author = relationship("User", back_populates="blog_posts")
    category = relationship("Category", back_populates="blog_posts")
    tags = relationship("Tag", secondary=blog_post_tags, back_populates="blog_posts")
    comments = relationship("Comment", back_populates="blog_post", cascade="all, delete-orphan")


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, index=True, nullable=False)
    slug = Column(String(120), unique=True, index=True, nullable=False)
    description = Column(Text)
    color = Column(String(7))  # Hex color code
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    blog_posts = relationship("BlogPost", back_populates="category")


class Tag(Base):
    __tablename__ = "tags"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, index=True, nullable=False)
    slug = Column(String(60), unique=True, index=True, nullable=False)
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    blog_posts = relationship("BlogPost", secondary=blog_post_tags, back_populates="tags")


class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=False)
    author_name = Column(String(100), nullable=False)
    author_email = Column(String(100), nullable=False)
    is_approved = Column(Boolean, default=False)
    blog_post_id = Column(Integer, ForeignKey("blog_posts.id"), nullable=False)
    parent_id = Column(Integer, ForeignKey("comments.id"), nullable=True)  # For nested comments
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    blog_post = relationship("BlogPost", back_populates="comments")
    parent = relationship("Comment", remote_side=[id], back_populates="replies")
    replies = relationship("Comment", back_populates="parent", cascade="all, delete-orphan")