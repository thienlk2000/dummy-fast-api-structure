import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from urllib.parse import quote

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from src.core.config import settings

logger = logging.getLogger(__name__)


class RateLimiter:
    """Simple rate limiter for external API calls"""
    
    def __init__(self, max_requests: int, time_window: int = 60):
        self.max_requests = max_requests
        self.time_window = time_window
        self.requests = []
    
    async def wait_if_needed(self):
        """Wait if rate limit would be exceeded"""
        now = datetime.now()
        # Remove old requests outside time window
        self.requests = [req_time for req_time in self.requests 
                        if (now - req_time).seconds < self.time_window]
        
        if len(self.requests) >= self.max_requests:
            # Calculate wait time
            oldest_request = min(self.requests)
            wait_time = self.time_window - (now - oldest_request).seconds
            if wait_time > 0:
                logger.info(f"Rate limit reached, waiting {wait_time} seconds")
                await asyncio.sleep(wait_time)
        
        self.requests.append(now)


class ExternalAPIClient:
    """Client for external API integrations"""
    
    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=settings.content_api_timeout,
            headers={"User-Agent": f"{settings.app_name}/{settings.app_version}"}
        )
        self.rate_limiter = RateLimiter(settings.max_external_requests_per_minute)
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError))
    )
    async def _make_request(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Make HTTP request with retry logic and rate limiting"""
        await self.rate_limiter.wait_if_needed()
        
        try:
            response = await self.client.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=json_data
            )
            response.raise_for_status()
            return response.json()
            
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error {e.response.status_code} for {url}: {e.response.text}")
            raise
        except httpx.RequestError as e:
            logger.error(f"Request error for {url}: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error for {url}: {e}")
            raise
    
    async def search_wikipedia(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search Wikipedia for related content"""
        try:
            # Search for pages
            search_url = f"{settings.wikipedia_api_url}/page/summary/{quote(query)}"
            
            result = await self._make_request("GET", search_url)
            
            if result.get("type") == "standard":
                return [{
                    "title": result.get("title", ""),
                    "extract": result.get("extract", ""),
                    "url": result.get("content_urls", {}).get("desktop", {}).get("page", ""),
                    "thumbnail": result.get("thumbnail", {}).get("source") if result.get("thumbnail") else None,
                    "source": "wikipedia"
                }]
            
            return []
            
        except Exception as e:
            logger.error(f"Wikipedia search failed for '{query}': {e}")
            return []
    
    async def fetch_related_news(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Fetch related news articles"""
        if not settings.news_api_key:
            logger.warning("News API key not configured")
            return []
        
        try:
            url = f"{settings.news_api_url}/everything"
            params = {
                "q": query,
                "apiKey": settings.news_api_key,
                "pageSize": limit,
                "sortBy": "relevancy",
                "language": "en"
            }
            
            result = await self._make_request("GET", url, params=params)
            
            articles = []
            for article in result.get("articles", [])[:limit]:
                articles.append({
                    "title": article.get("title", ""),
                    "description": article.get("description", ""),
                    "url": article.get("url", ""),
                    "published_at": article.get("publishedAt", ""),
                    "source": article.get("source", {}).get("name", "Unknown"),
                    "image_url": article.get("urlToImage")
                })
            
            return articles
            
        except Exception as e:
            logger.error(f"News API search failed for '{query}': {e}")
            return []
    
    async def search_github_repos(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search GitHub repositories for related projects"""
        try:
            url = f"{settings.github_api_url}/search/repositories"
            params = {
                "q": query,
                "sort": "stars",
                "order": "desc",
                "per_page": limit
            }
            
            result = await self._make_request("GET", url, params=params)
            
            repos = []
            for repo in result.get("items", [])[:limit]:
                repos.append({
                    "name": repo.get("full_name", ""),
                    "description": repo.get("description", ""),
                    "url": repo.get("html_url", ""),
                    "stars": repo.get("stargazers_count", 0),
                    "language": repo.get("language", ""),
                    "topics": repo.get("topics", []),
                    "source": "github"
                })
            
            return repos
            
        except Exception as e:
            logger.error(f"GitHub search failed for '{query}': {e}")
            return []
    
    async def validate_category_relevance(self, category: str, content: str) -> Dict[str, Any]:
        """Validate if a category is relevant using external sources"""
        try:
            # Search for category-related content
            wiki_results = await self.search_wikipedia(category, limit=3)
            github_results = await self.search_github_repos(f"{category} tutorial", limit=3)
            
            # Simple relevance scoring
            relevance_score = 0.5  # Base score
            
            if wiki_results:
                relevance_score += 0.2
                # Check if content keywords appear in Wikipedia extract
                content_words = set(content.lower().split()[:50])  # First 50 words
                for result in wiki_results:
                    extract_words = set(result.get("extract", "").lower().split())
                    overlap = len(content_words.intersection(extract_words))
                    if overlap > 5:
                        relevance_score += 0.1
            
            if github_results:
                relevance_score += 0.2
                # Check if any repos are highly starred (>1000)
                for repo in github_results:
                    if repo.get("stars", 0) > 1000:
                        relevance_score += 0.1
                        break
            
            return {
                "category": category,
                "relevance_score": min(relevance_score, 1.0),
                "wikipedia_results": len(wiki_results),
                "github_results": len(github_results),
                "is_relevant": relevance_score > 0.6
            }
            
        except Exception as e:
            logger.error(f"Category validation failed for '{category}': {e}")
            return {
                "category": category,
                "relevance_score": 0.5,
                "is_relevant": True,  # Default to relevant if validation fails
                "error": str(e)
            }
    
    async def enrich_content_with_external_data(
        self, 
        title: str, 
        content: str,
        include_wikipedia: bool = True,
        include_news: bool = False,
        include_github: bool = True
    ) -> Dict[str, Any]:
        """Enrich blog content with external data"""
        if not settings.enable_external_enrichment:
            return {"enriched": False, "reason": "External enrichment disabled"}
        
        enrichment_data = {
            "enriched": True,
            "title": title,
            "related_content": {
                "wikipedia": [],
                "news": [],
                "github": []
            },
            "suggested_keywords": [],
            "external_links": []
        }
        
        # Extract key terms for searching
        key_terms = self._extract_key_terms(title, content)
        main_query = key_terms[0] if key_terms else title
        
        try:
            # Parallel execution of external API calls
            tasks = []
            
            if include_wikipedia:
                tasks.append(("wikipedia", self.search_wikipedia(main_query, limit=3)))
            
            if include_news and settings.news_api_key:
                tasks.append(("news", self.fetch_related_news(main_query, limit=3)))
            
            if include_github:
                tasks.append(("github", self.search_github_repos(main_query, limit=3)))
            
            # Execute all requests concurrently
            if tasks:
                results = await asyncio.gather(
                    *[task[1] for task in tasks],
                    return_exceptions=True
                )
                
                # Process results
                for i, (source, result) in enumerate(zip([task[0] for task in tasks], results)):
                    if isinstance(result, Exception):
                        logger.error(f"Error fetching {source} data: {result}")
                    else:
                        enrichment_data["related_content"][source] = result
                        
                        # Extract links
                        for item in result:
                            if item.get("url"):
                                enrichment_data["external_links"].append({
                                    "title": item.get("title", item.get("name", "")),
                                    "url": item.get("url"),
                                    "source": source
                                })
            
            # Generate suggested keywords from external content
            enrichment_data["suggested_keywords"] = self._extract_keywords_from_external_data(
                enrichment_data["related_content"]
            )
            
            return enrichment_data
            
        except Exception as e:
            logger.error(f"Content enrichment failed: {e}")
            return {
                "enriched": False,
                "error": str(e),
                "title": title
            }
    
    def _extract_key_terms(self, title: str, content: str) -> List[str]:
        """Extract key terms for searching"""
        # Simple implementation - could be enhanced with NLP
        import re
        
        # Combine title and first paragraph of content
        text = f"{title} {content[:200]}"
        
        # Remove common words and extract meaningful terms
        stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
            'of', 'with', 'by', 'this', 'that', 'these', 'those', 'is', 'are', 
            'was', 'were', 'be', 'been', 'have', 'has', 'had', 'do', 'does', 'did'
        }
        
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
        key_terms = [word for word in words if word not in stop_words]
        
        # Return top 5 most frequent terms
        from collections import Counter
        term_counts = Counter(key_terms)
        return [term for term, _ in term_counts.most_common(5)]
    
    def _extract_keywords_from_external_data(self, external_content: Dict[str, List]) -> List[str]:
        """Extract keywords from external content"""
        keywords = set()
        
        # Extract from Wikipedia
        for item in external_content.get("wikipedia", []):
            extract = item.get("extract", "")
            words = re.findall(r'\b[a-zA-Z]{4,}\b', extract.lower())
            keywords.update(words[:10])  # Top 10 words per item
        
        # Extract from GitHub topics
        for item in external_content.get("github", []):
            topics = item.get("topics", [])
            keywords.update(topics)
        
        # Extract from news
        for item in external_content.get("news", []):
            description = item.get("description", "")
            words = re.findall(r'\b[a-zA-Z]{4,}\b', description.lower())
            keywords.update(words[:5])  # Top 5 words per item
        
        return list(keywords)[:20]  # Return top 20 keywords


# Global client instance
external_api_client = ExternalAPIClient()