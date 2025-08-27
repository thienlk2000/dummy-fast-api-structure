#!/usr/bin/env python3
"""
Cleanup service for automated data maintenance tasks
"""

import logging
import asyncio
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import and_, func

from src.core.config import settings
from src.core.database import SessionLocal
from src.blog.models import BlogPost, User, Category
from src.search.service import SearchService
from src.rag.ingestion_service import IngestionService
from .schemas import (
    CleanupConfig, CleanupResult, CleanupType, TaskStatus,
    BlogCleanupStats
)

logger = logging.getLogger(__name__)


class BlogCleanupService:
    """Service for cleaning up old blog posts"""
    
    def __init__(self):
        self.search_service: Optional[SearchService] = None
        self.rag_service: Optional[IngestionService] = None
        self._initialize_services()
    
    def _initialize_services(self):
        """Initialize optional services"""
        try:
            self.search_service = SearchService()
            logger.info("Search service initialized for cleanup")
        except Exception as e:
            logger.warning(f"Search service not available for cleanup: {e}")
        
        try:
            if settings.enable_rag:
                self.rag_service = IngestionService()
                logger.info("RAG service initialized for cleanup")
        except Exception as e:
            logger.warning(f"RAG service not available for cleanup: {e}")
    
    async def cleanup_old_blogs(self, config: CleanupConfig) -> CleanupResult:
        """Clean up blog posts older than specified retention period"""
        start_time = datetime.utcnow()
        result = CleanupResult(
            cleanup_type=CleanupType.BLOG_POSTS,
            status=TaskStatus.RUNNING,
            start_time=start_time,
            config_used=config
        )
        
        stats = BlogCleanupStats()
        db: Optional[Session] = None
        
        try:
            logger.info(f"Starting blog cleanup - retention: {config.retention_days} days, dry_run: {config.dry_run}")
            
            # Calculate cutoff date
            cutoff_date = datetime.utcnow() - timedelta(days=config.retention_days)
            
            # Get database session
            db = SessionLocal()
            
            # Find old blog posts
            old_posts_query = db.query(BlogPost).filter(
                BlogPost.created_at < cutoff_date
            )
            
            # Apply additional filters if specified
            if config.filters:
                if "published_only" in config.filters:
                    old_posts_query = old_posts_query.filter(
                        BlogPost.published == config.filters["published_only"]
                    )
                if "category_ids" in config.filters:
                    old_posts_query = old_posts_query.filter(
                        BlogPost.category_id.in_(config.filters["category_ids"])
                    )
                if "author_ids" in config.filters:
                    old_posts_query = old_posts_query.filter(
                        BlogPost.author_id.in_(config.filters["author_ids"])
                    )
            
            # Count total records
            result.records_found = old_posts_query.count()
            logger.info(f"Found {result.records_found} blog posts to cleanup")
            
            if result.records_found == 0:
                result.status = TaskStatus.COMPLETED
                result.end_time = datetime.utcnow()
                result.duration_seconds = (result.end_time - start_time).total_seconds()
                return result
            
            # Process in batches
            processed = 0
            batch_number = 0
            
            while processed < result.records_found:
                batch_number += 1
                logger.info(f"Processing batch {batch_number} (processed: {processed}/{result.records_found})")
                
                # Get batch of posts
                batch_posts = old_posts_query.offset(processed).limit(config.batch_size).all()
                
                if not batch_posts:
                    break
                
                # Process each post in the batch
                batch_deleted = 0
                batch_failed = 0
                
                for post in batch_posts:
                    try:
                        # Collect statistics before deletion
                        await self._collect_post_stats(post, stats, db)
                        
                        if not config.dry_run:
                            # Clean up associated data
                            await self._cleanup_post_dependencies(post, stats)
                            
                            # Delete the post
                            db.delete(post)
                            batch_deleted += 1
                        else:
                            # In dry run, just count what would be deleted
                            batch_deleted += 1
                        
                    except Exception as e:
                        logger.error(f"Failed to delete post {post.id}: {e}")
                        batch_failed += 1
                        if not result.error_details:
                            result.error_details = []
                        result.error_details.append({
                            "post_id": post.id,
                            "post_title": post.title,
                            "error": str(e)
                        })
                
                # Commit batch if not dry run
                if not config.dry_run:
                    try:
                        db.commit()
                        logger.info(f"Batch {batch_number} committed: {batch_deleted} deleted, {batch_failed} failed")
                    except Exception as e:
                        db.rollback()
                        logger.error(f"Failed to commit batch {batch_number}: {e}")
                        batch_failed = len(batch_posts)
                        batch_deleted = 0
                
                # Update results
                result.records_deleted += batch_deleted
                result.records_failed += batch_failed
                result.batches_processed += 1
                processed += len(batch_posts)
                
                # Small delay between batches to avoid overwhelming the system
                await asyncio.sleep(0.1)
            
            result.records_processed = processed
            result.status = TaskStatus.COMPLETED
            
            logger.info(
                f"Blog cleanup completed - Found: {result.records_found}, "
                f"Processed: {result.records_processed}, Deleted: {result.records_deleted}, "
                f"Failed: {result.records_failed}, Batches: {result.batches_processed}"
            )
            
            # Add statistics to metadata
            result.metadata = {
                "stats": stats.dict(),
                "cutoff_date": cutoff_date.isoformat(),
                "dry_run": config.dry_run
            }
            
        except Exception as e:
            logger.error(f"Blog cleanup failed: {e}")
            result.status = TaskStatus.FAILED
            result.error_message = str(e)
            
            if db:
                db.rollback()
        
        finally:
            if db:
                db.close()
            
            result.end_time = datetime.utcnow()
            result.duration_seconds = (result.end_time - start_time).total_seconds()
        
        return result
    
    async def _collect_post_stats(self, post: BlogPost, stats: BlogCleanupStats, db: Session):
        """Collect statistics about the post being deleted"""
        # Category stats
        if post.category:
            category_name = post.category.name
            stats.posts_by_category[category_name] = stats.posts_by_category.get(category_name, 0) + 1
        
        # Author stats
        if post.author:
            author_name = post.author.username
            stats.posts_by_author[author_name] = stats.posts_by_author.get(author_name, 0) + 1
        
        # Month stats
        month_key = post.created_at.strftime("%Y-%m")
        stats.posts_by_month[month_key] = stats.posts_by_month.get(month_key, 0) + 1
        
        # Published vs draft stats
        status_key = "published" if post.published else "draft"
        stats.published_vs_draft[status_key] = stats.published_vs_draft.get(status_key, 0) + 1
    
    async def _cleanup_post_dependencies(self, post: BlogPost, stats: BlogCleanupStats):
        """Clean up dependencies (search index, RAG documents, files)"""
        post_id = str(post.id)
        
        # Clean up from Elasticsearch
        if self.search_service:
            try:
                await self.search_service.delete_post(post.id)
                stats.elasticsearch_records_deleted += 1
                logger.debug(f"Deleted post {post.id} from Elasticsearch")
            except Exception as e:
                logger.warning(f"Failed to delete post {post.id} from Elasticsearch: {e}")
                stats.elasticsearch_errors += 1
        
        # Clean up from RAG system
        if self.rag_service:
            try:
                await self.rag_service.delete_document(post_id)
                stats.rag_documents_deleted += 1
                logger.debug(f"Deleted post {post.id} from RAG system")
            except Exception as e:
                logger.warning(f"Failed to delete post {post.id} from RAG system: {e}")
                stats.rag_errors += 1
        
        # TODO: Clean up associated files (featured images, attachments)
        # This would require implementing file storage service
        # For now, we'll just log what would be cleaned up
        if post.featured_image:
            logger.debug(f"Would delete featured image: {post.featured_image}")
            stats.images_deleted += 1
    
    async def get_cleanup_preview(self, config: CleanupConfig) -> Dict[str, Any]:
        """Get a preview of what would be cleaned up without actually deleting"""
        db: Optional[Session] = None
        
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=config.retention_days)
            db = SessionLocal()
            
            # Count posts to be deleted
            old_posts_query = db.query(BlogPost).filter(
                BlogPost.created_at < cutoff_date
            )
            
            # Apply filters
            if config.filters:
                if "published_only" in config.filters:
                    old_posts_query = old_posts_query.filter(
                        BlogPost.published == config.filters["published_only"]
                    )
                if "category_ids" in config.filters:
                    old_posts_query = old_posts_query.filter(
                        BlogPost.category_id.in_(config.filters["category_ids"])
                    )
                if "author_ids" in config.filters:
                    old_posts_query = old_posts_query.filter(
                        BlogPost.author_id.in_(config.filters["author_ids"])
                    )
            
            total_count = old_posts_query.count()
            
            # Get breakdown by category
            category_breakdown = db.query(
                Category.name,
                func.count(BlogPost.id)
            ).join(BlogPost).filter(
                BlogPost.created_at < cutoff_date
            ).group_by(Category.name).all()
            
            # Get breakdown by author
            author_breakdown = db.query(
                User.username,
                func.count(BlogPost.id)
            ).join(BlogPost).filter(
                BlogPost.created_at < cutoff_date
            ).group_by(User.username).all()
            
            # Get breakdown by published status
            status_breakdown = db.query(
                BlogPost.published,
                func.count(BlogPost.id)
            ).filter(
                BlogPost.created_at < cutoff_date
            ).group_by(BlogPost.published).all()
            
            return {
                "total_posts": total_count,
                "cutoff_date": cutoff_date.isoformat(),
                "retention_days": config.retention_days,
                "breakdown_by_category": {name: count for name, count in category_breakdown},
                "breakdown_by_author": {username: count for username, count in author_breakdown},
                "breakdown_by_status": {
                    "published" if published else "draft": count 
                    for published, count in status_breakdown
                },
                "dry_run": True
            }
        
        finally:
            if db:
                db.close()


class GeneralCleanupService:
    """Service for other cleanup tasks"""
    
    async def cleanup_user_sessions(self, config: CleanupConfig) -> CleanupResult:
        """Clean up expired user sessions (placeholder)"""
        start_time = datetime.utcnow()
        result = CleanupResult(
            cleanup_type=CleanupType.USER_SESSIONS,
            status=TaskStatus.COMPLETED,
            start_time=start_time,
            config_used=config
        )
        
        # TODO: Implement user session cleanup
        # This would clean up expired JWT tokens, session data, etc.
        
        result.end_time = datetime.utcnow()
        result.duration_seconds = (result.end_time - start_time).total_seconds()
        
        logger.info("User session cleanup completed (placeholder)")
        return result
    
    async def cleanup_search_logs(self, config: CleanupConfig) -> CleanupResult:
        """Clean up old search logs (placeholder)"""
        start_time = datetime.utcnow()
        result = CleanupResult(
            cleanup_type=CleanupType.SEARCH_LOGS,
            status=TaskStatus.COMPLETED,
            start_time=start_time,
            config_used=config
        )
        
        # TODO: Implement search logs cleanup
        # This would clean up old search queries, analytics data, etc.
        
        result.end_time = datetime.utcnow()
        result.duration_seconds = (result.end_time - start_time).total_seconds()
        
        logger.info("Search logs cleanup completed (placeholder)")
        return result
    
    async def cleanup_temp_files(self, config: CleanupConfig) -> CleanupResult:
        """Clean up temporary files (placeholder)"""
        start_time = datetime.utcnow()
        result = CleanupResult(
            cleanup_type=CleanupType.TEMP_FILES,
            status=TaskStatus.COMPLETED,
            start_time=start_time,
            config_used=config
        )
        
        # TODO: Implement temp files cleanup
        # This would clean up uploaded files, cache files, logs, etc.
        
        result.end_time = datetime.utcnow()
        result.duration_seconds = (result.end_time - start_time).total_seconds()
        
        logger.info("Temp files cleanup completed (placeholder)")
        return result


class CleanupServiceFactory:
    """Factory for creating cleanup services"""
    
    @staticmethod
    def get_cleanup_service(cleanup_type: CleanupType):
        """Get appropriate cleanup service for the given type"""
        if cleanup_type == CleanupType.BLOG_POSTS:
            return BlogCleanupService()
        else:
            return GeneralCleanupService()