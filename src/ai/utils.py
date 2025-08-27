import re
import json
import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


def clean_text_for_analysis(text: str, max_length: int = 4000) -> str:
    """Clean and truncate text for LLM analysis"""
    if not text:
        return ""
    
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    
    # Remove HTML tags if present
    text = re.sub(r'<[^>]+>', '', text)
    
    # Remove markdown formatting for cleaner analysis
    text = re.sub(r'[#*`_~]', '', text)
    
    # Truncate if too long
    if len(text) > max_length:
        text = text[:max_length] + "..."
    
    return text


def extract_json_from_response(response: str) -> Dict[str, Any]:
    """Extract JSON data from LLM response"""
    try:
        # Try to parse the entire response as JSON
        return json.loads(response.strip())
    except json.JSONDecodeError:
        # Look for JSON block in the response
        json_pattern = r'```json\s*(.*?)\s*```'
        match = re.search(json_pattern, response, re.DOTALL)
        
        if match:
            try:
                return json.loads(match.group(1).strip())
            except json.JSONDecodeError:
                pass
        
        # Look for JSON without code blocks
        json_pattern = r'\{.*\}'
        match = re.search(json_pattern, response, re.DOTALL)
        
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        
        # Fallback: create a simple response
        logger.warning(f"Could not extract JSON from response: {response[:200]}...")
        return {"raw_response": response}


def calculate_content_hash(title: str, content: str) -> str:
    """Calculate a hash for content to detect duplicates"""
    import hashlib
    
    combined_text = f"{title.lower().strip()} {content.lower().strip()}"
    combined_text = re.sub(r'\s+', ' ', combined_text)
    
    return hashlib.md5(combined_text.encode('utf-8')).hexdigest()


def estimate_token_count(text: str, model: str = "gpt-3.5-turbo") -> int:
    """Estimate token count for the given text and model"""
    try:
        import tiktoken
        
        # Get encoding for the model
        if "gpt-4" in model:
            encoding = tiktoken.encoding_for_model("gpt-4")
        elif "gpt-3.5" in model:
            encoding = tiktoken.encoding_for_model("gpt-3.5-turbo")
        else:
            # Fallback to cl100k_base encoding
            encoding = tiktoken.get_encoding("cl100k_base")
        
        return len(encoding.encode(text))
    
    except ImportError:
        # Rough estimation: 1 token H 4 characters
        return len(text) // 4
    except Exception as e:
        logger.warning(f"Token count estimation failed: {e}")
        return len(text) // 4


def validate_category_name(name: str) -> bool:
    """Validate category name format"""
    if not name or len(name.strip()) < 2:
        return False
    
    # Check if it's reasonable length
    if len(name) > 50:
        return False
    
    # Check for valid characters (alphanumeric, spaces, hyphens)
    if not re.match(r'^[a-zA-Z0-9\s\-&]+$', name):
        return False
    
    return True


def create_slug(text: str) -> str:
    """Create URL-friendly slug from text"""
    # Convert to lowercase and replace spaces/special chars with hyphens
    slug = re.sub(r'[^\w\s-]', '', text.lower())
    slug = re.sub(r'[-\s]+', '-', slug)
    return slug.strip('-')


def validate_tag_name(name: str) -> bool:
    """Validate tag name format"""
    if not name or len(name.strip()) < 1:
        return False
    
    # Check length
    if len(name) > 30:
        return False
    
    # Check for valid characters
    if not re.match(r'^[a-zA-Z0-9\s\-\.\+#]+$', name):
        return False
    
    return True


def extract_keywords_from_text(text: str, max_keywords: int = 20) -> List[str]:
    """Extract potential keywords from text using simple heuristics"""
    # Remove common words
    stop_words = {
        'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
        'of', 'with', 'by', 'this', 'that', 'these', 'those', 'is', 'are', 'was',
        'were', 'be', 'been', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
        'would', 'could', 'should', 'can', 'may', 'might', 'must', 'shall',
        'it', 'its', 'he', 'she', 'they', 'we', 'you', 'i', 'me', 'him', 'her',
        'them', 'us', 'my', 'your', 'his', 'their', 'our'
    }
    
    # Extract words
    words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
    
    # Filter out stop words and count frequency
    word_freq = {}
    for word in words:
        if word not in stop_words and len(word) >= 3:
            word_freq[word] = word_freq.get(word, 0) + 1
    
    # Sort by frequency and return top keywords
    sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
    return [word for word, _ in sorted_words[:max_keywords]]


def calculate_reading_time(text: str, words_per_minute: int = 200) -> int:
    """Calculate estimated reading time in minutes"""
    # Count words
    word_count = len(text.split())
    
    # Calculate reading time (minimum 1 minute)
    reading_time = max(1, round(word_count / words_per_minute))
    
    return reading_time


def detect_content_language(text: str) -> str:
    """Simple language detection (basic implementation)"""
    # This is a very basic implementation
    # In a real application, you'd use a proper language detection library
    
    # Common English words
    english_words = {'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with'}
    
    words = set(re.findall(r'\b[a-zA-Z]+\b', text.lower()))
    english_score = len(words.intersection(english_words))
    
    # Simple threshold
    if english_score >= 3:
        return "en"
    else:
        return "unknown"


def format_confidence_score(score: Optional[float]) -> str:
    """Format confidence score for display"""
    if score is None:
        return "N/A"
    
    percentage = int(score * 100)
    if percentage >= 90:
        return f"{percentage}% (Very High)"
    elif percentage >= 75:
        return f"{percentage}% (High)"
    elif percentage >= 50:
        return f"{percentage}% (Medium)"
    else:
        return f"{percentage}% (Low)"


def sanitize_llm_response(response: str) -> str:
    """Sanitize LLM response to remove potential harmful content"""
    if not response:
        return ""
    
    # Remove potential code injection attempts
    response = re.sub(r'<script[^>]*>.*?</script>', '', response, flags=re.IGNORECASE | re.DOTALL)
    response = re.sub(r'javascript:', '', response, flags=re.IGNORECASE)
    response = re.sub(r'on\w+\s*=', '', response, flags=re.IGNORECASE)
    
    # Limit length
    if len(response) > 5000:
        response = response[:5000] + "..."
    
    return response.strip()


async def rate_limit_requests(requests: List[Any], max_concurrent: int = 5, delay: float = 0.1) -> List[Any]:
    """Rate limit concurrent requests to avoid API limits"""
    semaphore = asyncio.Semaphore(max_concurrent)
    
    async def limited_request(request_func):
        async with semaphore:
            result = await request_func
            await asyncio.sleep(delay)  # Small delay between requests
            return result
    
    # Execute requests with rate limiting
    tasks = [limited_request(request) for request in requests]
    return await asyncio.gather(*tasks, return_exceptions=True)


def parse_list_from_text(text: str, separator: str = ',') -> List[str]:
    """Parse a list of items from text"""
    if not text:
        return []
    
    items = [item.strip() for item in text.split(separator)]
    return [item for item in items if item]  # Remove empty items


def merge_similar_categories(categories: List[str], similarity_threshold: float = 0.8) -> List[str]:
    """Merge similar category names (basic implementation)"""
    if len(categories) <= 1:
        return categories
    
    # Simple similarity check based on common words
    unique_categories = []
    
    for category in categories:
        is_similar = False
        category_words = set(category.lower().split())
        
        for existing in unique_categories:
            existing_words = set(existing.lower().split())
            
            # Calculate Jaccard similarity
            if len(category_words) > 0 and len(existing_words) > 0:
                intersection = len(category_words.intersection(existing_words))
                union = len(category_words.union(existing_words))
                similarity = intersection / union
                
                if similarity >= similarity_threshold:
                    is_similar = True
                    break
        
        if not is_similar:
            unique_categories.append(category)
    
    return unique_categories


def get_content_statistics(content: str) -> Dict[str, Any]:
    """Get basic statistics about content"""
    if not content:
        return {
            "word_count": 0,
            "character_count": 0,
            "paragraph_count": 0,
            "sentence_count": 0,
            "average_words_per_sentence": 0,
            "reading_time_minutes": 0
        }
    
    # Count words
    words = content.split()
    word_count = len(words)
    
    # Count characters
    character_count = len(content)
    
    # Count paragraphs (rough estimation)
    paragraph_count = len([p for p in content.split('\n\n') if p.strip()])
    
    # Count sentences (rough estimation)
    sentence_count = len(re.findall(r'[.!?]+', content))
    
    # Average words per sentence
    avg_words_per_sentence = word_count / max(1, sentence_count)
    
    # Reading time
    reading_time = calculate_reading_time(content)
    
    return {
        "word_count": word_count,
        "character_count": character_count,
        "paragraph_count": max(1, paragraph_count),
        "sentence_count": max(1, sentence_count),
        "average_words_per_sentence": round(avg_words_per_sentence, 1),
        "reading_time_minutes": reading_time
    }