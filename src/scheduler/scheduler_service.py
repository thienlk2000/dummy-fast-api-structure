#!/usr/bin/env python3
"""
Scheduler service using APScheduler for background tasks
"""

import logging
import asyncio
from typing import Dict, List, Optional, Callable, Any
from datetime import datetime
import uuid
import traceback

try:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.interval import IntervalTrigger
    from apscheduler.triggers.date import DateTrigger
    from apscheduler.jobstores.memory import MemoryJobStore
    from apscheduler.executors.asyncio import AsyncIOExecutor
    from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR, EVENT_JOB_MISSED
except ImportError:
    AsyncIOScheduler = None
    CronTrigger = None
    IntervalTrigger = None
    DateTrigger = None
    MemoryJobStore = None
    AsyncIOExecutor = None
    EVENT_JOB_EXECUTED = None
    EVENT_JOB_ERROR = None
    EVENT_JOB_MISSED = None

from src.core.config import settings
from .schemas import (
    SchedulerConfig, SchedulerStatus, TaskExecutionLog, TaskStatus,
    CleanupConfig, CleanupType
)
from .cleanup_service import CleanupServiceFactory

logger = logging.getLogger(__name__)


class SchedulerService:
    """Background task scheduler service"""
    
    def __init__(self):
        if AsyncIOScheduler is None:
            raise ImportError("APScheduler is required for scheduler functionality")
        
        self.scheduler: Optional[AsyncIOScheduler] = None
        self.is_running = False
        self.start_time: Optional[datetime] = None
        self.execution_logs: List[TaskExecutionLog] = []
        self.job_stats = {
            "completed": 0,
            "failed": 0,
            "total_executions": 0
        }
        
        # Initialize scheduler configuration
        self.config = SchedulerConfig(
            enabled=settings.enable_scheduler,
            timezone=settings.scheduler_timezone
        )
    
    def setup_scheduler(self) -> None:
        """Setup the APScheduler with configuration"""
        try:
            # Configure job stores and executors
            jobstores = {
                'default': MemoryJobStore()
            }
            
            executors = {
                'default': AsyncIOExecutor()
            }
            
            job_defaults = {
                'coalesce': True,  # Combine multiple pending executions into one
                'max_instances': 1,  # Only one instance of each job at a time
                'misfire_grace_time': 300  # 5 minutes grace time for missed jobs
            }
            
            # Create scheduler
            self.scheduler = AsyncIOScheduler(
                jobstores=jobstores,
                executors=executors,
                job_defaults=job_defaults,
                timezone=settings.scheduler_timezone
            )
            
            # Add event listeners
            self.scheduler.add_listener(
                self._job_executed_listener, 
                EVENT_JOB_EXECUTED | EVENT_JOB_ERROR | EVENT_JOB_MISSED
            )
            
            logger.info("Scheduler setup completed")
            
        except Exception as e:
            logger.error(f"Failed to setup scheduler: {e}")
            raise
    
    async def start(self) -> None:
        """Start the scheduler"""
        if not self.config.enabled:
            logger.info("Scheduler is disabled in configuration")
            return
        
        if self.scheduler is None:
            self.setup_scheduler()
        
        try:
            # Start the scheduler
            self.scheduler.start()
            self.is_running = True
            self.start_time = datetime.utcnow()
            
            # Add default cleanup jobs
            await self._setup_default_jobs()
            
            logger.info("Scheduler started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start scheduler: {e}")
            raise
    
    async def stop(self) -> None:
        """Stop the scheduler"""
        if self.scheduler and self.is_running:
            self.scheduler.shutdown(wait=True)
            self.is_running = False
            logger.info("Scheduler stopped")
    
    async def _setup_default_jobs(self) -> None:
        """Setup default scheduled jobs"""
        try:
            # Blog cleanup job
            if settings.blog_cleanup_enabled:
                cleanup_config = CleanupConfig(
                    cleanup_type=CleanupType.BLOG_POSTS,
                    retention_days=settings.blog_retention_days,
                    batch_size=settings.cleanup_batch_size,
                    dry_run=settings.cleanup_dry_run,
                    hour=settings.blog_cleanup_hour,
                    minute=settings.blog_cleanup_minute,
                    timezone=settings.scheduler_timezone
                )
                
                await self.schedule_cleanup_job(
                    job_id="daily_blog_cleanup",
                    config=cleanup_config,
                    description="Daily cleanup of old blog posts"
                )
                
                logger.info(
                    f"Scheduled daily blog cleanup at {cleanup_config.hour:02d}:{cleanup_config.minute:02d} "
                    f"(retention: {cleanup_config.retention_days} days)"
                )
            
            # Health check job (every 5 minutes)
            self.scheduler.add_job(
                func=self._health_check_task,
                trigger=IntervalTrigger(minutes=5),
                id="health_check",
                name="Health Check Task",
                replace_existing=True
            )
            
            logger.info("Default scheduled jobs setup completed")
            
        except Exception as e:
            logger.error(f"Failed to setup default jobs: {e}")
    
    async def schedule_cleanup_job(
        self, 
        job_id: str, 
        config: CleanupConfig, 
        description: str = ""
    ) -> None:
        """Schedule a cleanup job"""
        try:
            # Create cron trigger for daily execution
            trigger = CronTrigger(
                hour=config.hour,
                minute=config.minute,
                timezone=config.timezone
            )
            
            # Add the job
            self.scheduler.add_job(
                func=self._execute_cleanup_task,
                trigger=trigger,
                args=[config],
                id=job_id,
                name=f"Cleanup: {config.cleanup_type.value}",
                description=description,
                replace_existing=True
            )
            
            logger.info(f"Scheduled cleanup job '{job_id}': {config.cleanup_type.value}")
            
        except Exception as e:
            logger.error(f"Failed to schedule cleanup job '{job_id}': {e}")
            raise
    
    async def schedule_one_time_cleanup(
        self, 
        config: CleanupConfig, 
        execute_at: datetime
    ) -> str:
        """Schedule a one-time cleanup job"""
        job_id = f"cleanup_{config.cleanup_type.value}_{uuid.uuid4().hex[:8]}"
        
        try:
            trigger = DateTrigger(run_date=execute_at, timezone=config.timezone)
            
            self.scheduler.add_job(
                func=self._execute_cleanup_task,
                trigger=trigger,
                args=[config],
                id=job_id,
                name=f"One-time cleanup: {config.cleanup_type.value}",
                replace_existing=False
            )
            
            logger.info(f"Scheduled one-time cleanup job '{job_id}' at {execute_at}")
            return job_id
            
        except Exception as e:
            logger.error(f"Failed to schedule one-time cleanup job: {e}")
            raise
    
    async def _execute_cleanup_task(self, config: CleanupConfig) -> None:
        """Execute a cleanup task"""
        task_id = f"cleanup_{config.cleanup_type.value}_{uuid.uuid4().hex[:8]}"
        start_time = datetime.utcnow()
        
        # Create execution log
        log_entry = TaskExecutionLog(
            task_id=task_id,
            task_name=f"Cleanup: {config.cleanup_type.value}",
            task_type="cleanup",
            start_time=start_time,
            status=TaskStatus.RUNNING,
            triggered_by="scheduler"
        )
        
        try:
            logger.info(f"Starting cleanup task: {config.cleanup_type.value}")
            
            # Get appropriate cleanup service
            cleanup_service = CleanupServiceFactory.get_cleanup_service(config.cleanup_type)
            
            # Execute cleanup based on type
            if config.cleanup_type == CleanupType.BLOG_POSTS:
                result = await cleanup_service.cleanup_old_blogs(config)
            else:
                # For other cleanup types, use appropriate method
                if hasattr(cleanup_service, f"cleanup_{config.cleanup_type.value}"):
                    method = getattr(cleanup_service, f"cleanup_{config.cleanup_type.value}")
                    result = await method(config)
                else:
                    raise NotImplementedError(f"Cleanup type {config.cleanup_type.value} not implemented")
            
            # Update log entry
            log_entry.end_time = datetime.utcnow()
            log_entry.duration_seconds = (log_entry.end_time - start_time).total_seconds()
            log_entry.status = TaskStatus.COMPLETED if result.status == TaskStatus.COMPLETED else TaskStatus.FAILED
            log_entry.success_count = result.records_deleted
            log_entry.error_count = result.records_failed
            
            if result.error_message:
                log_entry.error_messages.append(result.error_message)
            
            log_entry.metadata = {
                "cleanup_result": result.dict(),
                "dry_run": config.dry_run
            }
            
            # Update stats
            if result.status == TaskStatus.COMPLETED:
                self.job_stats["completed"] += 1
            else:
                self.job_stats["failed"] += 1
            
            logger.info(
                f"Cleanup task completed: {config.cleanup_type.value} - "
                f"Processed: {result.records_processed}, Deleted: {result.records_deleted}, "
                f"Failed: {result.records_failed}, Duration: {log_entry.duration_seconds:.2f}s"
            )
            
        except Exception as e:
            logger.error(f"Cleanup task failed: {config.cleanup_type.value} - {e}")
            
            log_entry.end_time = datetime.utcnow()
            log_entry.duration_seconds = (log_entry.end_time - start_time).total_seconds()
            log_entry.status = TaskStatus.FAILED
            log_entry.error_messages.append(str(e))
            log_entry.error_count = 1
            
            # Update stats
            self.job_stats["failed"] += 1
        
        finally:
            # Add to execution logs
            self.execution_logs.append(log_entry)
            self.job_stats["total_executions"] += 1
            
            # Keep only recent logs (last 100)
            if len(self.execution_logs) > 100:
                self.execution_logs = self.execution_logs[-100:]
    
    async def _health_check_task(self) -> None:
        """Perform health check task"""
        try:
            logger.debug("Performing scheduler health check")
            
            # Check scheduler status
            if not self.is_running or not self.scheduler:
                logger.warning("Scheduler health check failed - scheduler not running")
                return
            
            # Check job execution history
            recent_failures = sum(1 for log in self.execution_logs[-10:] if log.status == TaskStatus.FAILED)
            if recent_failures > 5:  # More than 5 failures in last 10 executions
                logger.warning(f"High failure rate detected: {recent_failures}/10 recent executions failed")
            
            # TODO: Add more health checks
            # - Database connectivity
            # - External service availability
            # - Memory usage
            # - Job queue size
            
        except Exception as e:
            logger.error(f"Health check task failed: {e}")
    
    def _job_executed_listener(self, event) -> None:
        """Listen to job execution events"""
        try:
            job_id = event.job_id
            
            if event.exception:
                logger.error(f"Job {job_id} failed: {event.exception}")
                # Could implement alerting here
            else:
                logger.debug(f"Job {job_id} executed successfully")
        
        except Exception as e:
            logger.error(f"Error in job event listener: {e}")
    
    def get_status(self) -> SchedulerStatus:
        """Get current scheduler status"""
        next_executions = {}
        total_jobs = 0
        active_jobs = 0
        
        if self.scheduler:
            jobs = self.scheduler.get_jobs()
            total_jobs = len(jobs)
            
            for job in jobs:
                if job.next_run_time:
                    next_executions[job.id] = job.next_run_time
                    active_jobs += 1
        
        return SchedulerStatus(
            is_running=self.is_running,
            start_time=self.start_time,
            timezone=self.config.timezone,
            total_jobs=total_jobs,
            active_jobs=active_jobs,
            completed_jobs=self.job_stats["completed"],
            failed_jobs=self.job_stats["failed"],
            next_executions=next_executions,
            last_health_check=datetime.utcnow(),
            health_status="healthy" if self.is_running else "unhealthy"
        )
    
    def get_execution_logs(self, limit: int = 50) -> List[TaskExecutionLog]:
        """Get recent execution logs"""
        return self.execution_logs[-limit:] if self.execution_logs else []
    
    async def run_cleanup_now(self, config: CleanupConfig) -> str:
        """Run a cleanup task immediately"""
        if not self.is_running:
            raise RuntimeError("Scheduler is not running")
        
        job_id = f"manual_cleanup_{config.cleanup_type.value}_{uuid.uuid4().hex[:8]}"
        
        # Schedule for immediate execution
        execute_at = datetime.utcnow()
        return await self.schedule_one_time_cleanup(config, execute_at)
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a scheduled job"""
        try:
            if self.scheduler:
                self.scheduler.remove_job(job_id)
                logger.info(f"Cancelled job: {job_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"Failed to cancel job {job_id}: {e}")
            return False


# Global scheduler instance
_scheduler_service: Optional[SchedulerService] = None


def get_scheduler_service() -> SchedulerService:
    """Get the global scheduler service instance"""
    global _scheduler_service
    if _scheduler_service is None:
        _scheduler_service = SchedulerService()
    return _scheduler_service