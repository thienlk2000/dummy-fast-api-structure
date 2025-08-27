from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum
from datetime import datetime


class LLMProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


class TechnicalLevel(str, Enum):
    BEGINNER = "Beginner"
    INTERMEDIATE = "Intermediate"
    ADVANCED = "Advanced"


class ContentType(str, Enum):
    TUTORIAL = "Tutorial"
    OPINION = "Opinion"
    NEWS = "News"
    REVIEW = "Review"
    ANALYSIS = "Analysis"
    GUIDE = "Guide"
    COMPARISON = "Comparison"


class ContentSentiment(str, Enum):
    POSITIVE = "Positive"
    NEUTRAL = "Neutral"
    NEGATIVE = "Negative"


class CategorizationRequest(BaseModel):
    title: str = Field(..., description="Blog post title")
    content: str = Field(..., description="Blog post content")
    existing_categories: Optional[List[str]] = Field(default=[], description="List of existing category names")
    provider: Optional[LLMProvider] = Field(None, description="LLM provider to use")
    model: Optional[str] = Field(None, description="Specific model to use")


class CategorizationResponse(BaseModel):
    suggested_category: str = Field(..., description="Suggested category name")
    confidence_score: Optional[float] = Field(None, ge=0, le=1, description="Confidence in suggestion (0-1)")
    reasoning: Optional[str] = Field(None, description="Explanation for the categorization")
    alternative_categories: Optional[List[str]] = Field(default=[], description="Alternative category suggestions")
    is_new_category: bool = Field(False, description="Whether this is a new category suggestion")
    processing_time: Optional[float] = Field(None, description="Time taken to process in seconds")


class TopicAnalysisRequest(BaseModel):
    title: str = Field(..., description="Blog post title")
    content: str = Field(..., description="Blog post content")
    provider: Optional[LLMProvider] = Field(None, description="LLM provider to use")
    model: Optional[str] = Field(None, description="Specific model to use")


class TopicAnalysisResponse(BaseModel):
    primary_topic: str = Field(..., description="Main topic of the post")
    secondary_topics: List[str] = Field(default=[], description="Supporting topics")
    keywords: List[str] = Field(default=[], description="Relevant keywords")
    technical_level: TechnicalLevel = Field(..., description="Technical difficulty level")
    content_type: ContentType = Field(..., description="Type of content")
    summary: str = Field(..., description="Brief summary of the content")
    processing_time: Optional[float] = Field(None, description="Time taken to process in seconds")


class CategoryCreationSuggestion(BaseModel):
    name: str = Field(..., description="Suggested category name")
    slug: str = Field(..., description="URL-friendly slug")
    description: str = Field(..., description="Category description")
    color: Optional[str] = Field(None, description="Suggested hex color for category")


class TagSuggestion(BaseModel):
    name: str = Field(..., description="Tag name")
    slug: str = Field(..., description="URL-friendly slug")
    existing: bool = Field(..., description="Whether this tag already exists")
    relevance_score: Optional[float] = Field(None, ge=0, le=1, description="Relevance score (0-1)")


class TagSuggestionRequest(BaseModel):
    title: str = Field(..., description="Blog post title")
    content: str = Field(..., description="Blog post content")
    existing_tags: Optional[List[str]] = Field(default=[], description="List of existing tag names")
    max_tags: Optional[int] = Field(10, ge=1, le=20, description="Maximum number of tags to suggest")
    provider: Optional[LLMProvider] = Field(None, description="LLM provider to use")


class TagSuggestionResponse(BaseModel):
    suggested_tags: List[TagSuggestion] = Field(..., description="List of suggested tags")
    processing_time: Optional[float] = Field(None, description="Time taken to process in seconds")


class ContentAnalysisRequest(BaseModel):
    title: str = Field(..., description="Blog post title")
    content: str = Field(..., description="Blog post content")
    provider: Optional[LLMProvider] = Field(None, description="LLM provider to use")
    include_improvements: bool = Field(True, description="Include improvement suggestions")
    include_seo_analysis: bool = Field(True, description="Include SEO analysis")


class ContentAnalysisResponse(BaseModel):
    quality_score: int = Field(..., ge=1, le=10, description="Content quality score (1-10)")
    target_audience: str = Field(..., description="Target audience description")
    structure_assessment: str = Field(..., description="Content structure assessment")
    seo_potential: str = Field(..., description="SEO potential assessment")
    engagement_potential: str = Field(..., description="Engagement potential assessment")
    improvements: List[str] = Field(default=[], description="Suggested improvements")
    recommended_category: Optional[str] = Field(None, description="Recommended category")
    recommended_tags: List[str] = Field(default=[], description="Recommended tags")
    sentiment: ContentSentiment = Field(..., description="Content sentiment")
    reading_time_minutes: int = Field(..., ge=1, description="Estimated reading time in minutes")
    key_takeaways: List[str] = Field(default=[], description="Key takeaways from the content")
    processing_time: Optional[float] = Field(None, description="Time taken to process in seconds")


class MetaDescriptionRequest(BaseModel):
    title: str = Field(..., description="Blog post title")
    content: str = Field(..., description="Blog post content or excerpt")
    max_length: Optional[int] = Field(160, ge=120, le=200, description="Maximum character length")
    provider: Optional[LLMProvider] = Field(None, description="LLM provider to use")


class MetaDescriptionResponse(BaseModel):
    meta_description: str = Field(..., description="Generated meta description")
    character_count: int = Field(..., description="Character count of the description")
    processing_time: Optional[float] = Field(None, description="Time taken to process in seconds")


class TitleImprovementRequest(BaseModel):
    current_title: str = Field(..., description="Current blog post title")
    content: str = Field(..., description="Blog post content or excerpt")
    target_length: Optional[int] = Field(60, ge=30, le=100, description="Target character length")
    num_suggestions: Optional[int] = Field(5, ge=1, le=10, description="Number of title suggestions")
    provider: Optional[LLMProvider] = Field(None, description="LLM provider to use")


class TitleImprovementResponse(BaseModel):
    suggested_titles: List[str] = Field(..., description="List of improved title suggestions")
    processing_time: Optional[float] = Field(None, description="Time taken to process in seconds")


class ExcerptGenerationRequest(BaseModel):
    title: str = Field(..., description="Blog post title")
    content: str = Field(..., description="Blog post content")
    max_length: Optional[int] = Field(200, ge=100, le=300, description="Maximum character length")
    provider: Optional[LLMProvider] = Field(None, description="LLM provider to use")


class ExcerptGenerationResponse(BaseModel):
    excerpt: str = Field(..., description="Generated excerpt")
    character_count: int = Field(..., description="Character count of the excerpt")
    processing_time: Optional[float] = Field(None, description="Time taken to process in seconds")


class ContentSimilarityRequest(BaseModel):
    title1: str = Field(..., description="First blog post title")
    content1: str = Field(..., description="First blog post content")
    title2: str = Field(..., description="Second blog post title")
    content2: str = Field(..., description="Second blog post content")
    provider: Optional[LLMProvider] = Field(None, description="LLM provider to use")


class ContentSimilarityResponse(BaseModel):
    topic_similarity: int = Field(..., ge=0, le=100, description="Topic similarity percentage")
    content_overlap: int = Field(..., ge=0, le=100, description="Content overlap percentage")
    audience_overlap: int = Field(..., ge=0, le=100, description="Target audience overlap percentage")
    overall_similarity: int = Field(..., ge=0, le=100, description="Overall similarity score")
    key_differences: List[str] = Field(default=[], description="Key differences between the posts")
    recommendation: str = Field(..., description="Duplicate/Similar/Related/Different")
    explanation: str = Field(..., description="Explanation of the similarity assessment")
    processing_time: Optional[float] = Field(None, description="Time taken to process in seconds")


class BatchCategorizationRequest(BaseModel):
    blog_posts: List[Dict[str, Any]] = Field(..., description="List of blog posts to categorize")
    existing_categories: Optional[List[str]] = Field(default=[], description="List of existing category names")
    provider: Optional[LLMProvider] = Field(None, description="LLM provider to use")
    max_concurrent: Optional[int] = Field(5, ge=1, le=20, description="Maximum concurrent processing")


class BatchCategorizationResponse(BaseModel):
    results: List[Dict[str, Any]] = Field(..., description="Categorization results for each post")
    total_processed: int = Field(..., description="Total number of posts processed")
    successful: int = Field(..., description="Number of successful categorizations")
    failed: int = Field(..., description="Number of failed categorizations")
    total_processing_time: float = Field(..., description="Total processing time in seconds")
    errors: List[str] = Field(default=[], description="List of errors encountered")


class AIServiceStats(BaseModel):
    total_requests: int = Field(..., description="Total number of AI requests made")
    successful_requests: int = Field(..., description="Number of successful requests")
    failed_requests: int = Field(..., description="Number of failed requests")
    average_response_time: float = Field(..., description="Average response time in seconds")
    most_used_provider: Optional[str] = Field(None, description="Most frequently used LLM provider")
    most_used_model: Optional[str] = Field(None, description="Most frequently used model")
    last_request_time: Optional[datetime] = Field(None, description="Timestamp of last request")
    total_tokens_used: Optional[int] = Field(None, description="Total tokens used (if tracked)")


class AIProviderHealth(BaseModel):
    provider: LLMProvider = Field(..., description="LLM provider name")
    is_available: bool = Field(..., description="Whether the provider is available")
    is_configured: bool = Field(..., description="Whether the provider is properly configured")
    last_successful_request: Optional[datetime] = Field(None, description="Last successful request timestamp")
    error_message: Optional[str] = Field(None, description="Latest error message if unavailable")


# External API Schemas
class ExternalContentItem(BaseModel):
    title: str = Field(..., description="Content title")
    description: Optional[str] = Field(None, description="Content description/extract")
    url: str = Field(..., description="Content URL")
    source: str = Field(..., description="Content source (wikipedia, github, news)")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class WikipediaResult(BaseModel):
    title: str = Field(..., description="Wikipedia page title")
    extract: str = Field(..., description="Page extract")
    url: str = Field(..., description="Wikipedia page URL")
    thumbnail: Optional[str] = Field(None, description="Thumbnail image URL")
    source: str = Field("wikipedia", description="Content source")


class NewsResult(BaseModel):
    title: str = Field(..., description="News article title")
    description: str = Field(..., description="Article description")
    url: str = Field(..., description="Article URL")
    published_at: str = Field(..., description="Publication date")
    source: str = Field(..., description="News source name")
    image_url: Optional[str] = Field(None, description="Article image URL")


class GitHubResult(BaseModel):
    name: str = Field(..., description="Repository full name")
    description: str = Field(..., description="Repository description")
    url: str = Field(..., description="Repository URL")
    stars: int = Field(..., description="Star count")
    language: str = Field(..., description="Primary programming language")
    topics: List[str] = Field(default_factory=list, description="Repository topics")
    source: str = Field("github", description="Content source")


class CategoryValidationRequest(BaseModel):
    category: str = Field(..., description="Category to validate")
    content: str = Field(..., description="Blog content for context")
    check_wikipedia: bool = Field(True, description="Check Wikipedia for relevance")
    check_github: bool = Field(True, description="Check GitHub for relevance")


class CategoryValidationResponse(BaseModel):
    category: str = Field(..., description="Validated category")
    relevance_score: float = Field(..., ge=0, le=1, description="Relevance score (0-1)")
    is_relevant: bool = Field(..., description="Whether category is relevant")
    wikipedia_results: int = Field(..., description="Number of Wikipedia results found")
    github_results: int = Field(..., description="Number of GitHub results found")
    reasoning: Optional[str] = Field(None, description="Validation reasoning")
    processing_time: Optional[float] = Field(None, description="Processing time in seconds")


class ContentEnrichmentRequest(BaseModel):
    title: str = Field(..., description="Blog post title")
    content: str = Field(..., description="Blog post content")
    include_wikipedia: bool = Field(True, description="Include Wikipedia data")
    include_news: bool = Field(False, description="Include news data")
    include_github: bool = Field(True, description="Include GitHub data")
    max_results_per_source: int = Field(3, ge=1, le=10, description="Max results per source")


class RelatedContent(BaseModel):
    wikipedia: List[WikipediaResult] = Field(default_factory=list)
    news: List[NewsResult] = Field(default_factory=list)
    github: List[GitHubResult] = Field(default_factory=list)


class ExternalLink(BaseModel):
    title: str = Field(..., description="Link title")
    url: str = Field(..., description="Link URL")
    source: str = Field(..., description="Link source")


class ContentEnrichmentResponse(BaseModel):
    enriched: bool = Field(..., description="Whether content was successfully enriched")
    title: str = Field(..., description="Original blog post title")
    related_content: RelatedContent = Field(..., description="Related content from external sources")
    suggested_keywords: List[str] = Field(default_factory=list, description="Keywords extracted from external content")
    external_links: List[ExternalLink] = Field(default_factory=list, description="Relevant external links")
    processing_time: Optional[float] = Field(None, description="Processing time in seconds")
    error: Optional[str] = Field(None, description="Error message if enrichment failed")


class ExternalAPISearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=200, description="Search query")
    source: str = Field(..., description="API source (wikipedia, github, news)")
    limit: int = Field(5, ge=1, le=20, description="Maximum results to return")


class ExternalAPISearchResponse(BaseModel):
    query: str = Field(..., description="Original search query")
    source: str = Field(..., description="API source used")
    results: List[ExternalContentItem] = Field(default_factory=list, description="Search results")
    total_results: int = Field(..., description="Total number of results found")
    processing_time: float = Field(..., description="Processing time in seconds")


class ExternalAPIHealthCheck(BaseModel):
    service: str = Field(..., description="External service name")
    is_available: bool = Field(..., description="Whether service is available")
    is_configured: bool = Field(..., description="Whether service is properly configured")
    response_time: Optional[float] = Field(None, description="Response time in seconds")
    last_check: datetime = Field(..., description="Last health check timestamp")
    error_message: Optional[str] = Field(None, description="Error message if unavailable")


class ExternalAPIStats(BaseModel):
    total_requests: int = Field(..., description="Total external API requests made")
    successful_requests: int = Field(..., description="Successful requests")
    failed_requests: int = Field(..., description="Failed requests")
    average_response_time: float = Field(..., description="Average response time in seconds")
    requests_by_source: Dict[str, int] = Field(default_factory=dict, description="Requests per API source")
    rate_limit_hits: int = Field(0, description="Number of rate limit hits")
    last_request_time: Optional[datetime] = Field(None, description="Last request timestamp")


class EnhancedCategorizationRequest(CategorizationRequest):
    """Extended categorization request with external validation"""
    validate_externally: bool = Field(False, description="Validate category using external sources")
    enrich_with_external_data: bool = Field(False, description="Enrich analysis with external data")


class EnhancedCategorizationResponse(CategorizationResponse):
    """Extended categorization response with external validation"""
    external_validation: Optional[CategoryValidationResponse] = Field(None, description="External validation results")
    enrichment_data: Optional[ContentEnrichmentResponse] = Field(None, description="External enrichment data")