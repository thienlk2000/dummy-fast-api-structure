#!/usr/bin/env python3
"""
FastAPI router for scheduler management endpoints
"""

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks, Query
from fastapi.responses import JSONResponse
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import logging

from src.core.config import settings
from src.auth.dependencies import get_current_user
from src.blog.models import User
from .scheduler_service import get_scheduler_service
from .cleanup_service import BlogCleanupService
from .schemas import (
    CleanupConfig, CleanupType, TaskExecutionLog, SchedulerStatus,
    TaskStatus
)

router = APIRouter(prefix="/scheduler", tags=["scheduler"])
logger = logging.getLogger(__name__)


@router.get("/status")
async def get_scheduler_status() -> SchedulerStatus:
    """Get current scheduler status"""
    try:
        scheduler_service = get_scheduler_service()
        return scheduler_service.get_status()
    except Exception as e:
        logger.error(f"Failed to get scheduler status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get scheduler status")


@router.post("/start")
async def start_scheduler(current_user: User = Depends(get_current_user)):
    """Start the scheduler (admin only)"""
    try:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        scheduler_service = get_scheduler_service()
        
        if scheduler_service.is_running:
            return {
                "success": False,
                "message": "Scheduler is already running"
            }
        
        await scheduler_service.start()
        
        return {
            "success": True,
            "message": "Scheduler started successfully",
            "status": scheduler_service.get_status().dict()
        }
        
    except Exception as e:
        logger.error(f"Failed to start scheduler: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to start scheduler: {str(e)}")


@router.post("/stop")
async def stop_scheduler(current_user: User = Depends(get_current_user)):
    """Stop the scheduler (admin only)"""
    try:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        scheduler_service = get_scheduler_service()
        await scheduler_service.stop()
        
        return {
            "success": True,
            "message": "Scheduler stopped successfully"
        }
        
    except Exception as e:
        logger.error(f"Failed to stop scheduler: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to stop scheduler: {str(e)}")


@router.get("/logs")
async def get_execution_logs(
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user)
) -> List[TaskExecutionLog]:
    """Get recent task execution logs"""
    try:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        scheduler_service = get_scheduler_service()
        return scheduler_service.get_execution_logs(limit)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get execution logs: {e}")
        raise HTTPException(status_code=500, detail="Failed to get execution logs")


@router.get("/cleanup/preview")
async def get_cleanup_preview(
    cleanup_type: CleanupType = Query(CleanupType.BLOG_POSTS),
    retention_days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(get_current_user)
):
    """Preview what would be cleaned up without actually deleting"""
    try:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        config = CleanupConfig(
            cleanup_type=cleanup_type,
            retention_days=retention_days,
            dry_run=True
        )
        
        if cleanup_type == CleanupType.BLOG_POSTS:
            cleanup_service = BlogCleanupService()
            preview = await cleanup_service.get_cleanup_preview(config)
            return preview
        else:
            # For other cleanup types, return basic info
            cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
            return {
                "cleanup_type": cleanup_type.value,
                "retention_days": retention_days,
                "cutoff_date": cutoff_date.isoformat(),
                "message": f"Preview for {cleanup_type.value} cleanup not yet implemented"
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get cleanup preview: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get cleanup preview: {str(e)}")


@router.post("/cleanup/run")
async def run_cleanup_now(
    cleanup_type: CleanupType,
    retention_days: int = Query(30, ge=1, le=365),
    dry_run: bool = Query(True),
    batch_size: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_user)
):
    """Run a cleanup task immediately"""
    try:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        config = CleanupConfig(
            cleanup_type=cleanup_type,
            retention_days=retention_days,
            batch_size=batch_size,
            dry_run=dry_run
        )
        
        scheduler_service = get_scheduler_service()
        
        if not scheduler_service.is_running:
            raise HTTPException(status_code=400, detail="Scheduler is not running")
        
        job_id = await scheduler_service.run_cleanup_now(config)
        
        return {
            "success": True,
            "message": f"Cleanup task scheduled for immediate execution",
            "job_id": job_id,
            "config": config.dict(),
            "dry_run": dry_run
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to run cleanup task: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to run cleanup task: {str(e)}")


@router.post("/cleanup/schedule")
async def schedule_cleanup(
    cleanup_type: CleanupType,
    retention_days: int = Query(30, ge=1, le=365),
    hour: int = Query(2, ge=0, le=23),
    minute: int = Query(0, ge=0, le=59),
    dry_run: bool = Query(False),
    batch_size: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_user)
):
    """Schedule a recurring cleanup task"""
    try:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        config = CleanupConfig(
            cleanup_type=cleanup_type,
            retention_days=retention_days,
            batch_size=batch_size,
            dry_run=dry_run,
            hour=hour,
            minute=minute,
            timezone=settings.scheduler_timezone
        )
        
        scheduler_service = get_scheduler_service()
        
        if not scheduler_service.is_running:
            raise HTTPException(status_code=400, detail="Scheduler is not running")
        
        job_id = f"scheduled_{cleanup_type.value}_{hour:02d}{minute:02d}"
        
        await scheduler_service.schedule_cleanup_job(
            job_id=job_id,
            config=config,
            description=f"Recurring {cleanup_type.value} cleanup"
        )
        
        return {
            "success": True,
            "message": f"Cleanup task scheduled successfully",
            "job_id": job_id,
            "schedule": f"Daily at {hour:02d}:{minute:02d} {config.timezone}",
            "config": config.dict()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to schedule cleanup task: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to schedule cleanup task: {str(e)}")


@router.delete("/cleanup/{job_id}")
async def cancel_cleanup_job(
    job_id: str,
    current_user: User = Depends(get_current_user)
):
    """Cancel a scheduled cleanup job"""
    try:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        scheduler_service = get_scheduler_service()
        
        success = scheduler_service.cancel_job(job_id)
        
        if success:
            return {
                "success": True,
                "message": f"Job {job_id} cancelled successfully"
            }
        else:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to cancel job {job_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to cancel job: {str(e)}")


@router.get("/config")
async def get_scheduler_config(current_user: User = Depends(get_current_user)):
    """Get current scheduler configuration (admin only)"""
    try:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        config = {
            "enabled": settings.enable_scheduler,
            "timezone": settings.scheduler_timezone,
            "blog_cleanup": {
                "enabled": settings.blog_cleanup_enabled,
                "hour": settings.blog_cleanup_hour,
                "minute": settings.blog_cleanup_minute,
                "retention_days": settings.blog_retention_days,
                "batch_size": settings.cleanup_batch_size,
                "dry_run": settings.cleanup_dry_run
            }
        }
        
        return config
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get scheduler config: {e}")
        raise HTTPException(status_code=500, detail="Failed to get configuration")


@router.get("/health")
async def scheduler_health_check():
    """Get scheduler health status (public endpoint for monitoring)"""
    try:
        scheduler_service = get_scheduler_service()
        status = scheduler_service.get_status()
        
        # Return simplified health info
        return {
            "healthy": status.is_running and status.health_status == "healthy",
            "running": status.is_running,
            "uptime_seconds": (
                (datetime.utcnow() - status.start_time).total_seconds() 
                if status.start_time else 0
            ),
            "total_jobs": status.total_jobs,
            "active_jobs": status.active_jobs,
            "recent_stats": {
                "completed": status.completed_jobs,
                "failed": status.failed_jobs
            }
        }
        
    except Exception as e:
        logger.error(f"Scheduler health check failed: {e}")
        return {
            "healthy": False,
            "running": False,
            "error": "Health check failed"
        }


@router.post("/test/blog-cleanup")
async def test_blog_cleanup(
    current_user: User = Depends(get_current_user)
):
    """Test blog cleanup with dry run (admin only)"""
    try:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        # Use current settings but force dry run
        config = CleanupConfig(
            cleanup_type=CleanupType.BLOG_POSTS,
            retention_days=settings.blog_retention_days,
            batch_size=min(settings.cleanup_batch_size, 10),  # Small batch for testing
            dry_run=True  # Always dry run for testing
        )
        
        cleanup_service = BlogCleanupService()
        result = await cleanup_service.cleanup_old_blogs(config)
        
        return {
            "success": True,
            "message": "Test cleanup completed (dry run)",
            "result": result.dict()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Test blog cleanup failed: {e}")
        raise HTTPException(status_code=500, detail=f"Test cleanup failed: {str(e)}")


# Startup event to start scheduler
@router.on_event("startup")
async def startup_scheduler():
    """Start scheduler on application startup"""
    try:
        if settings.enable_scheduler:
            logger.info("Starting scheduler on application startup...")
            scheduler_service = get_scheduler_service()
            await scheduler_service.start()
            logger.info("Scheduler started successfully")
        else:
            logger.info("Scheduler is disabled, skipping startup")
    except Exception as e:
        logger.error(f"Failed to start scheduler on startup: {e}")


# Shutdown event to stop scheduler
@router.on_event("shutdown")
async def shutdown_scheduler():
    """Stop scheduler on application shutdown"""
    try:
        logger.info("Stopping scheduler on application shutdown...")
        scheduler_service = get_scheduler_service()
        await scheduler_service.stop()
        logger.info("Scheduler stopped successfully")
    except Exception as e:
        logger.error(f"Error stopping scheduler on shutdown: {e}")