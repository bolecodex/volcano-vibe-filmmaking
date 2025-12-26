"""
API 路由模块
"""
from fastapi import APIRouter

from .projects import router as projects_router

# 创建主路由
api_router = APIRouter()

# 注册子路由
api_router.include_router(projects_router, prefix="/projects", tags=["项目管理"])

__all__ = ["api_router"]
