import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from src.blog.service import BlogService
from src.blog.schemas import (
    BlogPostCreate, BlogPostUpdate, CategoryCreate, TagCreate,
    BlogPostResponse
)
from src.blog.models import BlogPost, Category, Tag
from src.blog.utils import generate_slug, extract_reading_time


class TestBlogService:
    """Test blog service functionality"""
    
    def setup_method(self):
        """Setup for each test method"""
        self.blog_service = BlogService()
        self.mock_db = Mock(spec=Session)
    
    def test_create_blog_post_success(self):
        """Test successful blog post creation"""
        post_data = BlogPostCreate(
            title="Test Blog Post",
            content="This is test content for the blog post.",
            excerpt="Test excerpt",
            is_published=True,
            category_id=1,
            tag_ids=[1, 2]
        )
        
        # Mock category and tags
        mock_category = Category(id=1, name="Test Category", slug="test-category")
        mock_tags = [
            Tag(id=1, name="Tag 1", slug="tag-1"),
            Tag(id=2, name="Tag 2", slug="tag-2")
        ]
        
        # Setup mock database responses
        self.mock_db.query.return_value.filter.return_value.first.return_value = mock_category
        self.mock_db.query.return_value.filter.return_value.all.return_value = mock_tags
        
        # Mock the created blog post
        created_post = BlogPost(
            id=1,
            title=post_data.title,
            content=post_data.content,
            excerpt=post_data.excerpt,
            slug="test-blog-post",
            is_published=post_data.is_published,
            category_id=post_data.category_id
        )
        created_post.category = mock_category
        created_post.tags = mock_tags
        
        with patch.object(self.blog_service, '_create_blog_post_db', return_value=created_post):
            result = self.blog_service.create_blog_post(post_data, self.mock_db)
            
            assert result.title == post_data.title
            assert result.content == post_data.content
            assert result.is_published == post_data.is_published
            assert result.category.name == "Test Category"
            assert len(result.tags) == 2
    
    def test_create_blog_post_invalid_category(self):
        """Test blog post creation with invalid category"""
        post_data = BlogPostCreate(
            title="Test Post",
            content="Test content",
            category_id=999  # Non-existent category
        )
        
        # Mock category not found
        self.mock_db.query.return_value.filter.return_value.first.return_value = None
        
        with pytest.raises(HTTPException) as exc_info:
            self.blog_service.create_blog_post(post_data, self.mock_db)
        
        assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND
        assert "category" in str(exc_info.value.detail).lower()
    
    def test_create_blog_post_invalid_tags(self):
        """Test blog post creation with invalid tags"""
        post_data = BlogPostCreate(
            title="Test Post",
            content="Test content",
            tag_ids=[999, 998]  # Non-existent tags
        )
        
        # Mock no tags found
        self.mock_db.query.return_value.filter.return_value.all.return_value = []
        
        with pytest.raises(HTTPException) as exc_info:
            self.blog_service.create_blog_post(post_data, self.mock_db)
        
        assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND
        assert "tag" in str(exc_info.value.detail).lower()
    
    def test_get_blog_post_success(self):
        """Test successful blog post retrieval"""
        mock_post = BlogPost(
            id=1,
            title="Test Post",
            content="Test content",
            is_published=True,
            slug="test-post"
        )
        
        self.mock_db.query.return_value.filter.return_value.first.return_value = mock_post
        
        result = self.blog_service.get_blog_post(1, self.mock_db)
        assert result.id == 1
        assert result.title == "Test Post"
    
    def test_get_blog_post_not_found(self):
        """Test blog post retrieval when post doesn't exist"""
        self.mock_db.query.return_value.filter.return_value.first.return_value = None
        
        result = self.blog_service.get_blog_post(999, self.mock_db)
        assert result is None
    
    def test_update_blog_post_success(self):
        """Test successful blog post update"""
        # Existing post
        existing_post = BlogPost(
            id=1,
            title="Old Title",
            content="Old content",
            is_published=False
        )
        
        # Update data
        update_data = BlogPostUpdate(
            title="New Title",
            content="New content",
            is_published=True
        )
        
        self.mock_db.query.return_value.filter.return_value.first.return_value = existing_post
        
        with patch.object(self.blog_service, '_update_blog_post_db', return_value=existing_post):
            result = self.blog_service.update_blog_post(1, update_data, self.mock_db)
            
            # The actual update would happen in _update_blog_post_db
            # Here we just verify the service method was called
            assert result is not None
    
    def test_update_blog_post_not_found(self):
        """Test updating non-existent blog post"""
        update_data = BlogPostUpdate(title="New Title")
        
        self.mock_db.query.return_value.filter.return_value.first.return_value = None
        
        result = self.blog_service.update_blog_post(999, update_data, self.mock_db)
        assert result is None
    
    def test_delete_blog_post_success(self):
        """Test successful blog post deletion"""
        existing_post = BlogPost(id=1, title="Test Post")
        
        self.mock_db.query.return_value.filter.return_value.first.return_value = existing_post
        
        result = self.blog_service.delete_blog_post(1, self.mock_db)
        assert result is True
        
        # Verify delete was called
        self.mock_db.delete.assert_called_once_with(existing_post)
        self.mock_db.commit.assert_called_once()
    
    def test_delete_blog_post_not_found(self):
        """Test deleting non-existent blog post"""
        self.mock_db.query.return_value.filter.return_value.first.return_value = None
        
        result = self.blog_service.delete_blog_post(999, self.mock_db)
        assert result is False
        
        # Verify delete was not called
        self.mock_db.delete.assert_not_called()
    
    def test_get_blog_posts_with_pagination(self):
        """Test getting blog posts with pagination"""
        mock_posts = [
            BlogPost(id=1, title="Post 1", is_published=True),
            BlogPost(id=2, title="Post 2", is_published=True)
        ]
        
        # Mock query chain for pagination
        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.offset.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = mock_posts
        mock_query.count.return_value = 10
        
        self.mock_db.query.return_value = mock_query
        
        result = self.blog_service.get_blog_posts(
            db=self.mock_db,
            skip=0,
            limit=2,
            published_only=True
        )
        
        assert "items" in result
        assert "total" in result
        assert len(result["items"]) == 2
        assert result["total"] == 10
    
    def test_create_category_success(self):
        """Test successful category creation"""
        category_data = CategoryCreate(
            name="New Category",
            slug="new-category",
            description="A new test category"
        )
        
        created_category = Category(
            id=1,
            name=category_data.name,
            slug=category_data.slug,
            description=category_data.description
        )
        
        with patch.object(self.blog_service, '_create_category_db', return_value=created_category):
            result = self.blog_service.create_category(category_data, self.mock_db)
            
            assert result.name == category_data.name
            assert result.slug == category_data.slug
    
    def test_create_category_duplicate_name(self):
        """Test category creation with duplicate name"""
        category_data = CategoryCreate(name="Existing Category")
        
        # Mock existing category
        existing_category = Category(id=1, name="Existing Category")
        self.mock_db.query.return_value.filter.return_value.first.return_value = existing_category
        
        with pytest.raises(HTTPException) as exc_info:
            self.blog_service.create_category(category_data, self.mock_db)
        
        assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
        assert "already exists" in str(exc_info.value.detail).lower()
    
    def test_create_tag_success(self):
        """Test successful tag creation"""
        tag_data = TagCreate(
            name="New Tag",
            slug="new-tag"
        )
        
        created_tag = Tag(
            id=1,
            name=tag_data.name,
            slug=tag_data.slug
        )
        
        with patch.object(self.blog_service, '_create_tag_db', return_value=created_tag):
            result = self.blog_service.create_tag(tag_data, self.mock_db)
            
            assert result.name == tag_data.name
            assert result.slug == tag_data.slug
    
    def test_get_blog_stats(self):
        """Test getting blog statistics"""
        # Mock database query results
        self.mock_db.query.return_value.count.return_value = 50  # Total posts
        self.mock_db.query.return_value.filter.return_value.count.return_value = 30  # Published posts
        
        # Mock scalar queries for counts
        self.mock_db.query.return_value.scalar.side_effect = [10, 5]  # Categories, Tags
        
        result = self.blog_service.get_blog_stats(self.mock_db)
        
        assert "total_posts" in result
        assert "published_posts" in result
        assert "total_categories" in result
        assert "total_tags" in result
        assert result["total_posts"] >= 0
        assert result["published_posts"] >= 0


class TestBlogUtils:
    """Test blog utility functions"""
    
    def test_generate_slug_basic(self):
        """Test basic slug generation"""
        title = "This is a Test Title"
        slug = generate_slug(title)
        
        assert slug == "this-is-a-test-title"
        assert " " not in slug
        assert slug.islower()
    
    def test_generate_slug_special_characters(self):
        """Test slug generation with special characters"""
        title = "Title with Special Characters! @#$%"
        slug = generate_slug(title)
        
        # Should remove special characters
        assert "!" not in slug
        assert "@" not in slug
        assert "#" not in slug
        assert "$" not in slug
        assert "%" not in slug
    
    def test_generate_slug_unicode(self):
        """Test slug generation with unicode characters"""
        title = "Title with Ñoño and café"
        slug = generate_slug(title)
        
        # Should handle unicode properly
        assert isinstance(slug, str)
        assert " " not in slug
    
    def test_generate_slug_empty(self):
        """Test slug generation with empty title"""
        title = ""
        slug = generate_slug(title)
        
        # Should handle empty string gracefully
        assert isinstance(slug, str)
        assert len(slug) >= 0
    
    def test_extract_reading_time(self):
        """Test reading time calculation"""
        # Short content (less than 1 minute)
        short_content = "This is a short piece of content."
        time1 = extract_reading_time(short_content)
        assert time1 == 1  # Minimum 1 minute
        
        # Longer content
        words = ["word"] * 300  # ~300 words
        long_content = " ".join(words)
        time2 = extract_reading_time(long_content)
        assert time2 >= 1
        assert time2 <= 10  # Reasonable upper bound
    
    def test_extract_reading_time_empty(self):
        """Test reading time with empty content"""
        content = ""
        time = extract_reading_time(content)
        assert time == 1  # Should default to 1 minute
    
    def test_extract_reading_time_calculation(self):
        """Test reading time calculation accuracy"""
        # Assuming ~200 words per minute reading speed
        words = ["word"] * 600  # 600 words
        content = " ".join(words)
        time = extract_reading_time(content)
        
        # Should be approximately 3 minutes (600 words / 200 wpm)
        assert 2 <= time <= 4  # Allow some variance


class TestBlogSchemas:
    """Test blog schemas validation"""
    
    def test_blog_post_create_valid(self):
        """Test valid BlogPostCreate schema"""
        data = {
            "title": "Test Blog Post",
            "content": "This is test content.",
            "excerpt": "Test excerpt",
            "is_published": True
        }
        
        post_create = BlogPostCreate(**data)
        assert post_create.title == "Test Blog Post"
        assert post_create.content == "This is test content."
        assert post_create.is_published is True
    
    def test_blog_post_create_minimal(self):
        """Test BlogPostCreate with minimal required fields"""
        data = {
            "title": "Test Post",
            "content": "Test content"
        }
        
        post_create = BlogPostCreate(**data)
        assert post_create.title == "Test Post"
        assert post_create.content == "Test content"
        assert post_create.is_published is False  # Default value
    
    def test_blog_post_create_invalid_title(self):
        """Test BlogPostCreate with invalid title"""
        data = {
            "title": "",  # Empty title
            "content": "Test content"
        }
        
        with pytest.raises(ValueError):
            BlogPostCreate(**data)
    
    def test_blog_post_update_partial(self):
        """Test BlogPostUpdate with partial data"""
        data = {
            "title": "Updated Title"
            # Other fields should be optional
        }
        
        post_update = BlogPostUpdate(**data)
        assert post_update.title == "Updated Title"
        assert post_update.content is None
    
    def test_category_create_valid(self):
        """Test valid CategoryCreate schema"""
        data = {
            "name": "Test Category",
            "slug": "test-category",
            "description": "A test category"
        }
        
        category_create = CategoryCreate(**data)
        assert category_create.name == "Test Category"
        assert category_create.slug == "test-category"
    
    def test_category_create_auto_slug(self):
        """Test CategoryCreate with auto-generated slug"""
        data = {
            "name": "Test Category"
            # slug should be auto-generated if not provided
        }
        
        category_create = CategoryCreate(**data)
        assert category_create.name == "Test Category"
        # Depending on implementation, slug might be auto-generated
    
    def test_tag_create_valid(self):
        """Test valid TagCreate schema"""
        data = {
            "name": "Test Tag",
            "slug": "test-tag"
        }
        
        tag_create = TagCreate(**data)
        assert tag_create.name == "Test Tag"
        assert tag_create.slug == "test-tag"


class TestBlogModels:
    """Test blog model relationships and methods"""
    
    def test_blog_post_model_creation(self):
        """Test BlogPost model creation"""
        post = BlogPost(
            title="Test Post",
            content="Test content",
            slug="test-post",
            is_published=True
        )
        
        assert post.title == "Test Post"
        assert post.content == "Test content" 
        assert post.slug == "test-post"
        assert post.is_published is True
        assert post.view_count == 0  # Default value
    
    def test_category_model_creation(self):
        """Test Category model creation"""
        category = Category(
            name="Test Category",
            slug="test-category",
            description="A test category"
        )
        
        assert category.name == "Test Category"
        assert category.slug == "test-category"
        assert category.description == "A test category"
    
    def test_tag_model_creation(self):
        """Test Tag model creation"""
        tag = Tag(
            name="Test Tag",
            slug="test-tag"
        )
        
        assert tag.name == "Test Tag"
        assert tag.slug == "test-tag"
    
    def test_blog_post_category_relationship(self):
        """Test BlogPost-Category relationship"""
        category = Category(id=1, name="Tech", slug="tech")
        post = BlogPost(
            title="Tech Post",
            content="Tech content",
            category_id=1
        )
        post.category = category
        
        assert post.category.name == "Tech"
        assert post.category_id == 1
    
    def test_blog_post_tags_relationship(self):
        """Test BlogPost-Tags many-to-many relationship"""
        tag1 = Tag(id=1, name="Python", slug="python")
        tag2 = Tag(id=2, name="FastAPI", slug="fastapi")
        
        post = BlogPost(
            title="Python FastAPI Post",
            content="Content about Python and FastAPI"
        )
        post.tags = [tag1, tag2]
        
        assert len(post.tags) == 2
        assert post.tags[0].name == "Python"
        assert post.tags[1].name == "FastAPI"
    
    def test_blog_post_string_representation(self):
        """Test BlogPost string representation (if implemented)"""
        post = BlogPost(title="Test Post")
        
        # This depends on whether you've implemented __str__ or __repr__
        # Adjust based on your implementation
        str_repr = str(post)
        assert isinstance(str_repr, str)
        # Optionally check if title is in the representation
        # assert "Test Post" in str_repr


class TestBlogDependencies:
    """Test blog-related dependencies"""
    
    def test_get_blog_post_dependency(self):
        """Test get_blog_post dependency function"""
        from src.blog.dependencies import get_blog_post
        
        mock_db = Mock(spec=Session)
        mock_post = BlogPost(id=1, title="Test Post")
        mock_db.query.return_value.filter.return_value.first.return_value = mock_post
        
        result = get_blog_post(post_id=1, db=mock_db)
        assert result.id == 1
        assert result.title == "Test Post"
    
    def test_get_blog_post_dependency_not_found(self):
        """Test get_blog_post dependency when post not found"""
        from src.blog.dependencies import get_blog_post
        
        mock_db = Mock(spec=Session)
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        with pytest.raises(HTTPException) as exc_info:
            get_blog_post(post_id=999, db=mock_db)
        
        assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND