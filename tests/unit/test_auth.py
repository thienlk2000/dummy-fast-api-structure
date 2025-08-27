import pytest
from unittest.mock import patch, Mock
from datetime import datetime, timedelta
from jose import jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from src.auth.utils import (
    verify_password, get_password_hash, create_access_token, 
    verify_token, get_current_user
)
from src.auth.service import AuthService
from src.auth.schemas import UserCreate, UserLogin, Token
from src.users.models import User
from src.core.config import settings


class TestAuthUtils:
    """Test authentication utility functions"""
    
    def test_password_hashing(self):
        """Test password hashing and verification"""
        password = "testpassword123"
        
        # Test hashing
        hashed = get_password_hash(password)
        assert hashed != password
        assert len(hashed) > 20  # Bcrypt hashes are long
        
        # Test verification
        assert verify_password(password, hashed) is True
        assert verify_password("wrongpassword", hashed) is False
    
    def test_password_hash_uniqueness(self):
        """Test that same password generates different hashes"""
        password = "testpassword123"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)
        
        # Hashes should be different due to salt
        assert hash1 != hash2
        
        # But both should verify correctly
        assert verify_password(password, hash1) is True
        assert verify_password(password, hash2) is True
    
    def test_create_access_token(self):
        """Test JWT token creation"""
        data = {"sub": "testuser"}
        token = create_access_token(data=data)
        
        assert isinstance(token, str)
        assert len(token) > 20
        
        # Token should be decodable
        decoded = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        assert decoded["sub"] == "testuser"
        assert "exp" in decoded
    
    def test_create_access_token_with_expiry(self):
        """Test JWT token creation with custom expiry"""
        data = {"sub": "testuser"}
        expires_delta = timedelta(minutes=30)
        token = create_access_token(data=data, expires_delta=expires_delta)
        
        decoded = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        
        # Check expiry time is set correctly
        exp_timestamp = decoded["exp"]
        exp_datetime = datetime.fromtimestamp(exp_timestamp)
        expected_exp = datetime.utcnow() + expires_delta
        
        # Allow 1 minute tolerance
        assert abs((exp_datetime - expected_exp).total_seconds()) < 60
    
    def test_verify_token_valid(self):
        """Test token verification with valid token"""
        data = {"sub": "testuser"}
        token = create_access_token(data=data)
        
        payload = verify_token(token)
        assert payload["sub"] == "testuser"
    
    def test_verify_token_invalid(self):
        """Test token verification with invalid token"""
        invalid_token = "invalid.jwt.token"
        
        with pytest.raises(HTTPException) as exc_info:
            verify_token(invalid_token)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_verify_token_expired(self):
        """Test token verification with expired token"""
        data = {"sub": "testuser"}
        expires_delta = timedelta(seconds=-1)  # Already expired
        token = create_access_token(data=data, expires_delta=expires_delta)
        
        with pytest.raises(HTTPException) as exc_info:
            verify_token(token)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    
    @pytest.mark.asyncio
    async def test_get_current_user_success(self):
        """Test getting current user from valid token"""
        # Mock user
        mock_user = User(id=1, username="testuser", email="test@example.com")
        
        # Mock database session
        mock_db = Mock(spec=Session)
        mock_db.query.return_value.filter.return_value.first.return_value = mock_user
        
        # Create valid token
        data = {"sub": "testuser"}
        token = create_access_token(data=data)
        
        user = await get_current_user(token=token, db=mock_db)
        assert user.username == "testuser"
        assert user.email == "test@example.com"
    
    @pytest.mark.asyncio
    async def test_get_current_user_not_found(self):
        """Test getting current user when user doesn't exist"""
        # Mock database session - return None (user not found)
        mock_db = Mock(spec=Session)
        mock_db.query.return_value.filter.return_value.first.return_value = None
        
        # Create valid token
        data = {"sub": "nonexistentuser"}
        token = create_access_token(data=data)
        
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(token=token, db=mock_db)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED


class TestAuthService:
    """Test authentication service"""
    
    def setup_method(self):
        """Setup for each test method"""
        self.auth_service = AuthService()
        self.mock_db = Mock(spec=Session)
    
    def test_register_user_success(self):
        """Test successful user registration"""
        user_data = UserCreate(
            username="newuser",
            email="newuser@example.com",
            password="password123",
            full_name="New User"
        )
        
        # Mock that user doesn't exist
        self.mock_db.query.return_value.filter.return_value.first.return_value = None
        
        # Mock user creation
        created_user = User(
            id=1,
            username=user_data.username,
            email=user_data.email,
            full_name=user_data.full_name
        )
        
        with patch.object(self.auth_service, '_create_user', return_value=created_user):
            result = self.auth_service.register_user(user_data, self.mock_db)
            
            assert result.username == user_data.username
            assert result.email == user_data.email
    
    def test_register_user_duplicate_username(self):
        """Test registration with duplicate username"""
        user_data = UserCreate(
            username="existinguser",
            email="new@example.com",
            password="password123"
        )
        
        # Mock that user already exists
        existing_user = User(id=1, username="existinguser", email="existing@example.com")
        self.mock_db.query.return_value.filter.return_value.first.return_value = existing_user
        
        with pytest.raises(HTTPException) as exc_info:
            self.auth_service.register_user(user_data, self.mock_db)
        
        assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
        assert "username" in str(exc_info.value.detail).lower()
    
    def test_register_user_duplicate_email(self):
        """Test registration with duplicate email"""
        user_data = UserCreate(
            username="newuser",
            email="existing@example.com",
            password="password123"
        )
        
        # Mock database queries
        def mock_query_filter_first(*args):
            # First call checks username (returns None)
            # Second call checks email (returns existing user)
            mock_query_filter_first.call_count += 1
            if mock_query_filter_first.call_count == 1:
                return None
            else:
                return User(id=1, username="other", email="existing@example.com")
        
        mock_query_filter_first.call_count = 0
        self.mock_db.query.return_value.filter.return_value.first.side_effect = mock_query_filter_first
        
        with pytest.raises(HTTPException) as exc_info:
            self.auth_service.register_user(user_data, self.mock_db)
        
        assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
        assert "email" in str(exc_info.value.detail).lower()
    
    def test_authenticate_user_success(self):
        """Test successful user authentication"""
        login_data = UserLogin(username="testuser", password="password123")
        
        # Mock user with hashed password
        hashed_password = get_password_hash("password123")
        mock_user = User(
            id=1,
            username="testuser",
            email="test@example.com",
            hashed_password=hashed_password,
            is_active=True
        )
        
        self.mock_db.query.return_value.filter.return_value.first.return_value = mock_user
        
        result = self.auth_service.authenticate_user(login_data, self.mock_db)
        assert result.username == "testuser"
    
    def test_authenticate_user_not_found(self):
        """Test authentication with non-existent user"""
        login_data = UserLogin(username="nonexistent", password="password123")
        
        # Mock that user doesn't exist
        self.mock_db.query.return_value.filter.return_value.first.return_value = None
        
        with pytest.raises(HTTPException) as exc_info:
            self.auth_service.authenticate_user(login_data, self.mock_db)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_authenticate_user_wrong_password(self):
        """Test authentication with wrong password"""
        login_data = UserLogin(username="testuser", password="wrongpassword")
        
        # Mock user with different password
        hashed_password = get_password_hash("correctpassword")
        mock_user = User(
            id=1,
            username="testuser",
            email="test@example.com",
            hashed_password=hashed_password,
            is_active=True
        )
        
        self.mock_db.query.return_value.filter.return_value.first.return_value = mock_user
        
        with pytest.raises(HTTPException) as exc_info:
            self.auth_service.authenticate_user(login_data, self.mock_db)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_authenticate_user_inactive(self):
        """Test authentication with inactive user"""
        login_data = UserLogin(username="testuser", password="password123")
        
        # Mock inactive user
        hashed_password = get_password_hash("password123")
        mock_user = User(
            id=1,
            username="testuser",
            email="test@example.com",
            hashed_password=hashed_password,
            is_active=False
        )
        
        self.mock_db.query.return_value.filter.return_value.first.return_value = mock_user
        
        with pytest.raises(HTTPException) as exc_info:
            self.auth_service.authenticate_user(login_data, self.mock_db)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert "inactive" in str(exc_info.value.detail).lower()
    
    def test_create_access_token_for_user(self):
        """Test creating access token for user"""
        mock_user = User(id=1, username="testuser", email="test@example.com")
        
        token_data = self.auth_service.create_access_token_for_user(mock_user)
        
        assert isinstance(token_data, Token)
        assert token_data.access_token is not None
        assert token_data.token_type == "bearer"
        
        # Verify token contains correct data
        payload = verify_token(token_data.access_token)
        assert payload["sub"] == "testuser"


class TestAuthSchemas:
    """Test authentication schemas validation"""
    
    def test_user_create_valid(self):
        """Test valid UserCreate schema"""
        data = {
            "username": "testuser",
            "email": "test@example.com",
            "password": "password123",
            "full_name": "Test User"
        }
        
        user_create = UserCreate(**data)
        assert user_create.username == "testuser"
        assert user_create.email == "test@example.com"
        assert user_create.password == "password123"
        assert user_create.full_name == "Test User"
    
    def test_user_create_invalid_email(self):
        """Test UserCreate with invalid email"""
        data = {
            "username": "testuser",
            "email": "invalid-email",
            "password": "password123"
        }
        
        with pytest.raises(ValueError):
            UserCreate(**data)
    
    def test_user_create_short_password(self):
        """Test UserCreate with short password"""
        data = {
            "username": "testuser", 
            "email": "test@example.com",
            "password": "123"  # Too short
        }
        
        # This depends on your password validation rules
        # Adjust based on your schema implementation
        user_create = UserCreate(**data)
        assert len(user_create.password) >= 3
    
    def test_user_login_valid(self):
        """Test valid UserLogin schema"""
        data = {
            "username": "testuser",
            "password": "password123"
        }
        
        user_login = UserLogin(**data)
        assert user_login.username == "testuser"
        assert user_login.password == "password123"
    
    def test_token_schema(self):
        """Test Token schema"""
        data = {
            "access_token": "sample.jwt.token",
            "token_type": "bearer"
        }
        
        token = Token(**data)
        assert token.access_token == "sample.jwt.token"
        assert token.token_type == "bearer"


class TestAuthDependencies:
    """Test authentication dependencies"""
    
    @pytest.mark.asyncio
    async def test_get_current_user_dependency(self):
        """Test get_current_user dependency function"""
        from src.auth.dependencies import get_current_user
        
        mock_user = User(id=1, username="testuser", email="test@example.com")
        mock_db = Mock(spec=Session)
        mock_db.query.return_value.filter.return_value.first.return_value = mock_user
        
        # Create valid token
        data = {"sub": "testuser"}
        token = create_access_token(data=data)
        
        # Test the dependency
        user = await get_current_user(token=token, db=mock_db)
        assert user.username == "testuser"


class TestPasswordSecurity:
    """Test password security features"""
    
    def test_bcrypt_context(self):
        """Test that bcrypt is properly configured"""
        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
        password = "testpassword"
        
        hashed = pwd_context.hash(password)
        assert pwd_context.verify(password, hashed)
        assert not pwd_context.verify("wrongpassword", hashed)
    
    def test_password_strength_requirements(self):
        """Test password strength (if implemented)"""
        # This test would be based on your password requirements
        weak_passwords = ["123", "password", "abc"]
        strong_passwords = ["Password123!", "MyStr0ngP@ss", "C0mpl3x!P@ssw0rd"]
        
        # If you have password strength validation, test it here
        # For now, just ensure we can hash any reasonable password
        for password in strong_passwords:
            hashed = get_password_hash(password)
            assert verify_password(password, hashed)
    
    def test_timing_attack_resistance(self):
        """Test that password verification is resistant to timing attacks"""
        import time
        
        password = "testpassword123"
        hashed = get_password_hash(password)
        
        # Test correct password
        start = time.time()
        result1 = verify_password(password, hashed)
        time1 = time.time() - start
        
        # Test incorrect password
        start = time.time()
        result2 = verify_password("wrongpassword", hashed)
        time2 = time.time() - start
        
        assert result1 is True
        assert result2 is False
        
        # Time difference should be minimal (bcrypt should be constant-time)
        # This is a rough test - in practice, timing attacks are more sophisticated
        time_diff = abs(time1 - time2)
        assert time_diff < 0.01  # Less than 10ms difference