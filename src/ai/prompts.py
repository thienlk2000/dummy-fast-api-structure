"""AI prompts for blog categorization and topic analysis"""

# Category prediction prompt
CATEGORY_PREDICTION_PROMPT = """
Analyze the following blog post content and suggest the most appropriate category.

Available categories:
{categories}

Blog Post Title: {title}

Blog Post Content:
{content}

Please respond with ONLY the category name that best fits this content. Consider the following:
1. The main topic and theme of the post
2. The technical depth and target audience
3. The primary focus and purpose of the content

If none of the existing categories fit well, suggest a new category name.

Response format: Just the category name (no explanation needed).
"""

# Topic extraction prompt
TOPIC_EXTRACTION_PROMPT = """
Analyze the following blog post and extract the main topics, themes, and keywords.

Blog Post Title: {title}

Blog Post Content:
{content}

Please provide:
1. Primary Topic: The main subject of the post
2. Secondary Topics: 2-3 supporting themes
3. Keywords: 5-8 relevant keywords/phrases
4. Technical Level: Beginner/Intermediate/Advanced
5. Content Type: Tutorial/Opinion/News/Review/Analysis

Provide your response in JSON format:
{{
  "primary_topic": "main topic",
  "secondary_topics": ["topic1", "topic2", "topic3"],
  "keywords": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5"],
  "technical_level": "level",
  "content_type": "type",
  "summary": "brief summary in 1-2 sentences"
}}
"""

# Category creation prompt
CATEGORY_CREATION_PROMPT = """
Based on the following blog post content, suggest a new category name and description.

Blog Post Title: {title}

Blog Post Content:
{content}

Existing Categories: {existing_categories}

The post doesn't fit well into existing categories. Please suggest:
1. A new category name (2-3 words, descriptive)
2. A brief description (1-2 sentences) explaining what this category covers
3. A URL-friendly slug for the category

Provide your response in JSON format:
{{
  "name": "Category Name",
  "slug": "category-slug",
  "description": "Category description explaining what content belongs here."
}}
"""

# Tag suggestion prompt
TAG_SUGGESTION_PROMPT = """
Analyze the following blog post and suggest relevant tags.

Blog Post Title: {title}

Blog Post Content:
{content}

Existing Tags: {existing_tags}

Please suggest 5-10 relevant tags for this post. Consider:
1. Technologies, frameworks, or tools mentioned
2. Programming languages or concepts
3. Industry terms or methodologies
4. Target audience or skill level
5. Content format or purpose

Prefer existing tags when they fit, but suggest new ones when needed.

Provide your response as a JSON array of tag objects:
[
  {{"name": "Tag Name", "slug": "tag-slug", "existing": true/false}},
  {{"name": "Another Tag", "slug": "another-tag", "existing": false}}
]
"""

# Content analysis prompt
CONTENT_ANALYSIS_PROMPT = """
Perform a comprehensive analysis of the following blog post content.

Blog Post Title: {title}

Blog Post Content:
{content}

Provide a detailed analysis including:

1. Content Quality Assessment (1-10 scale)
2. Target Audience (Beginner/Intermediate/Advanced developers, General audience, etc.)
3. Content Structure (Well-organized/Needs improvement)
4. SEO Potential (High/Medium/Low)
5. Engagement Potential (High/Medium/Low)
6. Suggested improvements (if any)
7. Recommended category and tags
8. Content sentiment (Positive/Neutral/Negative)
9. Estimated reading time
10. Key takeaways (3-5 points)

Provide your response in JSON format:
{{
  "quality_score": 8,
  "target_audience": "Intermediate developers",
  "structure_assessment": "Well-organized",
  "seo_potential": "High",
  "engagement_potential": "Medium",
  "improvements": ["suggestion1", "suggestion2"],
  "recommended_category": "Web Development",
  "recommended_tags": ["javascript", "api", "tutorial"],
  "sentiment": "Positive",
  "reading_time_minutes": 5,
  "key_takeaways": ["takeaway1", "takeaway2", "takeaway3"]
}}
"""

# Meta description generation prompt
META_DESCRIPTION_PROMPT = """
Generate an SEO-optimized meta description for the following blog post.

Blog Post Title: {title}

Blog Post Content (excerpt):
{content}

Requirements:
1. Length: 150-160 characters maximum
2. Include primary keywords naturally
3. Make it compelling and click-worthy
4. Accurately describe the content
5. Include a call-to-action if appropriate

Provide only the meta description text (no additional formatting or explanation).
"""

# Title improvement prompt
TITLE_IMPROVEMENT_PROMPT = """
Suggest improved titles for the following blog post.

Current Title: {title}

Blog Post Content (excerpt):
{content}

Suggest 5 alternative titles that are:
1. More engaging and click-worthy
2. SEO-optimized with relevant keywords
3. Clear about the content's value
4. Appropriate length (50-60 characters)
5. Compelling for the target audience

Provide your response as a JSON array:
["Alternative Title 1", "Alternative Title 2", "Alternative Title 3", "Alternative Title 4", "Alternative Title 5"]
"""

# Excerpt generation prompt
EXCERPT_GENERATION_PROMPT = """
Generate a compelling excerpt for the following blog post.

Blog Post Title: {title}

Blog Post Content:
{content}

Create an excerpt that:
1. Is 150-200 characters long
2. Summarizes the key value proposition
3. Entices readers to read the full post
4. Includes relevant keywords naturally
5. Maintains the tone of the original content

Provide only the excerpt text (no additional formatting or explanation).
"""

# Content similarity prompt
CONTENT_SIMILARITY_PROMPT = """
Analyze the similarity between these two blog posts.

Post 1 Title: {title1}
Post 1 Content: {content1}

Post 2 Title: {title2}
Post 2 Content: {content2}

Analyze:
1. Topic similarity (0-100%)
2. Content overlap (0-100%)
3. Target audience overlap (0-100%)
4. Overall similarity score (0-100%)
5. Key differences
6. Recommendation (Duplicate/Similar/Related/Different)

Provide your response in JSON format:
{{
  "topic_similarity": 85,
  "content_overlap": 30,
  "audience_overlap": 90,
  "overall_similarity": 68,
  "key_differences": ["difference1", "difference2"],
  "recommendation": "Similar",
  "explanation": "Brief explanation of the similarity assessment"
}}
"""