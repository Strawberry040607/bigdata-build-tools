"""
Database Configuration
"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text
from app.core.config import settings


# Create async engine
# SQLite 需要开启 WAL 模式，避免读写互锁
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    connect_args={"check_same_thread": False},
)

# Create async session factory
async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Alias for use in WebSocket handlers
async_session_factory = async_session


class Base(DeclarativeBase):
    """Base class for all models"""
    pass


async def create_tables():
    """Create all database tables"""
    async with engine.begin() as conn:
        # 启用 WAL 模式: 允许读写并发，避免 Agent 心跳写入阻塞前端读取
        await conn.execute(text("PRAGMA journal_mode=WAL"))
        await conn.execute(text("PRAGMA busy_timeout=5000"))
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncSession:
    """Get database session"""
    async with async_session() as session:
        yield session
