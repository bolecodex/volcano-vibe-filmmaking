"""
API 路由模块
"""
from fastapi import APIRouter

from .projects import router as projects_router
from .workflow import router as workflow_router

# 创建主路由
api_router = APIRouter()

# 注册子路由
api_router.include_router(projects_router, prefix="/projects", tags=["项目管理"])
api_router.include_router(workflow_router, tags=["工作流"])

__all__ = ["api_router"]

