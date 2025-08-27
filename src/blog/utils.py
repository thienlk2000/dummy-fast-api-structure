import re
from typing import List, Dict, Any
from datetime import datetime
import html
from urllib.parse import quote, unquote


def create_slug(text: str) -> str:
    """Create a URL-friendly slug from text"""
    # Convert to lowercase and replace spaces with hyphens
    slug = re.sub(r'[^\w\s-]', '', text.lower())
    slug = re.sub(r'[-\s]+', '-', slug)
    return slug.strip('-')


def truncate_text(text: str, length: int = 100, suffix: str = "...") -> str:
    """Truncate text to specified length with suffix"""
    if len(text) <= length:
        return text
    return text[:length].rsplit(' ', 1)[0] + suffix


def extract_excerpt(content: str, length: int = 200) -> str:
    """Extract excerpt from HTML content"""
    # Remove HTML tags
    clean_text = re.sub(r'<[^>]+>', '', content)
    # Decode HTML entities
    clean_text = html.unescape(clean_text)
    # Remove extra whitespace
    clean_text = re.sub(r'\s+', ' ', clean_text).strip()
    return truncate_text(clean_text, length)


def extract_reading_time(content: str, words_per_minute: int = 200) -> int:
    """Calculate estimated reading time in minutes"""
    # Remove HTML tags
    clean_text = re.sub(r'<[^>]+>', '', content)
    # Count words
    word_count = len(clean_text.split())
    # Calculate reading time
    reading_time = max(1, round(word_count / words_per_minute))
    return reading_time


def generate_meta_description(content: str, title: str, length: int = 160) -> str:
    """Generate meta description from content and title"""
    excerpt = extract_excerpt(content, length - len(title) - 10)
    return f"{title} - {excerpt}"


def sanitize_html(content: str) -> str:
    """Basic HTML sanitization (you might want to use a proper library like bleach)"""
    # This is a basic implementation - consider using bleach for production
    allowed_tags = ['p', 'br', 'strong', 'em', 'u', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 
                   'ul', 'ol', 'li', 'a', 'img', 'blockquote', 'code', 'pre']
    
    # Remove script and style tags completely
    content = re.sub(r'<(script|style)[^>]*?>.*?</\1>', '', content, flags=re.DOTALL | re.IGNORECASE)
    
    # Remove on* event handlers
    content = re.sub(r'\son\w+\s*=\s*["\'][^"\'>]*["\']', '', content, flags=re.IGNORECASE)
    
    return content


def format_blog_post_url(slug: str, base_url: str = "") -> str:
    """Format blog post URL"""
    return f"{base_url}/blog/{quote(slug)}"


def parse_tags(tag_string: str) -> List[str]:
    """Parse comma-separated tags string into list"""
    if not tag_string:
        return []
    
    tags = [tag.strip() for tag in tag_string.split(',')]
    return [tag for tag in tags if tag]  # Remove empty tags


def generate_sitemap_entry(post, base_url: str = "") -> Dict[str, Any]:
    """Generate sitemap entry for a blog post"""
    return {
        'loc': format_blog_post_url(post.slug, base_url),
        'lastmod': post.updated_at.isoformat() if post.updated_at else post.created_at.isoformat(),
        'changefreq': 'weekly',
        'priority': '0.8' if post.is_featured else '0.6'
    }


def get_related_posts_by_tags(current_post, all_posts: List, limit: int = 3) -> List:
    """Get related posts based on shared tags"""
    if not current_post.tags:
        return []
    
    current_tag_ids = {tag.id for tag in current_post.tags}
    scored_posts = []
    
    for post in all_posts:
        if post.id == current_post.id or not post.is_published:
            continue
        
        post_tag_ids = {tag.id for tag in post.tags}
        shared_tags = len(current_tag_ids.intersection(post_tag_ids))
        
        if shared_tags > 0:
            scored_posts.append((post, shared_tags))
    
    # Sort by shared tags count and then by creation date
    scored_posts.sort(key=lambda x: (x[1], x[0].created_at), reverse=True)
    
    return [post for post, _ in scored_posts[:limit]]


def validate_image_url(url: str) -> bool:
    """Basic URL validation for images"""
    if not url:
        return True  # Empty URL is valid (optional field)
    
    # Basic URL pattern
    url_pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+'  # domain...
        r'[A-Z]{2,6}\.?|'  # host...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    
    return bool(url_pattern.match(url))


def format_publish_date(date: datetime, format_string: str = "%B %d, %Y") -> str:
    """Format publish date for display"""
    return date.strftime(format_string)


def calculate_post_stats(posts: List) -> Dict[str, Any]:
    """Calculate statistics for a list of posts"""
    if not posts:
        return {
            'total_posts': 0,
            'total_views': 0,
            'avg_views': 0,
            'published_posts': 0,
            'draft_posts': 0
        }
    
    total_posts = len(posts)
    total_views = sum(post.view_count for post in posts)
    published_posts = sum(1 for post in posts if post.is_published)
    draft_posts = total_posts - published_posts
    
    return {
        'total_posts': total_posts,
        'total_views': total_views,
        'avg_views': total_views / total_posts if total_posts > 0 else 0,
        'published_posts': published_posts,
        'draft_posts': draft_posts
    }