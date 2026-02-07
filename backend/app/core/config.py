"""
Application Configuration
"""
from pydantic_settings import BaseSettings
from typing import Optional
import os
import secrets


# ── 持久化数据目录 (Docker: /data, 本地开发: backend/) ──
_DATA_DIR = os.environ.get("DATA_DIR", "") or os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)
os.makedirs(_DATA_DIR, exist_ok=True)

# ── JWT 密钥自动管理 ──
_JWT_SECRET_FILE = os.path.join(_DATA_DIR, ".jwt_secret")


def _auto_jwt_secret() -> str:
    """Read or auto-generate a persistent JWT secret key.

    Priority: env var (pydantic-settings handles) > .jwt_secret file > auto-generate.
    If the user sets JWT_SECRET_KEY via env var / .env, pydantic-settings
    will use that value and this default is ignored.
    """
    # Try reading from persistent file
    if os.path.exists(_JWT_SECRET_FILE):
        try:
            with open(_JWT_SECRET_FILE, "r") as f:
                key = f.read().strip()
                if key:
                    return key
        except Exception:
            pass

    # Auto-generate and persist
    key = secrets.token_urlsafe(32)
    try:
        with open(_JWT_SECRET_FILE, "w") as f:
            f.write(key)
        try:
            os.chmod(_JWT_SECRET_FILE, 0o600)
        except OSError:
            pass  # Windows doesn't support Unix permissions
        print("[Security] JWT secret key auto-generated → .jwt_secret")
    except Exception as e:
        print(f"[Security] Warning: could not persist JWT secret: {e}")

    return key


class Settings(BaseSettings):
    """Application settings"""
    
    # Application
    APP_NAME: str = "Hadoop Cluster Deployer"
    DEBUG: bool = False  # True 会打印所有 SQL，严重拖慢性能
    
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./deployer.db"
    
    # SSH defaults
    SSH_TIMEOUT: int = 30
    SSH_PORT: int = 22
    
    # File paths
    UPLOAD_DIR: str = "./uploads"
    PLUGIN_DIR: str = "./app/plugins"
    
    # Security
    ENCRYPTION_KEY: Optional[str] = None  # Fernet key; auto-generated if not set
    
    # JWT Authentication
    JWT_SECRET_KEY: str = _auto_jwt_secret()
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24  # Token 过期时间（小时）
    
    # Task settings
    MAX_CONCURRENT_TASKS: int = 5
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

# ── 安全检查: 拒绝已知危险的默认密钥 ──
_DANGEROUS_SECRETS = {"cluster-deployer-jwt-secret-change-me", "secret", "changeme", ""}
if settings.JWT_SECRET_KEY in _DANGEROUS_SECRETS:
    _safe = _auto_jwt_secret()
    if _safe not in _DANGEROUS_SECRETS:
        object.__setattr__(settings, "JWT_SECRET_KEY", _safe)
        print("[Security] ⚠ Replaced insecure JWT secret with auto-generated key")

# Ensure directories exist
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
