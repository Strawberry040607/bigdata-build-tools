"""
Authentication Schemas
"""
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """登录请求"""
    username: str = Field(..., min_length=2, max_length=50)
    password: str = Field(..., min_length=4, max_length=128)


class SetupRequest(BaseModel):
    """首次初始化 - 创建管理员账户"""
    username: str = Field(..., min_length=2, max_length=50)
    password: str = Field(..., min_length=6, max_length=128)


class UserResponse(BaseModel):
    """用户信息响应"""
    id: int
    username: str
    is_admin: int

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    """登录成功响应"""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class AuthStatusResponse(BaseModel):
    """系统初始化状态"""
    initialized: bool  # 是否已创建管理员
