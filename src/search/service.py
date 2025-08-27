from typing import List, Optional, Dict, Any
from datetime import datetime
import json
import logging
from math import ceil

from elasticsearch import AsyncElasticsearch
from elasticsearch.exceptions import NotFoundError, RequestError

from src.core.config import settings
from src.search.client import get_elasticsearch_client
from src.search.schemas import (
    SearchQuery, SearchResponse, SearchResultItem, SearchHighlight,
    SearchSuggestionQuery, SearchSuggestionResponse, SearchSuggestion,
    BlogPostSearchDocument, SearchFacets, SearchFacet, SearchStats,
    IndexingResult, BulkIndexingResult, BLOG_POST_MAPPING
)
from src.search.utils import build_search_query, extract_highlights, parse_aggregations

logger = logging.getLogger(__name__)


class BlogSearchService:
    def __init__(self):
        self.client = get_elasticsearch_client()
        self.index_name = f"{settings.elasticsearch_index_prefix}_blog_posts"
    
    async def initialize(self):
        """Initialize the search service and create indices"""
        try:
            from src.search.client import ElasticsearchClient
            await ElasticsearchClient.create_index_if_not_exists(
                self.index_name, 
                BLOG_POST_MAPPING
            )
            logger.info("Blog search service initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize blog search service: {e}")
            raise
    
    async def search_blog_posts(self, search_query: SearchQuery) -> SearchResponse:
        """Search blog posts with advanced filtering and faceting"""
        try:
            start_time = datetime.now()
            
            # Build Elasticsearch query
            es_query = build_search_query(search_query)
            
            # Calculate pagination
            from_index = (search_query.page - 1) * search_query.page_size
            
            # Execute search
            response = await self.client.search(
                index=self.index_name,
                body=es_query,
                from_=from_index,
                size=search_query.page_size,
                _source_excludes=["content"] if not search_query.include_content else []
            )
            
            # Process results
            results = []
            for hit in response["hits"]["hits"]:
                result = self._convert_hit_to_result_item(hit, search_query.highlight)
                results.append(result)
            
            # Process facets/aggregations
            facets = None
            if "aggregations" in response:
                facets = parse_aggregations(response["aggregations"])
            
            # Calculate timing
            took = int((datetime.now() - start_time).total_seconds() * 1000)
            
            # Build response
            total = response["hits"]["total"]["value"]
            total_pages = ceil(total / search_query.page_size) if total > 0 else 0
            
            return SearchResponse(
                query=search_query.query,
                total=total,
                page=search_query.page,
                page_size=search_query.page_size,
                total_pages=total_pages,
                results=results,
                facets=facets,
                took=took,
                max_score=response["hits"]["max_score"]
            )
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise
    
    async def suggest(self, suggestion_query: SearchSuggestionQuery) -> SearchSuggestionResponse:
        """Get search suggestions based on query"""
        try:
            start_time = datetime.now()
            
            # Build suggestion query
            suggest_body = {
                "suggest": {
                    "title_suggest": {
                        "prefix": suggestion_query.query,
                        "completion": {
                            "field": "title.suggest",
                            "size": suggestion_query.size
                        }
                    },
                    "content_suggest": {
                        "text": suggestion_query.query,
                        "term": {
                            "field": "content",
                            "size": suggestion_query.size
                        }
                    }
                }
            }
            
            response = await self.client.search(
                index=self.index_name,
                body=suggest_body
            )
            
            suggestions = []
            
            # Process title suggestions
            if "suggest" in response and "title_suggest" in response["suggest"]:
                for suggestion in response["suggest"]["title_suggest"]:
                    for option in suggestion["options"]:
                        suggestions.append(SearchSuggestion(
                            text=option["text"],
                            score=option["_score"],
                            type="title"
                        ))
            
            # Sort by score and limit
            suggestions.sort(key=lambda x: x.score, reverse=True)
            suggestions = suggestions[:suggestion_query.size]
            
            took = int((datetime.now() - start_time).total_seconds() * 1000)
            
            return SearchSuggestionResponse(
                query=suggestion_query.query,
                suggestions=suggestions,
                took=took
            )
            
        except Exception as e:
            logger.error(f"Suggestion failed: {e}")
            raise
    
    async def index_blog_post(self, blog_post_doc: BlogPostSearchDocument) -> IndexingResult:
        """Index a single blog post"""
        try:
            doc_body = blog_post_doc.dict()
            
            # Only index published posts
            if not blog_post_doc.is_published:
                # Remove from index if it exists
                return await self.delete_blog_post(blog_post_doc.id)
            
            response = await self.client.index(
                index=self.index_name,
                id=blog_post_doc.id,
                body=doc_body
            )
            
            action = "created" if response["result"] == "created" else "updated"
            
            return IndexingResult(
                success=True,
                document_id=blog_post_doc.id,
                action=action
            )
            
        except Exception as e:
            logger.error(f"Failed to index blog post {blog_post_doc.id}: {e}")
            return IndexingResult(
                success=False,
                document_id=blog_post_doc.id,
                action="index",
                error=str(e)
            )
    
    async def delete_blog_post(self, post_id: int) -> IndexingResult:
        """Delete a blog post from the search index"""
        try:
            await self.client.delete(
                index=self.index_name,
                id=post_id
            )
            
            return IndexingResult(
                success=True,
                document_id=post_id,
                action="deleted"
            )
            
        except NotFoundError:
            # Document doesn't exist, which is fine
            return IndexingResult(
                success=True,
                document_id=post_id,
                action="deleted"
            )
        except Exception as e:
            logger.error(f"Failed to delete blog post {post_id}: {e}")
            return IndexingResult(
                success=False,
                document_id=post_id,
                action="delete",
                error=str(e)
            )
    
    async def bulk_index_blog_posts(self, blog_posts: List[BlogPostSearchDocument]) -> BulkIndexingResult:
        """Bulk index multiple blog posts"""
        try:
            start_time = datetime.now()
            
            actions = []
            for post in blog_posts:
                if post.is_published:
                    actions.append({
                        "_index": self.index_name,
                        "_id": post.id,
                        "_source": post.dict()
                    })
                else:
                    # Add delete action for unpublished posts
                    actions.append({
                        "_op_type": "delete",
                        "_index": self.index_name,
                        "_id": post.id
                    })
            
            if not actions:
                return BulkIndexingResult(
                    success_count=0,
                    error_count=0,
                    took=0
                )
            
            # Execute bulk operation
            from elasticsearch.helpers import async_bulk
            success_count, errors = await async_bulk(
                self.client,
                actions,
                index=self.index_name,
                chunk_size=100
            )
            
            took = int((datetime.now() - start_time).total_seconds() * 1000)
            
            return BulkIndexingResult(
                success_count=success_count,
                error_count=len(errors),
                errors=[str(error) for error in errors],
                took=took
            )
            
        except Exception as e:
            logger.error(f"Bulk indexing failed: {e}")
            raise
    
    async def get_search_stats(self) -> SearchStats:
        """Get search index statistics"""
        try:
            # Get index stats
            stats_response = await self.client.indices.stats(index=self.index_name)
            
            # Get document count
            count_response = await self.client.count(index=self.index_name)
            
            # Get index size
            index_size = "0b"
            if self.index_name in stats_response["indices"]:
                size_bytes = stats_response["indices"][self.index_name]["total"]["store"]["size_in_bytes"]
                index_size = self._format_bytes(size_bytes)
            
            return SearchStats(
                total_documents=count_response["count"],
                index_size=index_size,
                last_indexed=None,  # Would need to track this separately
                search_count_today=0,  # Would need to implement analytics
                popular_queries=[]  # Would need to implement query tracking
            )
            
        except Exception as e:
            logger.error(f"Failed to get search stats: {e}")
            return SearchStats(
                total_documents=0,
                index_size="0b"
            )
    
    async def reindex_all(self, blog_posts: List[BlogPostSearchDocument]) -> BulkIndexingResult:
        """Reindex all blog posts (delete existing index and recreate)"""
        try:
            # Delete existing index
            try:
                await self.client.indices.delete(index=self.index_name)
                logger.info(f"Deleted existing index: {self.index_name}")
            except NotFoundError:
                pass
            
            # Recreate index
            await self.initialize()
            
            # Bulk index all posts
            return await self.bulk_index_blog_posts(blog_posts)
            
        except Exception as e:
            logger.error(f"Reindexing failed: {e}")
            raise
    
    def _convert_hit_to_result_item(self, hit: Dict[str, Any], include_highlights: bool) -> SearchResultItem:
        """Convert Elasticsearch hit to SearchResultItem"""
        source = hit["_source"]
        
        # Extract highlights
        highlights = []
        if include_highlights and "highlight" in hit:
            highlights = extract_highlights(hit["highlight"])
        
        # Extract tags
        tags = []
        if "tags" in source:
            tags = [{"name": tag["name"], "slug": tag["slug"]} for tag in source["tags"]]
        
        return SearchResultItem(
            id=source["id"],
            title=source["title"],
            slug=source["slug"],
            excerpt=source.get("excerpt"),
            content=source.get("content"),  # Only if include_content=True
            featured_image=source.get("featured_image"),
            is_featured=source["is_featured"],
            view_count=source["view_count"],
            created_at=datetime.fromisoformat(source["created_at"].replace("Z", "+00:00")),
            published_at=datetime.fromisoformat(source["published_at"].replace("Z", "+00:00")) if source.get("published_at") else None,
            score=hit["_score"],
            author_username=source["author_username"],
            author_full_name=source.get("author_full_name"),
            category_name=source.get("category_name"),
            category_slug=source.get("category_slug"),
            tags=tags,
            highlights=highlights
        )
    
    def _format_bytes(self, bytes_size: int) -> str:
        """Format bytes to human readable string"""
        for unit in ['b', 'KB', 'MB', 'GB', 'TB']:
            if bytes_size < 1024.0:
                return f"{bytes_size:.1f}{unit}"
            bytes_size /= 1024.0
        return f"{bytes_size:.1f}PB"


# Global service instance
blog_search_service = BlogSearchService()