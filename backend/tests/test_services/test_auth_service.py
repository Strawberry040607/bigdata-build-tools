"""
Tests for authentication service
- Password hashing (bcrypt)
- JWT token creation / validation
"""
import pytest
from app.services.auth_service import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)


class TestPasswordHashing:
    """Test bcrypt password hashing and verification"""

    def test_hash_returns_bcrypt_hash(self):
        """Test that hash_password returns a bcrypt hash string"""
        hashed = hash_password("test_password")

        assert hashed is not None
        assert hashed != "test_password"
        assert hashed.startswith("$2b$")

    def test_verify_correct_password(self):
        """Test that correct password verifies successfully"""
        hashed = hash_password("my_secure_password")

        assert verify_password("my_secure_password", hashed) is True

    def test_verify_wrong_password(self):
        """Test that wrong password fails verification"""
        hashed = hash_password("correct_password")

        assert verify_password("wrong_password", hashed) is False

    def test_different_hashes_for_same_password(self):
        """Test that hashing the same password produces different hashes (random salt)"""
        hash1 = hash_password("same_password")
        hash2 = hash_password("same_password")

        assert hash1 != hash2  # bcrypt uses random salts

    def test_both_salted_hashes_verify(self):
        """Test that different hashes of the same password both verify"""
        password = "test_password_123"
        hash1 = hash_password(password)
        hash2 = hash_password(password)

        assert verify_password(password, hash1) is True
        assert verify_password(password, hash2) is True

    def test_empty_password(self):
        """Test that empty password can still be hashed and verified"""
        hashed = hash_password("")

        assert verify_password("", hashed) is True
        assert verify_password("not_empty", hashed) is False


class TestJWTTokens:
    """Test JWT token creation and validation"""

    def test_create_token_returns_string(self):
        """Test that create_access_token returns a non-empty string"""
        token = create_access_token(user_id=1, username="admin")

        assert isinstance(token, str)
        assert len(token) > 0

    def test_decode_valid_token(self):
        """Test that a valid token decodes to correct payload"""
        token = create_access_token(user_id=42, username="testuser")
        payload = decode_access_token(token)

        assert payload is not None
        assert payload["sub"] == "42"
        assert payload["username"] == "testuser"

    def test_decode_invalid_token(self):
        """Test that an invalid token returns None"""
        payload = decode_access_token("invalid.token.here")

        assert payload is None

    def test_decode_empty_token(self):
        """Test that an empty token returns None"""
        payload = decode_access_token("")

        assert payload is None

    def test_token_contains_expiry(self):
        """Test that token payload includes expiration claim"""
        token = create_access_token(user_id=1, username="admin")
        payload = decode_access_token(token)

        assert "exp" in payload

    def test_token_contains_user_info(self):
        """Test that token payload includes user identity claims"""
        token = create_access_token(user_id=99, username="deploy_admin")
        payload = decode_access_token(token)

        assert payload["sub"] == "99"
        assert payload["username"] == "deploy_admin"

    def test_different_users_get_different_tokens(self):
        """Test that different users get different tokens"""
        token1 = create_access_token(user_id=1, username="user1")
        token2 = create_access_token(user_id=2, username="user2")

        assert token1 != token2

    def test_tampered_token_rejected(self):
        """Test that a tampered token is rejected"""
        token = create_access_token(user_id=1, username="admin")
        # Flip a character in the token
        tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
        payload = decode_access_token(tampered)

        assert payload is None
