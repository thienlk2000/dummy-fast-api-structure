from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class SearchSortField(str, Enum):
    RELEVANCE = "_score"
    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"
    PUBLISHED_AT = "published_at"
    VIEW_COUNT = "view_count"
    TITLE = "title.keyword"


class SearchSortOrder(str, Enum):
    ASC = "asc"
    DESC = "desc"


class SearchFilter(BaseModel):
    categories: Optional[List[str]] = Field(None, description="Filter by category slugs")
    tags: Optional[List[str]] = Field(None, description="Filter by tag slugs")
    authors: Optional[List[str]] = Field(None, description="Filter by author usernames")
    date_from: Optional[datetime] = Field(None, description="Filter posts from this date")
    date_to: Optional[datetime] = Field(None, description="Filter posts until this date")
    is_featured: Optional[bool] = Field(None, description="Filter featured posts")
    min_views: Optional[int] = Field(None, ge=0, description="Minimum view count")
    max_views: Optional[int] = Field(None, ge=0, description="Maximum view count")


class SearchQuery(BaseModel):
    query: str = Field(..., min_length=1, max_length=500, description="Search query text")
    filters: Optional[SearchFilter] = Field(default_factory=SearchFilter)
    page: int = Field(1, ge=1, description="Page number")
    page_size: int = Field(10, ge=1, le=100, description="Number of results per page")
    sort_field: SearchSortField = Field(SearchSortField.RELEVANCE, description="Field to sort by")
    sort_order: SearchSortOrder = Field(SearchSortOrder.DESC, description="Sort order")
    highlight: bool = Field(True, description="Enable text highlighting")
    include_content: bool = Field(False, description="Include full content in results")


class SearchSuggestionQuery(BaseModel):
    query: str = Field(..., min_length=1, max_length=100, description="Query for suggestions")
    size: int = Field(5, ge=1, le=20, description="Number of suggestions")


class BlogPostSearchDocument(BaseModel):
    """Blog post document structure for Elasticsearch"""
    id: int
    title: str
    slug: str
    excerpt: Optional[str]
    content: str
    meta_description: Optional[str]
    featured_image: Optional[str]
    is_published: bool
    is_featured: bool
    view_count: int
    created_at: datetime
    updated_at: datetime
    published_at: Optional[datetime]
    
    # Author information
    author_id: int
    author_username: str
    author_full_name: Optional[str]
    
    # Category information
    category_id: Optional[int]
    category_name: Optional[str]
    category_slug: Optional[str]
    
    # Tags information
    tags: List[Dict[str, Any]] = []  # {"id": int, "name": str, "slug": str}
    tag_names: List[str] = []  # For easy searching
    tag_slugs: List[str] = []  # For filtering


class SearchHighlight(BaseModel):
    field: str
    fragments: List[str]


class SearchResultItem(BaseModel):
    id: int
    title: str
    slug: str
    excerpt: Optional[str]
    content: Optional[str] = None  # Only included if include_content=True
    featured_image: Optional[str]
    is_featured: bool
    view_count: int
    created_at: datetime
    published_at: Optional[datetime]
    score: float = Field(description="Relevance score")
    
    # Author information
    author_username: str
    author_full_name: Optional[str]
    
    # Category information
    category_name: Optional[str]
    category_slug: Optional[str]
    
    # Tags
    tags: List[Dict[str, str]] = []  # {"name": str, "slug": str}
    
    # Highlights
    highlights: List[SearchHighlight] = []


class SearchFacet(BaseModel):
    key: str
    count: int


class SearchFacets(BaseModel):
    categories: List[SearchFacet] = []
    tags: List[SearchFacet] = []
    authors: List[SearchFacet] = []


class SearchResponse(BaseModel):
    query: str
    total: int
    page: int
    page_size: int
    total_pages: int
    results: List[SearchResultItem]
    facets: Optional[SearchFacets] = None
    took: int = Field(description="Time taken in milliseconds")
    max_score: Optional[float] = Field(description="Maximum relevance score")


class SearchSuggestion(BaseModel):
    text: str
    score: float
    type: str = Field(description="Suggestion type: title, content, tag, category")


class SearchSuggestionResponse(BaseModel):
    query: str
    suggestions: List[SearchSuggestion]
    took: int = Field(description="Time taken in milliseconds")


class SearchStats(BaseModel):
    total_documents: int
    index_size: str
    last_indexed: Optional[datetime]
    search_count_today: Optional[int] = 0
    popular_queries: List[Dict[str, Any]] = []


class IndexingResult(BaseModel):
    success: bool
    document_id: int
    action: str  # "created", "updated", "deleted"
    error: Optional[str] = None


class BulkIndexingResult(BaseModel):
    success_count: int
    error_count: int
    errors: List[str] = []
    took: int = Field(description="Time taken in milliseconds")


# Elasticsearch mapping for blog posts
BLOG_POST_MAPPING = {
    "properties": {
        "id": {"type": "integer"},
        "title": {
            "type": "text",
            "analyzer": "custom_text_analyzer",
            "fields": {
                "keyword": {
                    "type": "keyword"
                }
            }
        },
        "slug": {"type": "keyword"},
        "excerpt": {
            "type": "text",
            "analyzer": "custom_text_analyzer"
        },
        "content": {
            "type": "text",
            "analyzer": "custom_text_analyzer"
        },
        "meta_description": {
            "type": "text",
            "analyzer": "custom_text_analyzer"
        },
        "featured_image": {"type": "keyword"},
        "is_published": {"type": "boolean"},
        "is_featured": {"type": "boolean"},
        "view_count": {"type": "integer"},
        "created_at": {"type": "date"},
        "updated_at": {"type": "date"},
        "published_at": {"type": "date"},
        
        # Author
        "author_id": {"type": "integer"},
        "author_username": {"type": "keyword"},
        "author_full_name": {
            "type": "text",
            "analyzer": "custom_text_analyzer",
            "fields": {
                "keyword": {"type": "keyword"}
            }
        },
        
        # Category
        "category_id": {"type": "integer"},
        "category_name": {
            "type": "text",
            "analyzer": "custom_text_analyzer",
            "fields": {
                "keyword": {"type": "keyword"}
            }
        },
        "category_slug": {"type": "keyword"},
        
        # Tags
        "tags": {
            "type": "nested",
            "properties": {
                "id": {"type": "integer"},
                "name": {
                    "type": "text",
                    "analyzer": "custom_text_analyzer",
                    "fields": {"keyword": {"type": "keyword"}}
                },
                "slug": {"type": "keyword"}
            }
        },
        "tag_names": {
            "type": "text",
            "analyzer": "custom_text_analyzer"
        },
        "tag_slugs": {"type": "keyword"}
    }
}