#!/usr/bin/env python3
"""
Standalone script to run blog cleanup tasks
This can be run independently or as a cron job
"""

import sys
import os
import asyncio
import logging
import argparse
from pathlib import Path
from datetime import datetime

# Add the src directory to the Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from src.scheduler.cleanup_service import BlogCleanupService
from src.scheduler.schemas import CleanupConfig, CleanupType


def setup_logging(verbose: bool = False):
    """Setup logging configuration"""
    level = logging.DEBUG if verbose else logging.INFO
    
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('logs/cleanup.log', mode='a')
        ]
    )
    
    # Set specific loggers to appropriate levels
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)
    logging.getLogger('elasticsearch').setLevel(logging.WARNING)


async def run_blog_cleanup(
    retention_days: int,
    batch_size: int,
    dry_run: bool,
    verbose: bool = False
):
    """Run blog cleanup task"""
    logger = logging.getLogger(__name__)
    
    try:
        print(f"FastAPI Blog Cleanup Task")
        print(f"{'='*50}")
        print(f"Retention: {retention_days} days")
        print(f"Batch size: {batch_size}")
        print(f"Dry run: {dry_run}")
        print(f"Started at: {datetime.utcnow().isoformat()}")
        print()
        
        # Create cleanup configuration
        config = CleanupConfig(
            cleanup_type=CleanupType.BLOG_POSTS,
            retention_days=retention_days,
            batch_size=batch_size,
            dry_run=dry_run
        )
        
        # Initialize cleanup service
        cleanup_service = BlogCleanupService()
        
        # Run cleanup
        result = await cleanup_service.cleanup_old_blogs(config)
        
        # Display results
        print("Cleanup Results:")
        print(f"  Status: {result.status}")
        print(f"  Duration: {result.duration_seconds:.2f} seconds")
        print(f"  Records found: {result.records_found}")
        print(f"  Records processed: {result.records_processed}")
        print(f"  Records deleted: {result.records_deleted}")
        print(f"  Records failed: {result.records_failed}")
        print(f"  Batches processed: {result.batches_processed}")
        
        if result.error_message:
            print(f"  Error: {result.error_message}")
        
        if result.metadata and "stats" in result.metadata:
            stats = result.metadata["stats"]
            print("\nDetailed Statistics:")
            
            if stats.get("posts_by_category"):
                print(f"  By category: {stats['posts_by_category']}")
            
            if stats.get("posts_by_author"):
                print(f"  By author: {stats['posts_by_author']}")
            
            if stats.get("published_vs_draft"):
                print(f"  By status: {stats['published_vs_draft']}")
            
            if stats.get("elasticsearch_records_deleted", 0) > 0:
                print(f"  Elasticsearch records deleted: {stats['elasticsearch_records_deleted']}")
            
            if stats.get("rag_documents_deleted", 0) > 0:
                print(f"  RAG documents deleted: {stats['rag_documents_deleted']}")
        
        print(f"\nCompleted at: {datetime.utcnow().isoformat()}")
        
        # Exit with appropriate code
        if result.status == "completed":
            sys.exit(0)
        else:
            sys.exit(1)
        
    except Exception as e:
        logger.error(f"Cleanup task failed: {e}")
        print(f"\nCleanup task failed: {e}")
        sys.exit(1)


async def preview_cleanup(retention_days: int):
    """Preview what would be cleaned up"""
    logger = logging.getLogger(__name__)
    
    try:
        print(f"FastAPI Blog Cleanup Preview")
        print(f"{'='*50}")
        print(f"Retention: {retention_days} days")
        print()
        
        config = CleanupConfig(
            cleanup_type=CleanupType.BLOG_POSTS,
            retention_days=retention_days,
            dry_run=True
        )
        
        cleanup_service = BlogCleanupService()
        preview = await cleanup_service.get_cleanup_preview(config)
        
        print("Preview Results:")
        print(f"  Total posts to be deleted: {preview.get('total_posts', 0)}")
        print(f"  Cutoff date: {preview.get('cutoff_date', 'N/A')}")
        
        if preview.get('breakdown_by_category'):
            print(f"  By category: {preview['breakdown_by_category']}")
        
        if preview.get('breakdown_by_author'):
            print(f"  By author: {preview['breakdown_by_author']}")
        
        if preview.get('breakdown_by_status'):
            print(f"  By status: {preview['breakdown_by_status']}")
        
        print(f"\nTo actually delete these posts, run:")
        print(f"  python scripts/run_cleanup.py --retention-days {retention_days} --no-dry-run")
        
    except Exception as e:
        logger.error(f"Preview failed: {e}")
        print(f"\nPreview failed: {e}")
        sys.exit(1)


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Run blog cleanup tasks",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Preview cleanup (dry run)
  python scripts/run_cleanup.py --preview --retention-days 30
  
  # Test cleanup (dry run)
  python scripts/run_cleanup.py --retention-days 30 --dry-run
  
  # Actually delete posts older than 60 days
  python scripts/run_cleanup.py --retention-days 60 --no-dry-run
  
  # Delete with custom batch size
  python scripts/run_cleanup.py --retention-days 30 --batch-size 50 --no-dry-run
        """
    )
    
    parser.add_argument(
        "--retention-days",
        type=int,
        default=30,
        help="Number of days to retain blog posts (default: 30)"
    )
    
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="Number of records to process per batch (default: 100)"
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Simulate cleanup without actually deleting (default: True)"
    )
    
    parser.add_argument(
        "--no-dry-run",
        action="store_true",
        help="Actually perform cleanup (deletes data!)"
    )
    
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Show preview of what would be cleaned up"
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    # Handle dry run logic
    if args.no_dry_run:
        dry_run = False
    else:
        dry_run = True
    
    # Validation
    if args.retention_days < 1:
        print("Error: retention-days must be at least 1")
        sys.exit(1)
    
    if args.batch_size < 1 or args.batch_size > 1000:
        print("Error: batch-size must be between 1 and 1000")
        sys.exit(1)
    
    # Create logs directory if it doesn't exist
    os.makedirs("logs", exist_ok=True)
    
    # Setup logging
    setup_logging(args.verbose)
    
    try:
        if args.preview:
            asyncio.run(preview_cleanup(args.retention_days))
        else:
            asyncio.run(run_blog_cleanup(
                retention_days=args.retention_days,
                batch_size=args.batch_size,
                dry_run=dry_run,
                verbose=args.verbose
            ))
    except KeyboardInterrupt:
        print("\nCleanup interrupted by user")
        sys.exit(1)


if __name__ == "__main__":
    main()