"""
Authentication API
- POST /login      — 用户登录，返回 JWT (限速保护)
- POST /setup      — 首次初始化，创建管理员（仅限未初始化时）
- GET  /status     — 查询系统是否已初始化
- GET  /me         — 获取当前登录用户信息
"""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.auth import get_current_user
from app.core.rate_limit import login_limiter
from app.models.models import User
from app.schemas.auth import (
    LoginRequest, SetupRequest,
    TokenResponse, UserResponse, AuthStatusResponse,
)
from app.services import auth_service

router = APIRouter()


@router.get("/status", response_model=AuthStatusResponse)
async def auth_status(session: AsyncSession = Depends(get_session)):
    """查询系统是否已初始化（是否存在管理员账户）"""
    initialized = await auth_service.is_initialized(session)
    return AuthStatusResponse(initialized=initialized)


@router.post("/setup", response_model=TokenResponse)
async def setup_admin(
    req: SetupRequest,
    session: AsyncSession = Depends(get_session),
):
    """首次启动 - 创建管理员账户（系统已初始化后此接口关闭）"""
    try:
        user = await auth_service.create_admin(session, req.username, req.password)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    token = auth_service.create_access_token(user.id, user.username)
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    req: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """用户登录 (每 IP 每分钟最多 5 次)"""
    # 限速: 防止暴力破解
    login_limiter.check(request.client.host)

    user = await auth_service.authenticate(session, req.username, req.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )

    token = auth_service.create_access_token(user.id, user.username)
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user)):
    """获取当前登录用户信息（验证 token 有效性）"""
    return UserResponse.model_validate(user)
