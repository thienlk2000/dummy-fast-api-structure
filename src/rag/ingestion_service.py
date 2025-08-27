import logging
from typing import List, Dict, Any, Optional
import asyncio
from datetime import datetime

from sqlalchemy.orm import Session
from src.db.database import SessionLocal
from src.rag.vector_store import vector_store_manager
from src.core.config import settings

logger = logging.getLogger(__name__)


class IngestionService:
    """Service for ingesting blog data into the vector store"""
    
    def __init__(self):
        self.initialized = False
    
    async def initialize(self):
        """Initialize ingestion service"""
        try:
            # Initialize vector store manager
            if not vector_store_manager.is_initialized():
                await vector_store_manager.initialize()
            
            self.initialized = True
            logger.info("Ingestion service initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize ingestion service: {e}")
            raise
    
    def is_initialized(self) -> bool:
        """Check if ingestion service is initialized"""
        return self.initialized
    
    def _serialize_blog_post(self, blog_post) -> Dict[str, Any]:
        """Convert SQLAlchemy blog post model to dictionary"""
        try:
            return {
                "id": blog_post.id,
                "title": blog_post.title,
                "content": blog_post.content,
                "excerpt": blog_post.excerpt,
                "slug": blog_post.slug,
                "meta_description": blog_post.meta_description,
                "is_published": blog_post.is_published,
                "is_featured": blog_post.is_featured,
                "view_count": blog_post.view_count,
                "created_at": blog_post.created_at.isoformat() if blog_post.created_at else None,
                "updated_at": blog_post.updated_at.isoformat() if blog_post.updated_at else None,
                "category": {
                    "id": blog_post.category.id,
                    "name": blog_post.category.name,
                    "slug": blog_post.category.slug
                } if blog_post.category else None,
                "tags": [
                    {
                        "id": tag.id,
                        "name": tag.name,
                        "slug": tag.slug
                    } for tag in blog_post.tags
                ] if blog_post.tags else []
            }
        except Exception as e:
            logger.error(f"Failed to serialize blog post {blog_post.id}: {e}")
            return {}
    
    async def ingest_single_blog_post(self, post_id: int, db: Session = None) -> bool:
        """
        Ingest a single blog post into the vector store
        
        Args:
            post_id: ID of the blog post to ingest
            db: Optional database session
        
        Returns:
            True if successful, False otherwise
        """
        if not self.is_initialized():
            await self.initialize()
        
        db_session = db or SessionLocal()
        close_db = db is None
        
        try:
            # Import here to avoid circular imports
            from src.blog.models import BlogPost
            
            # Get blog post from database
            blog_post = db_session.query(BlogPost).filter(BlogPost.id == post_id).first()
            
            if not blog_post:
                logger.warning(f"Blog post {post_id} not found")
                return False
            
            # Only ingest published posts
            if not blog_post.is_published:
                logger.info(f"Skipping unpublished blog post {post_id}")
                return True
            
            # Serialize blog post
            serialized_post = self._serialize_blog_post(blog_post)
            
            if not serialized_post:
                logger.error(f"Failed to serialize blog post {post_id}")
                return False
            
            # Remove existing chunks for this post (in case of update)
            await vector_store_manager.delete_blog_post(post_id)
            
            # Add to vector store
            success = await vector_store_manager.add_blog_post(serialized_post)
            
            if success:
                logger.info(f"Successfully ingested blog post {post_id}: {blog_post.title}")
            else:
                logger.error(f"Failed to ingest blog post {post_id}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to ingest blog post {post_id}: {e}")
            return False
        
        finally:
            if close_db:
                db_session.close()
    
    async def ingest_all_blog_posts(
        self, 
        batch_size: int = 10, 
        published_only: bool = True,
        reset_store: bool = False
    ) -> Dict[str, Any]:
        """
        Ingest all blog posts from the database into the vector store
        
        Args:
            batch_size: Number of posts to process in each batch
            published_only: Whether to ingest only published posts
            reset_store: Whether to reset the vector store before ingesting
        
        Returns:
            Dict with ingestion statistics
        """
        if not self.is_initialized():
            await self.initialize()
        
        start_time = datetime.now()
        stats = {
            "total_posts": 0,
            "ingested_posts": 0,
            "failed_posts": 0,
            "skipped_posts": 0,
            "processing_time": 0,
            "reset_performed": reset_store
        }
        
        try:
            # Reset vector store if requested
            if reset_store:
                logger.info("Resetting vector store before ingestion")
                reset_success = await vector_store_manager.reset_store()
                if not reset_success:
                    logger.warning("Failed to reset vector store, continuing anyway")
            
            # Import here to avoid circular imports
            from src.blog.models import BlogPost
            
            db = SessionLocal()
            
            try:
                # Build query
                query = db.query(BlogPost)
                
                if published_only:
                    query = query.filter(BlogPost.is_published == True)
                
                # Get total count
                stats["total_posts"] = query.count()
                logger.info(f"Found {stats['total_posts']} blog posts to ingest")
                
                if stats["total_posts"] == 0:
                    return stats
                
                # Process in batches
                offset = 0
                
                while offset < stats["total_posts"]:
                    # Get batch of posts
                    batch_posts = query.offset(offset).limit(batch_size).all()
                    
                    if not batch_posts:
                        break
                    
                    logger.info(f"Processing batch {offset//batch_size + 1}: {len(batch_posts)} posts")
                    
                    # Serialize batch
                    serialized_posts = []
                    for post in batch_posts:
                        serialized_post = self._serialize_blog_post(post)
                        if serialized_post:
                            serialized_posts.append(serialized_post)
                        else:
                            stats["failed_posts"] += 1
                    
                    # Ingest batch
                    if serialized_posts:
                        batch_result = await vector_store_manager.add_multiple_blog_posts(serialized_posts)
                        stats["ingested_posts"] += batch_result.get("success", 0)
                        stats["failed_posts"] += batch_result.get("failed", 0)
                    
                    offset += batch_size
                
                # Calculate statistics
                stats["skipped_posts"] = stats["total_posts"] - stats["ingested_posts"] - stats["failed_posts"]
                
                processing_time = (datetime.now() - start_time).total_seconds()
                stats["processing_time"] = processing_time
                
                logger.info(f"Ingestion completed: {stats['ingested_posts']} success, {stats['failed_posts']} failed, {stats['skipped_posts']} skipped in {processing_time:.2f}s")
                
                return stats
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to ingest all blog posts: {e}")
            stats["error"] = str(e)
            stats["processing_time"] = (datetime.now() - start_time).total_seconds()
            return stats
    
    async def ingest_posts_by_category(self, category_id: int, batch_size: int = 10) -> Dict[str, Any]:
        """
        Ingest all blog posts from a specific category
        
        Args:
            category_id: ID of the category
            batch_size: Number of posts to process in each batch
        
        Returns:
            Dict with ingestion statistics
        """
        if not self.is_initialized():
            await self.initialize()
        
        start_time = datetime.now()
        stats = {
            "category_id": category_id,
            "total_posts": 0,
            "ingested_posts": 0,
            "failed_posts": 0,
            "processing_time": 0
        }
        
        try:
            # Import here to avoid circular imports
            from src.blog.models import BlogPost
            
            db = SessionLocal()
            
            try:
                # Get posts from category
                posts = db.query(BlogPost).filter(
                    BlogPost.category_id == category_id,
                    BlogPost.is_published == True
                ).all()
                
                stats["total_posts"] = len(posts)
                logger.info(f"Found {stats['total_posts']} published posts in category {category_id}")
                
                if stats["total_posts"] == 0:
                    return stats
                
                # Serialize all posts
                serialized_posts = []
                for post in posts:
                    serialized_post = self._serialize_blog_post(post)
                    if serialized_post:
                        serialized_posts.append(serialized_post)
                    else:
                        stats["failed_posts"] += 1
                
                # Ingest posts
                if serialized_posts:
                    result = await vector_store_manager.add_multiple_blog_posts(serialized_posts)
                    stats["ingested_posts"] = result.get("success", 0)
                    stats["failed_posts"] += result.get("failed", 0)
                
                processing_time = (datetime.now() - start_time).total_seconds()
                stats["processing_time"] = processing_time
                
                logger.info(f"Category ingestion completed: {stats['ingested_posts']} success, {stats['failed_posts']} failed in {processing_time:.2f}s")
                
                return stats
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to ingest posts from category {category_id}: {e}")
            stats["error"] = str(e)
            stats["processing_time"] = (datetime.now() - start_time).total_seconds()
            return stats
    
    async def remove_blog_post_from_vector_store(self, post_id: int) -> bool:
        """
        Remove a blog post from the vector store
        
        Args:
            post_id: ID of the blog post to remove
        
        Returns:
            True if successful, False otherwise
        """
        if not self.is_initialized():
            await self.initialize()
        
        try:
            success = await vector_store_manager.delete_blog_post(post_id)
            
            if success:
                logger.info(f"Successfully removed blog post {post_id} from vector store")
            else:
                logger.warning(f"Failed to remove blog post {post_id} from vector store")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to remove blog post {post_id} from vector store: {e}")
            return False
    
    async def update_blog_post_in_vector_store(self, post_id: int, db: Session = None) -> bool:
        """
        Update a blog post in the vector store (remove old, add new)
        
        This is equivalent to calling remove_blog_post_from_vector_store 
        followed by ingest_single_blog_post
        
        Args:
            post_id: ID of the blog post to update
            db: Optional database session
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Remove existing version
            await self.remove_blog_post_from_vector_store(post_id)
            
            # Add updated version
            success = await self.ingest_single_blog_post(post_id, db)
            
            if success:
                logger.info(f"Successfully updated blog post {post_id} in vector store")
            else:
                logger.error(f"Failed to update blog post {post_id} in vector store")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to update blog post {post_id} in vector store: {e}")
            return False
    
    async def get_ingestion_stats(self) -> Dict[str, Any]:
        """Get ingestion service statistics"""
        try:
            vector_stats = await vector_store_manager.get_stats()
            
            return {
                "service_initialized": self.initialized,
                "vector_store_stats": vector_stats,
                "ingestion_settings": {
                    "enable_rag": settings.enable_rag,
                    "vector_db_type": settings.vector_db_type,
                    "chunk_size": settings.chunk_size,
                    "chunk_overlap": settings.chunk_overlap
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to get ingestion stats: {e}")
            return {"error": str(e)}


# Global ingestion service instance
ingestion_service = IngestionService()