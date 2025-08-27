#!/usr/bin/env python3
"""
Schemas for scheduler and cleanup tasks
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class TaskStatus(str, Enum):
    """Task execution status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class CleanupType(str, Enum):
    """Type of cleanup operation"""
    BLOG_POSTS = "blog_posts"
    USER_SESSIONS = "user_sessions"
    SEARCH_LOGS = "search_logs"
    TEMP_FILES = "temp_files"


class CleanupConfig(BaseModel):
    """Configuration for cleanup tasks"""
    
    cleanup_type: CleanupType = Field(..., description="Type of cleanup to perform")
    retention_days: int = Field(30, description="Number of days to retain data")
    batch_size: int = Field(100, description="Number of records to process per batch")
    dry_run: bool = Field(False, description="Whether to simulate cleanup without actual deletion")
    enabled: bool = Field(True, description="Whether cleanup is enabled")
    
    # Schedule configuration
    hour: int = Field(2, description="Hour to run cleanup (0-23)")
    minute: int = Field(0, description="Minute to run cleanup (0-59)")
    timezone: str = Field("UTC", description="Timezone for scheduling")
    
    # Additional filters
    filters: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional filters for cleanup")


class CleanupResult(BaseModel):
    """Result of a cleanup operation"""
    
    cleanup_type: CleanupType = Field(..., description="Type of cleanup performed")
    status: TaskStatus = Field(..., description="Execution status")
    start_time: datetime = Field(..., description="When cleanup started")
    end_time: Optional[datetime] = Field(None, description="When cleanup completed")
    duration_seconds: Optional[float] = Field(None, description="Duration in seconds")
    
    # Results
    records_found: int = Field(0, description="Total records found for cleanup")
    records_processed: int = Field(0, description="Records actually processed")
    records_deleted: int = Field(0, description="Records successfully deleted")
    records_failed: int = Field(0, description="Records that failed to delete")
    batches_processed: int = Field(0, description="Number of batches processed")
    
    # Error information
    error_message: Optional[str] = Field(None, description="Error message if failed")
    error_details: Optional[List[Dict[str, Any]]] = Field(None, description="Detailed error information")
    
    # Configuration used
    config_used: CleanupConfig = Field(..., description="Configuration used for this cleanup")
    
    # Additional metadata
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metadata")


class BlogCleanupStats(BaseModel):
    """Statistics for blog cleanup operation"""
    
    posts_by_category: Dict[str, int] = Field(default_factory=dict, description="Posts deleted by category")
    posts_by_author: Dict[str, int] = Field(default_factory=dict, description="Posts deleted by author")
    posts_by_month: Dict[str, int] = Field(default_factory=dict, description="Posts deleted by creation month")
    published_vs_draft: Dict[str, int] = Field(default_factory=dict, description="Published vs draft posts deleted")
    
    # Search index cleanup
    elasticsearch_records_deleted: int = Field(0, description="Records deleted from Elasticsearch")
    elasticsearch_errors: int = Field(0, description="Elasticsearch deletion errors")
    
    # RAG system cleanup
    rag_documents_deleted: int = Field(0, description="Documents deleted from RAG system")
    rag_errors: int = Field(0, description="RAG system deletion errors")
    
    # File cleanup
    images_deleted: int = Field(0, description="Associated images deleted")
    files_deleted: int = Field(0, description="Associated files deleted")


class SchedulerStatus(BaseModel):
    """Status of the scheduler system"""
    
    is_running: bool = Field(..., description="Whether scheduler is running")
    start_time: Optional[datetime] = Field(None, description="When scheduler was started")
    timezone: str = Field(..., description="Scheduler timezone")
    
    # Job information
    total_jobs: int = Field(0, description="Total number of scheduled jobs")
    active_jobs: int = Field(0, description="Currently active jobs")
    completed_jobs: int = Field(0, description="Completed jobs since start")
    failed_jobs: int = Field(0, description="Failed jobs since start")
    
    # Next execution times
    next_executions: Dict[str, datetime] = Field(default_factory=dict, description="Next execution times for jobs")
    
    # Health status
    last_health_check: datetime = Field(..., description="Last health check time")
    health_status: str = Field("healthy", description="Overall health status")


class TaskExecutionLog(BaseModel):
    """Log entry for task execution"""
    
    task_id: str = Field(..., description="Unique task identifier")
    task_name: str = Field(..., description="Task name")
    task_type: str = Field(..., description="Type of task")
    
    # Execution details
    start_time: datetime = Field(..., description="Execution start time")
    end_time: Optional[datetime] = Field(None, description="Execution end time")
    duration_seconds: Optional[float] = Field(None, description="Execution duration")
    status: TaskStatus = Field(..., description="Execution status")
    
    # Results
    success_count: int = Field(0, description="Number of successful operations")
    error_count: int = Field(0, description="Number of failed operations")
    warning_count: int = Field(0, description="Number of warnings")
    
    # Logs and errors
    log_messages: List[str] = Field(default_factory=list, description="Log messages during execution")
    error_messages: List[str] = Field(default_factory=list, description="Error messages")
    
    # Metadata
    triggered_by: str = Field("scheduler", description="What triggered this execution")
    node_id: Optional[str] = Field(None, description="Node ID if running in cluster")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metadata")


class SchedulerConfig(BaseModel):
    """Configuration for the scheduler system"""
    
    enabled: bool = Field(True, description="Whether scheduler is enabled")
    timezone: str = Field("UTC", description="Default timezone")
    max_workers: int = Field(4, description="Maximum number of worker threads")
    job_defaults: Dict[str, Any] = Field(default_factory=dict, description="Default job settings")
    
    # Cleanup configurations
    cleanup_configs: List[CleanupConfig] = Field(default_factory=list, description="List of cleanup configurations")
    
    # Monitoring
    enable_logging: bool = Field(True, description="Whether to enable task logging")
    log_retention_days: int = Field(30, description="Days to retain task logs")
    health_check_interval: int = Field(300, description="Health check interval in seconds")
    
    # Error handling
    max_retries: int = Field(3, description="Maximum number of retries for failed tasks")
    retry_delay: int = Field(60, description="Delay between retries in seconds")
    alert_on_failure: bool = Field(True, description="Whether to send alerts on task failure")