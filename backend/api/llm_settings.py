"""
LLM 模型配置 API

提供 LLM 模型配置的查询和修改接口
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List
import json
from pathlib import Path

# 配置文件路径
CONFIG_DIR = Path(__file__).parent.parent.parent / "data"
CONFIG_FILE = CONFIG_DIR / "llm_config.json"


# ============ 请求/响应模型 ============

class LLMSettingsResponse(BaseModel):
    """LLM 设置响应"""
    success: bool
    base_url: str
    api_key: str
    current_model: str
    available_models: List[str]
    

class LLMSettingsUpdateRequest(BaseModel):
    """LLM 设置更新请求"""
    base_url: Optional[str] = Field(None, description="API 地址")
    api_key: Optional[str] = Field(None, description="API 密钥")
    current_model: Optional[str] = Field(None, description="当前使用的模型")


class LLMSettingsUpdateResponse(BaseModel):
    """LLM 设置更新响应"""
    success: bool
    message: str
    base_url: str
    api_key: str
    current_model: str
    available_models: List[str]


class ModelTestRequest(BaseModel):
    """模型测试请求"""
    model: Optional[str] = Field(None, description="要测试的模型名称")
    base_url: Optional[str] = Field(None, description="API 地址")
    api_key: Optional[str] = Field(None, description="API 密钥")


class ModelTestResponse(BaseModel):
    """模型测试响应"""
    success: bool
    message: str
    model: str
    response: Optional[str] = None


# ============ 配置文件管理 ============

def get_default_config() -> dict:
    """获取默认配置"""
    return {
        "base_url": "https://api.sora2.pub/v1",
        "api_key": "sk-mkeEEZUSawkxaEdq15miP6txwQoPTexBdPgsEOUanWw1QBi1",
        "current_model": "claude-sonnet-4-5-20250929",
        "available_models": [
            "gpt-5-nano",
            "gpt-5-mini",
            "claude-sonnet-4-5-20250929",
            "doubao-seed-1-8-251215",
        ],
    }


def load_config() -> dict:
    """加载配置文件"""
    # 确保配置目录存在
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
                # 合并默认配置，确保所有字段都存在
                default = get_default_config()
                for key in default:
                    if key not in config:
                        config[key] = default[key]
                return config
        except Exception as e:
            print(f"加载配置文件失败: {e}")
            return get_default_config()
    else:
        # 首次使用，创建默认配置文件
        default = get_default_config()
        save_config(default)
        return default


def save_config(config: dict) -> bool:
    """保存配置文件"""
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"保存配置文件失败: {e}")
        return False


def apply_config_to_llm():
    """将配置应用到 LLM 模块"""
    try:
        config = load_config()
        
        # 更新 llm_config 模块的全局变量
        from core.config.llm_config import (
            set_llm_config, 
            LLMConfig,
            UNIFIED_BASE_URL,
            UNIFIED_API_KEY,
            DEFAULT_MODEL,
            AVAILABLE_MODELS,
        )
        import core.config.llm_config as llm_module
        
        # 更新模块级别的常量
        llm_module.UNIFIED_BASE_URL = config["base_url"]
        llm_module.UNIFIED_API_KEY = config["api_key"]
        llm_module.DEFAULT_MODEL = config["current_model"]
        llm_module.AVAILABLE_MODELS = config["available_models"]
        
        # 创建新的配置并设置为全局配置
        new_config = LLMConfig(
            provider="custom",
            model=config["current_model"],
            base_url=config["base_url"],
            api_key=config["api_key"],
        )
        set_llm_config(new_config)
        
        return True
    except Exception as e:
        print(f"应用配置失败: {e}")
        return False


# ============ 路由 ============

router = APIRouter()


@router.get("/settings", response_model=LLMSettingsResponse)
async def get_llm_settings():
    """
    获取 LLM 设置
    
    返回当前的 LLM 配置，包括 API 地址、密钥、当前模型和可用模型列表
    """
    config = load_config()
    
    # 隐藏部分 API 密钥
    api_key = config["api_key"]
    masked_key = api_key[:10] + "..." + api_key[-4:] if len(api_key) > 14 else "***"
    
    return LLMSettingsResponse(
        success=True,
        base_url=config["base_url"],
        api_key=masked_key,
        current_model=config["current_model"],
        available_models=config["available_models"],
    )


@router.put("/settings", response_model=LLMSettingsUpdateResponse)
async def update_llm_settings(request: LLMSettingsUpdateRequest):
    """
    更新 LLM 设置
    
    可以更新 API 地址、密钥和当前使用的模型
    """
    config = load_config()
    
    # 更新配置
    if request.base_url is not None:
        config["base_url"] = request.base_url
    
    if request.api_key is not None:
        config["api_key"] = request.api_key
    
    if request.current_model is not None:
        if request.current_model not in config["available_models"]:
            raise HTTPException(
                status_code=400,
                detail=f"模型 {request.current_model} 不在可用模型列表中"
            )
        config["current_model"] = request.current_model
    
    # 保存配置
    if not save_config(config):
        raise HTTPException(status_code=500, detail="保存配置失败")
    
    # 应用配置到 LLM 模块
    apply_config_to_llm()
    
    # 隐藏部分 API 密钥
    api_key = config["api_key"]
    masked_key = api_key[:10] + "..." + api_key[-4:] if len(api_key) > 14 else "***"
    
    return LLMSettingsUpdateResponse(
        success=True,
        message="配置更新成功",
        base_url=config["base_url"],
        api_key=masked_key,
        current_model=config["current_model"],
        available_models=config["available_models"],
    )


@router.post("/settings/test", response_model=ModelTestResponse)
async def test_model(request: ModelTestRequest):
    """
    测试模型连接
    
    发送测试请求验证模型是否可用
    """
    config = load_config()
    
    # 使用请求中的参数或配置文件中的值
    model = request.model or config["current_model"]
    base_url = request.base_url or config["base_url"]
    api_key = request.api_key or config["api_key"]
    
    try:
        from langchain_openai import ChatOpenAI
        
        llm = ChatOpenAI(
            model=model,
            base_url=base_url,
            api_key=api_key,
            temperature=0.7,
            max_tokens=100,
        )
        
        response = llm.invoke("你好，请用一句话回复。")
        content = response.content if hasattr(response, 'content') else str(response)
        
        return ModelTestResponse(
            success=True,
            message="模型连接成功",
            model=model,
            response=content[:200] if len(content) > 200 else content,
        )
        
    except Exception as e:
        return ModelTestResponse(
            success=False,
            message=f"模型连接失败: {str(e)}",
            model=model,
            response=None,
        )


@router.post("/settings/add-model")
async def add_model(model_name: str):
    """
    添加新模型到可用列表
    """
    config = load_config()
    
    if model_name in config["available_models"]:
        return {"success": False, "message": "模型已存在"}
    
    config["available_models"].append(model_name)
    
    if not save_config(config):
        raise HTTPException(status_code=500, detail="保存配置失败")
    
    return {
        "success": True,
        "message": f"模型 {model_name} 添加成功",
        "available_models": config["available_models"],
    }


@router.delete("/settings/remove-model/{model_name}")
async def remove_model(model_name: str):
    """
    从可用列表中移除模型
    """
    config = load_config()
    
    if model_name not in config["available_models"]:
        return {"success": False, "message": "模型不存在"}
    
    if model_name == config["current_model"]:
        return {"success": False, "message": "不能移除当前正在使用的模型"}
    
    config["available_models"].remove(model_name)
    
    if not save_config(config):
        raise HTTPException(status_code=500, detail="保存配置失败")
    
    return {
        "success": True,
        "message": f"模型 {model_name} 已移除",
        "available_models": config["available_models"],
    }


# 启动时加载配置
def init_llm_config():
    """初始化 LLM 配置（在应用启动时调用）"""
    apply_config_to_llm()

