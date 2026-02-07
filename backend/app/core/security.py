"""
Encryption utilities for sensitive data (SSH passwords, private keys).

Uses Fernet symmetric encryption (AES-128-CBC + HMAC-SHA256).
Key is auto-generated on first run and persisted to .encryption_key file.
Can be overridden via ENCRYPTION_KEY environment variable.
"""
import os
import logging
from cryptography.fernet import Fernet, InvalidToken

log = logging.getLogger(__name__)

# 持久化数据目录 (与 config.py 一致: DATA_DIR env → backend/)
_DATA_DIR = os.environ.get("DATA_DIR", "") or os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)
_KEY_FILE = os.path.join(_DATA_DIR, ".encryption_key")
_fernet: Fernet | None = None


def _get_fernet() -> Fernet:
    """Get or initialize the Fernet instance (lazy singleton)."""
    global _fernet
    if _fernet is not None:
        return _fernet

    # Priority: env var > config setting > key file > auto-generate
    key = os.environ.get("ENCRYPTION_KEY")
    if not key:
        try:
            from app.core.config import settings
            key = settings.ENCRYPTION_KEY
        except Exception:
            pass

    if not key and os.path.isfile(_KEY_FILE):
        key = open(_KEY_FILE, "r", encoding="utf-8").read().strip()
        log.info("Loaded encryption key from %s", _KEY_FILE)

    if not key:
        key = Fernet.generate_key().decode()
        try:
            with open(_KEY_FILE, "w", encoding="utf-8") as f:
                f.write(key)
            # Best-effort restrictive permissions (ignored on Windows)
            try:
                os.chmod(_KEY_FILE, 0o600)
            except OSError:
                pass
            log.info("Generated new encryption key -> %s", _KEY_FILE)
        except OSError as e:
            log.warning("Could not persist encryption key: %s", e)

    _fernet = Fernet(key.encode() if isinstance(key, str) else key)
    return _fernet


def encrypt_value(plaintext: str) -> str:
    """Encrypt a plaintext string. Returns a url-safe base64 string."""
    if not plaintext:
        return plaintext
    token = _get_fernet().encrypt(plaintext.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_value(ciphertext: str) -> str:
    """
    Decrypt a ciphertext string back to plaintext.
    If the value is not a valid Fernet token (e.g. legacy plaintext),
    it is returned as-is for backward compatibility.
    """
    if not ciphertext:
        return ciphertext
    try:
        plaintext = _get_fernet().decrypt(ciphertext.encode("utf-8"))
        return plaintext.decode("utf-8")
    except (InvalidToken, Exception):
        # Not a valid Fernet token — treat as legacy plaintext
        return ciphertext


def is_encrypted(value: str) -> bool:
    """Check whether a value looks like a Fernet token."""
    if not value:
        return False
    try:
        _get_fernet().decrypt(value.encode("utf-8"))
        return True
    except (InvalidToken, Exception):
        return False
