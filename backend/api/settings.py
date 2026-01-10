# -*- coding: utf-8 -*-
"""
系统配置 API

提供系统配置的查询和修改接口，供前端设置页面使用。
"""

from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.services.settings_service import (
    get_all_settings,
    get_settings_grouped,
    get_setting,
    update_setting,
    update_settings_batch,
    # 便捷函数
    get_api_key,
    get_api_base_url,
    get_llm_model,
    get_llm_available_models,
)

router = APIRouter(prefix="/settings", tags=["系统配置"])


# ============================================================================
#                              请求/响应模型
# ============================================================================

class SettingItem(BaseModel):
    """单个配置项"""
    id: int
    key: str
    value: Any
    value_type: str
    category: str
    label: Optional[str] = None
    description: Optional[str] = None
    is_secret: bool = False
    is_editable: bool = True
    sort_order: int = 0
    updated_at: Optional[str] = None


class SettingsListResponse(BaseModel):
    """配置列表响应"""
    success: bool = True
    data: List[SettingItem]
    total: int


class SettingsGroupedResponse(BaseModel):
    """分组配置响应"""
    success: bool = True
    data: Dict[str, List[SettingItem]]


class SettingUpdateRequest(BaseModel):
    """更新配置请求"""
    value: Any = Field(..., description="配置值")


class SettingsBatchUpdateRequest(BaseModel):
    """批量更新配置请求"""
    settings: Dict[str, Any] = Field(..., description="配置字典 {key: value}")


class SettingUpdateResponse(BaseModel):
    """更新配置响应"""
    success: bool
    message: str


class SettingsBatchUpdateResponse(BaseModel):
    """批量更新响应"""
    success: bool
    message: str
    results: Dict[str, bool]


class CurrentSettingsResponse(BaseModel):
    """当前生效配置响应"""
    success: bool = True
    data: Dict[str, Any]


# ============================================================================
#                              API 端点
# ============================================================================

@router.get("", response_model=SettingsListResponse)
async def list_settings():
    """
    获取所有系统配置
    
    返回所有配置项的列表，敏感信息会被隐藏部分字符。
    """
    settings = get_all_settings(hide_secrets=True)
    return SettingsListResponse(
        success=True,
        data=settings,
        total=len(settings)
    )


@router.get("/grouped", response_model=SettingsGroupedResponse)
async def list_settings_grouped():
    """
    获取分组配置
    
    按分类返回配置，适合用于设置页面展示。
    
    分组包括:
    - api: API 配置
    - llm: LLM 模型配置
    - image: 图片生成配置
    - video: 视频生成配置
    - system: 系统配置
    """
    grouped = get_settings_grouped()
    return SettingsGroupedResponse(
        success=True,
        data=grouped
    )


@router.get("/current", response_model=CurrentSettingsResponse)
async def get_current_settings():
    """
    获取当前生效的关键配置
    
    返回格式化的当前配置状态，用于快速查看。
    """
    # 获取 API Key 并隐藏中间部分
    api_key = get_api_key()
    if api_key and len(api_key) > 8:
        api_key_display = api_key[:4] + '****' + api_key[-4:]
    else:
        api_key_display = '****'
    
    return CurrentSettingsResponse(
        success=True,
        data={
            "api": {
                "api_key": api_key_display,
                "api_base_url": get_api_base_url(),
            },
            "llm": {
                "current_model": get_llm_model(),
                "available_models": get_llm_available_models(),
            }
        }
    )


@router.get("/{key}")
async def get_setting_by_key(key: str):
    """
    获取单个配置
    
    Args:
        key: 配置键名
    """
    value = get_setting(key)
    if value is None:
        raise HTTPException(status_code=404, detail=f"配置项不存在: {key}")
    
    return {
        "success": True,
        "key": key,
        "value": value
    }


@router.put("/{key}", response_model=SettingUpdateResponse)
async def update_setting_by_key(key: str, request: SettingUpdateRequest):
    """
    更新单个配置
    
    Args:
        key: 配置键名
        request: 包含新值的请求体
    """
    success = update_setting(key, request.value)
    
    if not success:
        raise HTTPException(
            status_code=400, 
            detail=f"更新配置失败: {key}，请检查配置项是否存在或是否可编辑"
        )
    
    return SettingUpdateResponse(
        success=True,
        message=f"配置 {key} 已更新"
    )


@router.post("/batch", response_model=SettingsBatchUpdateResponse)
async def batch_update_settings(request: SettingsBatchUpdateRequest):
    """
    批量更新配置
    
    一次性更新多个配置项，适用于设置页面的保存操作。
    """
    results = update_settings_batch(request.settings)
    
    success_count = sum(1 for v in results.values() if v)
    total_count = len(results)
    
    return SettingsBatchUpdateResponse(
        success=success_count > 0,
        message=f"已更新 {success_count}/{total_count} 个配置",
        results=results
    )


# ============================================================================
#                              分类快捷端点
# ============================================================================

@router.get("/category/{category}")
async def get_settings_by_category(category: str):
    """
    获取指定分类的配置
    
    Args:
        category: 配置分类 (api/llm/image/video/system)
    """
    from backend.services.settings_service import get_settings_by_category as get_by_cat
    
    settings = get_by_cat(category)
    return {
        "success": True,
        "category": category,
        "data": settings
    }


# ============================================================================
#                              路径管理端点
# ============================================================================

class PathValidateRequest(BaseModel):
    """路径验证请求"""
    path: str = Field(..., description="要验证的路径")


class PathValidateResponse(BaseModel):
    """路径验证响应"""
    success: bool
    valid: bool
    message: str


class DiskInfoResponse(BaseModel):
    """磁盘信息响应"""
    success: bool = True
    data: Dict[str, Any]


class PathsInfoResponse(BaseModel):
    """所有路径信息响应"""
    success: bool = True
    data: Dict[str, Any]


@router.post("/path/validate", response_model=PathValidateResponse)
async def validate_path(request: PathValidateRequest):
    """
    验证路径是否可用
    
    检查路径是否存在、是否有写入权限、磁盘空间是否充足。
    """
    from backend.services.path_service import path_service
    
    valid, message = path_service.validate_path(request.path)
    
    return PathValidateResponse(
        success=True,
        valid=valid,
        message=message
    )


@router.get("/path/disk-info", response_model=DiskInfoResponse)
async def get_current_disk_info():
    """
    获取当前配置路径的磁盘使用信息
    
    返回输出目录、临时目录等的磁盘空间信息。
    """
    from backend.services.path_service import path_service
    
    output_root = path_service.get_output_root()
    disk_info = path_service.get_disk_info(str(output_root))
    
    return DiskInfoResponse(
        success=True,
        data={
            "path": str(output_root),
            "disk_info": disk_info.to_dict()
        }
    )


@router.get("/path/info", response_model=PathsInfoResponse)
async def get_all_paths_info():
    """
    获取所有配置路径的详细信息
    
    返回所有路径及其磁盘使用情况，用于设置页面展示。
    """
    from backend.services.path_service import path_service
    
    return PathsInfoResponse(
        success=True,
        data=path_service.get_all_paths_info()
    )
