# -*- coding: utf-8 -*-
"""
🤖 LLM 设置 API

提供 LLM 模型配置的 RESTful API 接口
"""
import json
import asyncio
from typing import Optional, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.config import (
    LLMConfig,
    get_llm_config,
    set_llm_config,
    create_llm,
    UNIFIED_BASE_URL,
    UNIFIED_API_KEY,
    AVAILABLE_MODELS,
    DEFAULT_MODEL,
)
from backend.services.settings_service import (
    update_setting,
    update_settings_batch,
)

router = APIRouter()


# ============ Pydantic 模型 ============

class LLMSettingsResponse(BaseModel):
    """LLM 设置响应"""
    success: bool
    base_url: str
    api_key: str  # 返回完整密钥
    current_model: str
    available_models: List[str]


class LLMSettingsUpdateRequest(BaseModel):
    """更新 LLM 设置请求"""
    base_url: Optional[str] = Field(None, description="API 地址")
    api_key: Optional[str] = Field(None, description="API 密钥")
    current_model: Optional[str] = Field(None, description="当前使用的模型")


class LLMSettingsUpdateResponse(BaseModel):
    """更新 LLM 设置响应"""
    success: bool
    message: str
    base_url: str
    api_key: str  # 返回完整密钥
    current_model: str
    available_models: List[str]


class ModelTestRequest(BaseModel):
    """模型测试请求"""
    model: Optional[str] = Field(None, description="要测试的模型名称")
    base_url: Optional[str] = Field(None, description="API 地址（可选）")
    api_key: Optional[str] = Field(None, description="API 密钥（可选）")


class ModelTestResponse(BaseModel):
    """模型测试响应"""
    success: bool
    message: str
    model: str
    response: Optional[str] = None


class AddModelRequest(BaseModel):
    """添加模型请求"""
    model_name: str = Field(..., description="模型名称")


class ModelsListResponse(BaseModel):
    """模型列表响应"""
    success: bool
    message: str
    available_models: List[str]


# ============ 内部状态 ============

# 自定义模型列表（用户添加的模型）
_custom_models: List[str] = []
_initialized: bool = False


def _get_llm_config_path():
    """获取 LLM 配置文件路径（支持打包环境）"""
    import sys
    import os
    from pathlib import Path
    
    data_dir = os.environ.get('DATA_DIR')
    if data_dir:
        return Path(data_dir) / "llm_config.json"
    
    is_frozen = getattr(sys, 'frozen', False)
    if is_frozen:
        return Path.cwd() / "data" / "llm_config.json"
    else:
        return Path(__file__).parent.parent.parent / "data" / "llm_config.json"


def _init_custom_models_from_config():
    """从配置文件初始化自定义模型列表"""
    global _custom_models, _initialized
    if _initialized:
        return
    
    try:
        config_path = _get_llm_config_path()
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
                saved_models = config_data.get("available_models", [])
                # 找出不在内置列表中的模型作为自定义模型
                _custom_models = [m for m in saved_models if m not in AVAILABLE_MODELS]
    except Exception as e:
        print(f"[LLMSettings] 加载自定义模型失败: {e}")
    
    _initialized = True


def _mask_api_key(api_key: str) -> str:
    """将 API 密钥转换为掩码形式"""
    if not api_key:
        return ""
    if len(api_key) <= 8:
        return "***"
    return f"{api_key[:4]}...{api_key[-4:]}"


def _get_all_available_models() -> List[str]:
    """获取所有可用模型（内置 + 自定义）"""
    _init_custom_models_from_config()
    return AVAILABLE_MODELS + _custom_models


# ============ API 路由 ============

@router.get("", response_model=LLMSettingsResponse, summary="获取 LLM 设置")
async def get_llm_settings():
    """
    获取当前 LLM 配置
    
    返回:
    - base_url: API 地址
    - api_key: API 密钥（完整形式）
    - current_model: 当前使用的模型
    - available_models: 可用模型列表
    """
    try:
        config = get_llm_config()
        
        return LLMSettingsResponse(
            success=True,
            base_url=config.base_url or UNIFIED_BASE_URL,
            api_key=config.api_key or UNIFIED_API_KEY,
            current_model=config.get_model_name(),
            available_models=_get_all_available_models()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("", response_model=LLMSettingsUpdateResponse, summary="更新 LLM 设置")
async def update_llm_settings(request: LLMSettingsUpdateRequest):
    """
    更新 LLM 配置
    
    - **base_url**: API 地址（可选）
    - **api_key**: API 密钥（可选）
    - **current_model**: 当前使用的模型（可选）
    """
    try:
        current_config = get_llm_config()
        
        # 确定新的配置值
        new_base_url = request.base_url if request.base_url else (current_config.base_url or UNIFIED_BASE_URL)
        
        # 更新 API 密钥
        if request.api_key:
            new_api_key = request.api_key
        else:
            new_api_key = current_config.api_key or UNIFIED_API_KEY
        
        new_model = request.current_model if request.current_model else current_config.get_model_name()
        
        # 创建新配置
        new_config = LLMConfig(
            provider="custom",
            model=new_model,
            base_url=new_base_url,
            api_key=new_api_key,
            temperature=current_config.temperature,
            max_tokens=current_config.max_tokens,
        )
        
        # 设置全局配置（同时保存到配置文件）
        all_models = _get_all_available_models()
        set_llm_config(new_config, save_to_file=True, available_models=all_models)
        
        # 同步更新数据库设置
        try:
            db_updates = {}
            if request.current_model:
                db_updates['llm_model'] = new_model
            if request.api_key:
                db_updates['api_key'] = new_api_key
            if request.base_url:
                db_updates['api_base_url'] = new_base_url
            
            if db_updates:
                update_settings_batch(db_updates)
        except Exception as db_error:
            # 数据库更新失败不影响主流程，只记录日志
            print(f"[LLMSettings] 同步到数据库失败: {db_error}")
        
        return LLMSettingsUpdateResponse(
            success=True,
            message="设置已保存",
            base_url=new_base_url,
            api_key=new_api_key,
            current_model=new_model,
            available_models=all_models
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/test", response_model=ModelTestResponse, summary="测试模型连接")
async def test_llm_model(request: ModelTestRequest = None):
    """
    测试 LLM 模型是否可用
    
    - **model**: 要测试的模型名称（可选，默认使用当前模型）
    - **base_url**: API 地址（可选）
    - **api_key**: API 密钥（可选）
    """
    try:
        current_config = get_llm_config()
        
        # 确定测试参数
        test_model = request.model if request and request.model else current_config.get_model_name()
        test_base_url = request.base_url if request and request.base_url else (current_config.base_url or UNIFIED_BASE_URL)
        test_api_key = current_config.api_key or UNIFIED_API_KEY
        
        # 如果提供了新的 api_key 且不是掩码
        if request and request.api_key and "..." not in request.api_key:
            test_api_key = request.api_key
        
        # 创建临时配置进行测试
        test_config = LLMConfig(
            provider="custom",
            model=test_model,
            base_url=test_base_url,
            api_key=test_api_key,
            temperature=0.1,
            max_tokens=50,
        )
        
        # 创建 LLM 并测试
        # 使用 asyncio.to_thread 避免阻塞事件循环
        llm = test_config.create_llm()
        response = await asyncio.to_thread(llm.invoke, "你好，请简单回复'连接成功'")
        
        # 提取响应内容
        response_text = response.content if hasattr(response, 'content') else str(response)
        
        return ModelTestResponse(
            success=True,
            message="模型连接成功",
            model=test_model,
            response=response_text[:100]  # 限制响应长度
        )
    except Exception as e:
        return ModelTestResponse(
            success=False,
            message=f"连接失败: {str(e)}",
            model=request.model if request and request.model else current_config.get_model_name(),
            response=None
        )


@router.post("/add-model", response_model=ModelsListResponse, summary="添加新模型")
async def add_llm_model(model_name: str):
    """
    添加自定义模型到可用列表
    
    - **model_name**: 模型名称
    """
    global _custom_models
    
    try:
        model_name = model_name.strip()
        
        if not model_name:
            return ModelsListResponse(
                success=False,
                message="模型名称不能为空",
                available_models=_get_all_available_models()
            )
        
        # 检查是否已存在
        all_models = _get_all_available_models()
        if model_name in all_models:
            return ModelsListResponse(
                success=False,
                message=f"模型 '{model_name}' 已存在",
                available_models=all_models
            )
        
        # 添加到自定义列表
        _custom_models.append(model_name)
        
        return ModelsListResponse(
            success=True,
            message=f"已添加模型: {model_name}",
            available_models=_get_all_available_models()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/remove-model/{model_name}", response_model=ModelsListResponse, summary="移除模型")
async def remove_llm_model(model_name: str):
    """
    从可用列表中移除自定义模型
    
    - **model_name**: 模型名称
    
    注意：不能移除内置模型和当前正在使用的模型
    """
    global _custom_models
    
    try:
        # 检查是否是内置模型
        if model_name in AVAILABLE_MODELS:
            return ModelsListResponse(
                success=False,
                message=f"不能移除内置模型: {model_name}",
                available_models=_get_all_available_models()
            )
        
        # 检查是否是当前模型
        current_config = get_llm_config()
        if model_name == current_config.get_model_name():
            return ModelsListResponse(
                success=False,
                message=f"不能移除当前正在使用的模型: {model_name}",
                available_models=_get_all_available_models()
            )
        
        # 检查是否存在于自定义列表
        if model_name not in _custom_models:
            return ModelsListResponse(
                success=False,
                message=f"模型 '{model_name}' 不存在于自定义列表",
                available_models=_get_all_available_models()
            )
        
        # 移除
        _custom_models.remove(model_name)
        
        return ModelsListResponse(
            success=True,
            message=f"已移除模型: {model_name}",
            available_models=_get_all_available_models()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

