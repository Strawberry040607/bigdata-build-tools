"""
Tests for application configuration security
确保 JWT 密钥不是危险的默认值
"""
import pytest
from app.core.config import settings


class TestJWTSecretKey:
    """Test JWT secret key security"""

    def test_jwt_secret_not_dangerous_default(self):
        """Test that JWT secret is not a known dangerous default value"""
        dangerous = {
            "cluster-deployer-jwt-secret-change-me",
            "secret",
            "changeme",
            "",
        }
        assert settings.JWT_SECRET_KEY not in dangerous, \
            "JWT secret key must not be a known default value!"

    def test_jwt_secret_minimum_length(self):
        """Test that JWT secret has minimum length for security (≥16 chars)"""
        assert len(settings.JWT_SECRET_KEY) >= 16, \
            f"JWT secret too short ({len(settings.JWT_SECRET_KEY)} chars), need ≥16"

    def test_jwt_algorithm_is_hs256(self):
        """Test default JWT algorithm is HS256"""
        assert settings.JWT_ALGORITHM == "HS256"

    def test_jwt_expire_hours_reasonable(self):
        """Test token expiration is between 1 hour and 1 week"""
        assert 1 <= settings.JWT_EXPIRE_HOURS <= 168

    def test_database_url_configured(self):
        """Test database URL is configured"""
        assert settings.DATABASE_URL
        assert "sqlite" in settings.DATABASE_URL

    def test_ssh_timeout_positive(self):
        """Test SSH timeout is a positive number"""
        assert settings.SSH_TIMEOUT > 0

    def test_max_concurrent_tasks_positive(self):
        """Test max concurrent tasks is positive"""
        assert settings.MAX_CONCURRENT_TASKS > 0
