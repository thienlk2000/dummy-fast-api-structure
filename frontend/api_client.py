import requests
import streamlit as st
from typing import Dict, List, Optional, Any
import json
from datetime import datetime


class FastAPIClient:
    """Client for communicating with FastAPI backend"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json",
            "Accept": "application/json"
        })
    
    def _make_request(
        self, 
        method: str, 
        endpoint: str, 
        params: Optional[Dict] = None,
        json_data: Optional[Dict] = None,
        timeout: int = 30
    ) -> Optional[Dict]:
        """Make HTTP request to FastAPI backend"""
        url = f"{self.base_url}{endpoint}"
        
        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                json=json_data,
                timeout=timeout
            )
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 422:
                error_detail = response.json().get("detail", "Validation error")
                st.error(f"Validation Error: {error_detail}")
                return None
            else:
                st.error(f"API Error {response.status_code}: {response.text}")
                return None
                
        except requests.exceptions.ConnectionError:
            st.error("❌ Cannot connect to FastAPI backend. Please ensure the server is running.")
            return None
        except requests.exceptions.Timeout:
            st.error("⏱️ Request timed out. Please try again.")
            return None
        except Exception as e:
            st.error(f"Request failed: {str(e)}")
            return None
    
    def get(self, endpoint: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """GET request"""
        return self._make_request("GET", endpoint, params=params)
    
    def post(self, endpoint: str, data: Optional[Dict] = None) -> Optional[Dict]:
        """POST request"""
        return self._make_request("POST", endpoint, json_data=data)
    
    def put(self, endpoint: str, data: Optional[Dict] = None) -> Optional[Dict]:
        """PUT request"""
        return self._make_request("PUT", endpoint, json_data=data)
    
    def delete(self, endpoint: str) -> Optional[Dict]:
        """DELETE request"""
        return self._make_request("DELETE", endpoint)
    
    # Blog Management Methods
    def get_blog_posts(
        self, 
        skip: int = 0, 
        limit: int = 20, 
        category_id: Optional[int] = None,
        published_only: bool = False
    ) -> Optional[Dict]:
        """Get blog posts with pagination"""
        params = {
            "skip": skip,
            "limit": limit,
            "published_only": published_only
        }
        if category_id:
            params["category_id"] = category_id
        
        return self.get("/blog/posts", params=params)
    
    def get_blog_post(self, post_id: int) -> Optional[Dict]:
        """Get single blog post by ID"""
        return self.get(f"/blog/posts/{post_id}")
    
    def create_blog_post(self, post_data: Dict) -> Optional[Dict]:
        """Create new blog post"""
        return self.post("/blog/posts", data=post_data)
    
    def update_blog_post(self, post_id: int, post_data: Dict) -> Optional[Dict]:
        """Update existing blog post"""
        return self.put(f"/blog/posts/{post_id}", data=post_data)
    
    def delete_blog_post(self, post_id: int) -> Optional[Dict]:
        """Delete blog post"""
        return self.delete(f"/blog/posts/{post_id}")
    
    def get_categories(self, limit: int = 100) -> Optional[List[Dict]]:
        """Get all categories"""
        response = self.get("/blog/categories", params={"limit": limit})
        return response.get("items", []) if response else []
    
    def create_category(self, category_data: Dict) -> Optional[Dict]:
        """Create new category"""
        return self.post("/blog/categories", data=category_data)
    
    def get_tags(self, limit: int = 100) -> Optional[List[Dict]]:
        """Get all tags"""
        response = self.get("/blog/tags", params={"limit": limit})
        return response.get("items", []) if response else []
    
    def create_tag(self, tag_data: Dict) -> Optional[Dict]:
        """Create new tag"""
        return self.post("/blog/tags", data=tag_data)
    
    # Search Methods
    def search_posts(
        self,
        query: str,
        limit: int = 20,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None
    ) -> Optional[Dict]:
        """Search blog posts using Elasticsearch"""
        params = {
            "q": query,
            "limit": limit
        }
        
        if category:
            params["category"] = category
        if tags:
            params["tags"] = ",".join(tags)
        if date_from:
            params["date_from"] = date_from
        if date_to:
            params["date_to"] = date_to
        
        return self.get("/search/posts", params=params)
    
    def get_search_suggestions(self, query: str) -> Optional[List[str]]:
        """Get search suggestions"""
        response = self.get("/search/suggest", params={"q": query})
        return response.get("suggestions", []) if response else []
    
    # AI Methods
    def categorize_post(
        self,
        title: str,
        content: str,
        provider: Optional[str] = None
    ) -> Optional[Dict]:
        """Categorize blog post using AI"""
        data = {
            "title": title,
            "content": content
        }
        if provider:
            data["provider"] = provider
        
        return self.post("/ai/categorize", data=data)
    
    def categorize_post_enhanced(
        self,
        title: str,
        content: str,
        validate_externally: bool = False,
        enrich_with_external_data: bool = False,
        provider: Optional[str] = None
    ) -> Optional[Dict]:
        """Enhanced categorization with external validation"""
        data = {
            "title": title,
            "content": content,
            "validate_externally": validate_externally,
            "enrich_with_external_data": enrich_with_external_data
        }
        if provider:
            data["provider"] = provider
        
        return self.post("/ai/categorize/enhanced", data=data)
    
    def analyze_topic(
        self,
        title: str,
        content: str,
        provider: Optional[str] = None
    ) -> Optional[Dict]:
        """Analyze blog post topic"""
        data = {
            "title": title,
            "content": content
        }
        if provider:
            data["provider"] = provider
        
        return self.post("/ai/analyze/topic", data=data)
    
    def suggest_tags(
        self,
        title: str,
        content: str,
        max_tags: int = 10,
        provider: Optional[str] = None
    ) -> Optional[Dict]:
        """Suggest tags for blog post"""
        data = {
            "title": title,
            "content": content,
            "max_tags": max_tags
        }
        if provider:
            data["provider"] = provider
        
        return self.post("/ai/suggest/tags", data=data)
    
    def analyze_content(
        self,
        title: str,
        content: str,
        include_improvements: bool = True,
        include_seo_analysis: bool = True,
        provider: Optional[str] = None
    ) -> Optional[Dict]:
        """Comprehensive content analysis"""
        data = {
            "title": title,
            "content": content,
            "include_improvements": include_improvements,
            "include_seo_analysis": include_seo_analysis
        }
        if provider:
            data["provider"] = provider
        
        return self.post("/ai/analyze/content", data=data)
    
    def enrich_content(
        self,
        title: str,
        content: str,
        include_wikipedia: bool = True,
        include_news: bool = False,
        include_github: bool = True,
        max_results_per_source: int = 3
    ) -> Optional[Dict]:
        """Enrich content with external data"""
        data = {
            "title": title,
            "content": content,
            "include_wikipedia": include_wikipedia,
            "include_news": include_news,
            "include_github": include_github,
            "max_results_per_source": max_results_per_source
        }
        
        return self.post("/ai/enrich/content", data=data)
    
    def generate_meta_description(
        self,
        title: str,
        content: str,
        max_length: int = 160,
        provider: Optional[str] = None
    ) -> Optional[Dict]:
        """Generate SEO meta description"""
        data = {
            "title": title,
            "content": content,
            "max_length": max_length
        }
        if provider:
            data["provider"] = provider
        
        return self.post("/ai/generate/meta-description", data=data)
    
    def validate_category(
        self,
        category: str,
        content: str,
        check_wikipedia: bool = True,
        check_github: bool = True
    ) -> Optional[Dict]:
        """Validate category using external sources"""
        data = {
            "category": category,
            "content": content,
            "check_wikipedia": check_wikipedia,
            "check_github": check_github
        }
        
        return self.post("/ai/validate/category", data=data)
    
    def search_external_apis(
        self,
        query: str,
        source: str,
        limit: int = 5
    ) -> Optional[Dict]:
        """Search external APIs"""
        params = {
            "query": query,
            "source": source,
            "limit": limit
        }
        
        return self.get("/ai/external/search", params=params)
    
    # Analytics Methods
    def get_blog_stats(self) -> Optional[Dict]:
        """Get blog statistics"""
        return self.get("/blog/stats")
    
    def get_ai_stats(self) -> Optional[Dict]:
        """Get AI service statistics"""
        return self.get("/ai/stats")
    
    def get_search_stats(self) -> Optional[Dict]:
        """Get search statistics"""
        return self.get("/search/stats")
    
    # Health Check Methods
    def check_health(self) -> Optional[Dict]:
        """Check overall system health"""
        return self.get("/health")
    
    def check_ai_health(self) -> Optional[Dict]:
        """Check AI service health"""
        return self.get("/ai/health")
    
    def check_search_health(self) -> Optional[Dict]:
        """Check search service health"""
        return self.get("/search/health")
    
    def check_external_apis_health(self) -> Optional[Dict]:
        """Check external APIs health"""
        return self.get("/ai/external/health")