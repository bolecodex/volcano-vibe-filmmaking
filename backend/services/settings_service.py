# -*- coding: utf-8 -*-
"""
系统配置服务

提供系统配置的读取、更新和管理功能。
支持从数据库读取配置，并提供缓存机制提高性能。
"""

import logging
from typing import Optional, Dict, Any, List
from functools import lru_cache
from datetime import datetime

from backend.models.project_db import (
    SystemSettings,
    get_project_database,
)

logger = logging.getLogger(__name__)

# 配置缓存（简单的内存缓存）
_settings_cache: Dict[str, Any] = {}
_cache_timestamp: Optional[datetime] = None
_CACHE_TTL_SECONDS = 60  # 缓存有效期（秒）


def _is_cache_valid() -> bool:
    """检查缓存是否有效"""
    if _cache_timestamp is None:
        return False
    elapsed = (datetime.utcnow() - _cache_timestamp).total_seconds()
    return elapsed < _CACHE_TTL_SECONDS


def _invalidate_cache():
    """使缓存失效"""
    global _settings_cache, _cache_timestamp
    _settings_cache = {}
    _cache_timestamp = None


def _load_all_settings() -> Dict[str, Any]:
    """从数据库加载所有配置到缓存"""
    global _settings_cache, _cache_timestamp
    
    db = get_project_database()
    session = db.get_session()
    
    try:
        settings = session.query(SystemSettings).all()
        _settings_cache = {s.key: s.get_typed_value() for s in settings}
        _cache_timestamp = datetime.utcnow()
        return _settings_cache.copy()
    finally:
        session.close()


# ============================================================================
#                              读取配置
# ============================================================================

def get_setting(key: str, default: Any = None) -> Any:
    """
    获取单个配置值
    
    Args:
        key: 配置键名
        default: 默认值（如果配置不存在）
        
    Returns:
        配置值
    """
    # 检查缓存
    if _is_cache_valid() and key in _settings_cache:
        return _settings_cache[key]
    
    # 从数据库加载
    db = get_project_database()
    session = db.get_session()
    
    try:
        setting = session.query(SystemSettings).filter(
            SystemSettings.key == key
        ).first()
        
        if setting:
            value = setting.get_typed_value()
            _settings_cache[key] = value
            return value
        return default
    finally:
        session.close()


def get_settings_by_category(category: str) -> Dict[str, Any]:
    """
    获取指定分组的所有配置
    
    Args:
        category: 配置分组 (api/llm/image/video/system)
        
    Returns:
        配置字典 {key: value}
    """
    db = get_project_database()
    session = db.get_session()
    
    try:
        settings = session.query(SystemSettings).filter(
            SystemSettings.category == category
        ).order_by(SystemSettings.sort_order).all()
        
        return {s.key: s.get_typed_value() for s in settings}
    finally:
        session.close()


def get_all_settings(hide_secrets: bool = True) -> List[Dict[str, Any]]:
    """
    获取所有配置（用于前端展示）
    
    Args:
        hide_secrets: 是否隐藏敏感信息
        
    Returns:
        配置列表
    """
    db = get_project_database()
    session = db.get_session()
    
    try:
        settings = session.query(SystemSettings).order_by(
            SystemSettings.category,
            SystemSettings.sort_order
        ).all()
        
        return [s.to_dict(hide_secret=hide_secrets) for s in settings]
    finally:
        session.close()


def get_settings_grouped() -> Dict[str, List[Dict[str, Any]]]:
    """
    获取按分组整理的配置（用于前端设置页面）
    
    Returns:
        分组配置 {category: [settings]}
    """
    db = get_project_database()
    session = db.get_session()
    
    try:
        settings = session.query(SystemSettings).order_by(
            SystemSettings.category,
            SystemSettings.sort_order
        ).all()
        
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for s in settings:
            category = s.category or 'system'
            if category not in grouped:
                grouped[category] = []
            grouped[category].append(s.to_dict(hide_secret=True))
        
        return grouped
    finally:
        session.close()


# ============================================================================
#                              更新配置
# ============================================================================

def update_setting(key: str, value: Any) -> bool:
    """
    更新单个配置
    
    Args:
        key: 配置键名
        value: 新值
        
    Returns:
        是否更新成功
    """
    db = get_project_database()
    session = db.get_session()
    
    try:
        setting = session.query(SystemSettings).filter(
            SystemSettings.key == key
        ).first()
        
        if not setting:
            logger.warning(f"配置项不存在: {key}")
            return False
        
        if not setting.is_editable:
            logger.warning(f"配置项不可编辑: {key}")
            return False
        
        setting.set_typed_value(value)
        session.commit()
        
        # 更新缓存
        _settings_cache[key] = value
        
        logger.info(f"[OK] 配置已更新: {key}")
        return True
        
    except Exception as e:
        session.rollback()
        logger.error(f"❌ 更新配置失败: {key}, 错误: {e}")
        return False
    finally:
        session.close()


def update_settings_batch(updates: Dict[str, Any]) -> Dict[str, bool]:
    """
    批量更新配置
    
    Args:
        updates: 更新字典 {key: value}
        
    Returns:
        更新结果 {key: success}
    """
    db = get_project_database()
    session = db.get_session()
    results = {}
    
    try:
        for key, value in updates.items():
            setting = session.query(SystemSettings).filter(
                SystemSettings.key == key
            ).first()
            
            if not setting:
                results[key] = False
                continue
            
            if not setting.is_editable:
                results[key] = False
                continue
            
            setting.set_typed_value(value)
            results[key] = True
            _settings_cache[key] = value
        
        session.commit()
        logger.info(f"[OK] 批量更新配置完成: {sum(results.values())}/{len(updates)} 成功")
        return results
        
    except Exception as e:
        session.rollback()
        logger.error(f"❌ 批量更新配置失败: {e}")
        return {k: False for k in updates.keys()}
    finally:
        session.close()


def create_setting(
    key: str,
    value: Any,
    category: str = 'system',
    label: Optional[str] = None,
    description: Optional[str] = None,
    is_secret: bool = False,
    is_editable: bool = True,
    sort_order: int = 0
) -> bool:
    """
    创建新配置项
    
    Args:
        key: 配置键名
        value: 配置值
        category: 配置分组
        label: 显示标签
        description: 配置说明
        is_secret: 是否敏感信息
        is_editable: 是否可编辑
        sort_order: 排序顺序
        
    Returns:
        是否创建成功
    """
    db = get_project_database()
    session = db.get_session()
    
    try:
        # 检查是否已存在
        existing = session.query(SystemSettings).filter(
            SystemSettings.key == key
        ).first()
        
        if existing:
            logger.warning(f"配置项已存在: {key}")
            return False
        
        setting = SystemSettings(
            key=key,
            category=category,
            label=label,
            description=description,
            is_secret=is_secret,
            is_editable=is_editable,
            sort_order=sort_order,
        )
        setting.set_typed_value(value)
        
        session.add(setting)
        session.commit()
        
        # 更新缓存
        _settings_cache[key] = value
        
        logger.info(f"[OK] 配置已创建: {key}")
        return True
        
    except Exception as e:
        session.rollback()
        logger.error(f"❌ 创建配置失败: {key}, 错误: {e}")
        return False
    finally:
        session.close()


def delete_setting(key: str) -> bool:
    """
    删除配置项
    
    Args:
        key: 配置键名
        
    Returns:
        是否删除成功
    """
    db = get_project_database()
    session = db.get_session()
    
    try:
        setting = session.query(SystemSettings).filter(
            SystemSettings.key == key
        ).first()
        
        if not setting:
            logger.warning(f"配置项不存在: {key}")
            return False
        
        session.delete(setting)
        session.commit()
        
        # 清除缓存
        _settings_cache.pop(key, None)
        
        logger.info(f"[OK] 配置已删除: {key}")
        return True
        
    except Exception as e:
        session.rollback()
        logger.error(f"❌ 删除配置失败: {key}, 错误: {e}")
        return False
    finally:
        session.close()


# ============================================================================
#                              便捷函数 - API 配置
# ============================================================================

def get_api_key() -> str:
    """获取 API Key"""
    return get_setting('api_key', '')


def get_api_base_url() -> str:
    """获取 API 基础地址"""
    return get_setting('api_base_url', 'https://api.sora2.pub/v1')


def get_media_queue_url() -> str:
    """获取媒体队列 URL"""
    base = get_api_base_url()
    return f"{base}/va/queue/predictions"


def get_videos_url() -> str:
    """获取视频 API URL"""
    base = get_api_base_url()
    return f"{base}/videos"


# ============================================================================
#                              便捷函数 - LLM 配置
# ============================================================================

def get_llm_model() -> str:
    """获取当前 LLM 模型"""
    return get_setting('llm_model', 'doubao-seed-1-8-251215')


def get_llm_temperature() -> float:
    """获取 LLM 温度"""
    return get_setting('llm_temperature', 0.7)


def get_llm_max_tokens() -> int:
    """获取 LLM 最大 Token 数"""
    return get_setting('llm_max_tokens', 60000)


def get_llm_available_models() -> List[str]:
    """获取可用 LLM 模型列表"""
    return get_setting('llm_available_models', [
        'gpt-5-nano',
        'gpt-5-mini',
        'claude-sonnet-4-5-20250929',
        'doubao-seed-1-8-251215'
    ])


# 注意: 图片和视频模型配置不通过数据库管理
# 这些配置需要在代码中修改（添加新模型需要修改代码逻辑）
# 配置保留在各自的 provider config.py 文件中:
#   - backend/services/media/providers/fal_image/config.py
#   - backend/services/media/providers/seedance/config.py
#   - backend/services/media/providers/sora2/config.py


# ============================================================================
#                              便捷函数 - 路径配置
# ============================================================================

def get_output_base_dir() -> str:
    """获取主输出目录"""
    return get_setting('output_base_dir', 'output')


def get_temp_download_dir() -> str:
    """获取下载临时目录"""
    return get_setting('temp_download_dir', '/tmp/novel_split_downloads')


def get_processed_dir() -> str:
    """获取处理后文件目录"""
    return get_setting('processed_dir', 'output/processed')


def get_temp_processing_dir() -> str:
    """获取处理临时目录"""
    return get_setting('temp_processing_dir', 'output/temp')


def get_data_dir() -> str:
    """获取数据目录"""
    return get_setting('data_dir', 'data')


# ============================================================================
#                              导出
# ============================================================================

__all__ = [
    # 通用读取
    'get_setting',
    'get_settings_by_category',
    'get_all_settings',
    'get_settings_grouped',
    # 更新
    'update_setting',
    'update_settings_batch',
    'create_setting',
    'delete_setting',
    # API 配置
    'get_api_key',
    'get_api_base_url',
    'get_media_queue_url',
    'get_videos_url',
    # LLM 配置
    'get_llm_model',
    'get_llm_temperature',
    'get_llm_max_tokens',
    'get_llm_available_models',
    # 路径配置
    'get_output_base_dir',
    'get_temp_download_dir',
    'get_processed_dir',
    'get_temp_processing_dir',
    'get_data_dir',
]
