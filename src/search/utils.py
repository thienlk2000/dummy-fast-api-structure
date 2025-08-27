from typing import Dict, Any, List
from datetime import datetime

from src.search.schemas import (
    SearchQuery, SearchFilter, SearchSortField, SearchSortOrder,
    SearchHighlight, SearchFacets, SearchFacet
)


def build_search_query(search_query: SearchQuery) -> Dict[str, Any]:
    """Build Elasticsearch query from SearchQuery"""
    
    # Base query structure
    es_query = {
        "query": {
            "bool": {
                "must": [],
                "filter": []
            }
        }
    }
    
    # Main search query
    if search_query.query.strip():
        es_query["query"]["bool"]["must"].append({
            "multi_match": {
                "query": search_query.query,
                "fields": [
                    "title^3",  # Title gets higher weight
                    "excerpt^2",
                    "content",
                    "meta_description",
                    "tag_names^2",
                    "category_name^2",
                    "author_full_name"
                ],
                "type": "best_fields",
                "fuzziness": "AUTO",
                "operator": "and"
            }
        })
    else:
        # If no query, match all published posts
        es_query["query"]["bool"]["must"].append({
            "match_all": {}
        })
    
    # Always filter for published posts only
    es_query["query"]["bool"]["filter"].append({
        "term": {"is_published": True}
    })
    
    # Apply filters
    if search_query.filters:
        filters = search_query.filters
        
        # Category filters
        if filters.categories:
            es_query["query"]["bool"]["filter"].append({
                "terms": {"category_slug": filters.categories}
            })
        
        # Tag filters
        if filters.tags:
            es_query["query"]["bool"]["filter"].append({
                "terms": {"tag_slugs": filters.tags}
            })
        
        # Author filters
        if filters.authors:
            es_query["query"]["bool"]["filter"].append({
                "terms": {"author_username": filters.authors}
            })
        
        # Date range filter
        if filters.date_from or filters.date_to:
            date_filter = {"range": {"published_at": {}}}
            if filters.date_from:
                date_filter["range"]["published_at"]["gte"] = filters.date_from.isoformat()
            if filters.date_to:
                date_filter["range"]["published_at"]["lte"] = filters.date_to.isoformat()
            es_query["query"]["bool"]["filter"].append(date_filter)
        
        # Featured filter
        if filters.is_featured is not None:
            es_query["query"]["bool"]["filter"].append({
                "term": {"is_featured": filters.is_featured}
            })
        
        # View count range
        if filters.min_views is not None or filters.max_views is not None:
            view_filter = {"range": {"view_count": {}}}
            if filters.min_views is not None:
                view_filter["range"]["view_count"]["gte"] = filters.min_views
            if filters.max_views is not None:
                view_filter["range"]["view_count"]["lte"] = filters.max_views
            es_query["query"]["bool"]["filter"].append(view_filter)
    
    # Sorting
    if search_query.sort_field != SearchSortField.RELEVANCE:
        es_query["sort"] = [{
            search_query.sort_field.value: {
                "order": search_query.sort_order.value
            }
        }]
    
    # Highlighting
    if search_query.highlight:
        es_query["highlight"] = {
            "fields": {
                "title": {
                    "fragment_size": 100,
                    "number_of_fragments": 1
                },
                "excerpt": {
                    "fragment_size": 150,
                    "number_of_fragments": 2
                },
                "content": {
                    "fragment_size": 200,
                    "number_of_fragments": 3
                }
            },
            "pre_tags": ["<mark>"],
            "post_tags": ["</mark>"]
        }
    
    # Aggregations for facets
    es_query["aggs"] = {
        "categories": {
            "terms": {
                "field": "category_slug",
                "size": 20
            },
            "aggs": {
                "category_names": {
                    "terms": {
                        "field": "category_name.keyword",
                        "size": 1
                    }
                }
            }
        },
        "tags": {
            "terms": {
                "field": "tag_slugs",
                "size": 30
            },
            "aggs": {
                "tag_names": {
                    "terms": {
                        "field": "tag_names",
                        "size": 1
                    }
                }
            }
        },
        "authors": {
            "terms": {
                "field": "author_username",
                "size": 20
            },
            "aggs": {
                "author_names": {
                    "terms": {
                        "field": "author_full_name.keyword",
                        "size": 1
                    }
                }
            }
        }
    }
    
    return es_query


def extract_highlights(highlight_data: Dict[str, List[str]]) -> List[SearchHighlight]:
    """Extract highlights from Elasticsearch response"""
    highlights = []
    
    for field, fragments in highlight_data.items():
        highlights.append(SearchHighlight(
            field=field,
            fragments=fragments
        ))
    
    return highlights


def parse_aggregations(aggs: Dict[str, Any]) -> SearchFacets:
    """Parse Elasticsearch aggregations into SearchFacets"""
    facets = SearchFacets()
    
    # Categories
    if "categories" in aggs:
        for bucket in aggs["categories"]["buckets"]:
            # Get category name from sub-aggregation or use slug
            category_name = bucket["key"]
            if "category_names" in bucket and bucket["category_names"]["buckets"]:
                category_name = bucket["category_names"]["buckets"][0]["key"]
            
            facets.categories.append(SearchFacet(
                key=bucket["key"],  # slug
                count=bucket["doc_count"]
            ))
    
    # Tags
    if "tags" in aggs:
        for bucket in aggs["tags"]["buckets"]:
            # Get tag name from sub-aggregation or use slug
            tag_name = bucket["key"]
            if "tag_names" in bucket and bucket["tag_names"]["buckets"]:
                tag_name = bucket["tag_names"]["buckets"][0]["key"]
            
            facets.tags.append(SearchFacet(
                key=bucket["key"],  # slug
                count=bucket["doc_count"]
            ))
    
    # Authors
    if "authors" in aggs:
        for bucket in aggs["authors"]["buckets"]:
            # Get author name from sub-aggregation or use username
            author_name = bucket["key"]
            if "author_names" in bucket and bucket["author_names"]["buckets"]:
                author_name = bucket["author_names"]["buckets"][0]["key"]
            
            facets.authors.append(SearchFacet(
                key=bucket["key"],  # username
                count=bucket["doc_count"]
            ))
    
    return facets


def create_blog_post_document(blog_post, author, category=None, tags=None):
    """Create BlogPostSearchDocument from database models"""
    from src.search.schemas import BlogPostSearchDocument
    
    # Prepare tags data
    tag_data = []
    tag_names = []
    tag_slugs = []
    
    if tags:
        for tag in tags:
            tag_dict = {
                "id": tag.id,
                "name": tag.name,
                "slug": tag.slug
            }
            tag_data.append(tag_dict)
            tag_names.append(tag.name)
            tag_slugs.append(tag.slug)
    
    return BlogPostSearchDocument(
        id=blog_post.id,
        title=blog_post.title,
        slug=blog_post.slug,
        excerpt=blog_post.excerpt,
        content=blog_post.content,
        meta_description=blog_post.meta_description,
        featured_image=blog_post.featured_image,
        is_published=blog_post.is_published,
        is_featured=blog_post.is_featured,
        view_count=blog_post.view_count,
        created_at=blog_post.created_at,
        updated_at=blog_post.updated_at,
        published_at=blog_post.published_at,
        
        # Author information
        author_id=author.id,
        author_username=author.username,
        author_full_name=author.full_name,
        
        # Category information
        category_id=category.id if category else None,
        category_name=category.name if category else None,
        category_slug=category.slug if category else None,
        
        # Tags information
        tags=tag_data,
        tag_names=tag_names,
        tag_slugs=tag_slugs
    )


def clean_search_query(query: str) -> str:
    """Clean and sanitize search query"""
    if not query:
        return ""
    
    # Remove excessive whitespace
    query = " ".join(query.split())
    
    # Remove potentially harmful characters
    dangerous_chars = ['<', '>', '"', "'", '&', ';']
    for char in dangerous_chars:
        query = query.replace(char, '')
    
    # Limit length
    return query[:500]


def build_autocomplete_query(query: str, size: int = 10) -> Dict[str, Any]:
    """Build autocomplete query for search suggestions"""
    clean_query = clean_search_query(query)
    
    return {
        "query": {
            "bool": {
                "should": [
                    {
                        "match_phrase_prefix": {
                            "title": {
                                "query": clean_query,
                                "boost": 3
                            }
                        }
                    },
                    {
                        "match_phrase_prefix": {
                            "tag_names": {
                                "query": clean_query,
                                "boost": 2
                            }
                        }
                    },
                    {
                        "match_phrase_prefix": {
                            "category_name": {
                                "query": clean_query,
                                "boost": 2
                            }
                        }
                    }
                ],
                "filter": [
                    {"term": {"is_published": True}}
                ]
            }
        },
        "_source": ["title", "slug", "category_name", "tag_names"],
        "size": size
    }