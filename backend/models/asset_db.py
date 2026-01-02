# -*- coding: utf-8 -*-
"""
统一素材中心 SQLAlchemy ORM 模型

基于 docs/asset_hub_architecture.md 设计文档实现

包含：
- Asset: 素材主表
- AssetEntityLink: 素材-实体关联表
- PromptTemplate: 提示词模板表
"""
import json
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any

from sqlalchemy import (
    Column, Integer, String, Text, Float, DateTime, Boolean,
    ForeignKey, Index, UniqueConstraint, event
)
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.sqlite import JSON

from .analysis_db import Base


def generate_uuid() -> str:
    """生成 UUID 字符串"""
    return str(uuid.uuid4())


# ============ 素材主表 ============

class Asset(Base):
    """
    素材主表
    
    统一管理所有类型的素材：图片、视频、音频
    """
    __tablename__ = 'assets'
    
    # 主键
    id = Column(String(64), primary_key=True, default=generate_uuid)
    
    # 素材类型分类
    asset_type = Column(String(20), nullable=False, comment='image/video/audio')
    asset_subtype = Column(String(30), nullable=False, comment='character/scene/shot')
    asset_category = Column(String(30), nullable=False, comment='portrait/full_body/keyframe/dialogue')
    
    # 主所有者（素材归属）
    owner_type = Column(String(30), nullable=False, comment='character/scene/shot/dialogue')
    owner_id = Column(Integer, nullable=False)
    
    # 项目归属
    project_id = Column(String(100), nullable=True)
    analysis_id = Column(String(64), nullable=True, index=True)
    
    # 文件信息
    file_path = Column(Text, nullable=True, comment='本地文件路径')
    file_url = Column(Text, nullable=True, comment='远程URL')
    file_format = Column(String(20), nullable=True, comment='png/jpg/mp4/mp3')
    file_size = Column(Integer, nullable=True, comment='文件大小(bytes)')
    thumbnail_path = Column(Text, nullable=True, comment='缩略图路径')
    duration_ms = Column(Integer, nullable=True, comment='时长(毫秒)，视频/音频用')
    
    # 尺寸信息（图片/视频）
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    aspect_ratio = Column(String(10), nullable=True, comment='16:9/1:1/9:16')
    
    # 生成信息
    generation_mode = Column(String(30), nullable=True, comment='txt2img/img2img/txt2video等')
    model_id = Column(String(100), nullable=True, comment='使用的模型ID')
    model_version = Column(String(100), nullable=True)
    prompt_cn = Column(Text, nullable=True, comment='中文提示词')
    prompt_en = Column(Text, nullable=True, comment='英文提示词')
    negative_prompt = Column(Text, nullable=True, comment='负向提示词')
    style_anchor = Column(Text, nullable=True, comment='风格锚点')
    generation_params = Column(Text, nullable=True, comment='其他生成参数(JSON)')
    generation_time_ms = Column(Integer, nullable=True, comment='生成耗时')
    
    # 版本控制
    version = Column(Integer, default=1)
    is_current = Column(Boolean, default=True, index=True)
    parent_id = Column(String(64), nullable=True, comment='父版本ID')
    
    # 状态
    status = Column(String(20), default='pending', comment='pending/generating/completed/failed')
    error_message = Column(Text, nullable=True)
    
    # 元数据
    metadata_json = Column(Text, nullable=True, comment='扩展元数据(JSON)')
    tags_json = Column(Text, nullable=True, comment='标签数组(JSON)')
    
    # 审计字段
    created_by = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    entity_links = relationship("AssetEntityLink", back_populates="asset", cascade="all, delete-orphan")
    
    # 索引
    __table_args__ = (
        Index('idx_assets_owner', 'owner_type', 'owner_id'),
        Index('idx_assets_type', 'asset_type', 'asset_subtype', 'asset_category'),
        Index('idx_assets_status', 'status'),
    )
    
    @property
    def tags(self) -> List[str]:
        """获取标签列表"""
        if self.tags_json:
            try:
                return json.loads(self.tags_json)
            except:
                return []
        return []
    
    @tags.setter
    def tags(self, value: List[str]):
        """设置标签列表"""
        self.tags_json = json.dumps(value) if value else None
    
    @property
    def extra_metadata(self) -> Optional[Dict[str, Any]]:
        """获取扩展元数据"""
        if self.metadata_json:
            try:
                return json.loads(self.metadata_json)
            except:
                return None
        return None
    
    @extra_metadata.setter
    def extra_metadata(self, value: Dict[str, Any]):
        """设置扩展元数据"""
        self.metadata_json = json.dumps(value) if value else None
    
    @property
    def generation_params_dict(self) -> Optional[Dict[str, Any]]:
        """获取生成参数字典"""
        if self.generation_params:
            try:
                return json.loads(self.generation_params)
            except:
                return None
        return None
    
    @generation_params_dict.setter
    def generation_params_dict(self, value: Dict[str, Any]):
        """设置生成参数字典"""
        self.generation_params = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "asset_type": self.asset_type,
            "asset_subtype": self.asset_subtype,
            "asset_category": self.asset_category,
            "owner_type": self.owner_type,
            "owner_id": self.owner_id,
            "project_id": self.project_id,
            "analysis_id": self.analysis_id,
            "file_path": self.file_path,
            "file_url": self.file_url,
            "file_format": self.file_format,
            "file_size": self.file_size,
            "thumbnail_path": self.thumbnail_path,
            "duration_ms": self.duration_ms,
            "width": self.width,
            "height": self.height,
            "aspect_ratio": self.aspect_ratio,
            "generation_mode": self.generation_mode,
            "model_id": self.model_id,
            "model_version": self.model_version,
            "prompt_cn": self.prompt_cn,
            "prompt_en": self.prompt_en,
            "negative_prompt": self.negative_prompt,
            "style_anchor": self.style_anchor,
            "generation_params": self.generation_params_dict,
            "generation_time_ms": self.generation_time_ms,
            "version": self.version,
            "is_current": self.is_current,
            "parent_id": self.parent_id,
            "status": self.status,
            "error_message": self.error_message,
            "metadata": self.extra_metadata,
            "tags": self.tags,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ============ 素材-实体关联表 ============

class AssetEntityLink(Base):
    """
    素材-实体关联表
    
    支持一个素材关联多个实体（如一张镜头图包含多个角色）
    """
    __tablename__ = 'asset_entity_links'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(String(64), ForeignKey('assets.id', ondelete='CASCADE'), nullable=False)
    
    # 关联实体
    entity_type = Column(String(30), nullable=False, comment='character/scene/shot/dialogue')
    entity_id = Column(Integer, nullable=False)
    
    # 关联类型
    relation_type = Column(String(30), nullable=False, comment='owner/appears_in/reference/derived_from')
    
    # 扩展元数据
    metadata_json = Column(Text, nullable=True, comment='如：角色在图中的位置框')
    confidence = Column(Float, nullable=True, comment='置信度（AI检测时使用）')
    position_hint = Column(String(50), nullable=True, comment='位置提示：left/center/right')
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关系
    asset = relationship("Asset", back_populates="entity_links")
    
    # 索引和约束
    __table_args__ = (
        UniqueConstraint('asset_id', 'entity_type', 'entity_id', 'relation_type', name='uq_asset_entity_relation'),
        Index('idx_link_entity', 'entity_type', 'entity_id'),
        Index('idx_link_relation', 'relation_type'),
    )
    
    @property
    def extra_metadata(self) -> Optional[Dict[str, Any]]:
        """获取扩展元数据"""
        if self.metadata_json:
            try:
                return json.loads(self.metadata_json)
            except:
                return None
        return None
    
    @extra_metadata.setter
    def extra_metadata(self, value: Dict[str, Any]):
        """设置扩展元数据"""
        self.metadata_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "asset_id": self.asset_id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "relation_type": self.relation_type,
            "metadata": self.extra_metadata,
            "confidence": self.confidence,
            "position_hint": self.position_hint,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ============ 提示词模板表 ============

class PromptTemplate(Base):
    """
    提示词模板表
    
    统一管理不同类型素材的提示词模板
    """
    __tablename__ = 'prompt_templates'
    
    id = Column(String(64), primary_key=True, default=generate_uuid)
    
    # 模板分类
    name = Column(String(100), nullable=False)
    asset_type = Column(String(20), nullable=False, comment='image/video/audio')
    asset_subtype = Column(String(30), nullable=True, comment='character/scene/shot')
    asset_category = Column(String(30), nullable=True, comment='portrait/keyframe')
    
    # 模板内容
    template_cn = Column(Text, nullable=False, comment='中文模板（支持变量占位符）')
    template_en = Column(Text, nullable=True, comment='英文模板')
    negative_template = Column(Text, nullable=True, comment='负向提示词模板')
    
    # 变量定义
    variables_json = Column(Text, nullable=True, comment='变量定义(JSON)')
    
    # 推荐参数
    recommended_model = Column(String(100), nullable=True)
    recommended_params_json = Column(Text, nullable=True, comment='推荐参数(JSON)')
    
    # 状态
    is_default = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 索引
    __table_args__ = (
        Index('idx_template_type', 'asset_type', 'asset_subtype', 'asset_category'),
        Index('idx_template_default', 'is_default'),
    )
    
    @property
    def variables(self) -> Optional[List[Dict[str, Any]]]:
        """获取变量定义"""
        if self.variables_json:
            try:
                return json.loads(self.variables_json)
            except:
                return None
        return None
    
    @variables.setter
    def variables(self, value: List[Dict[str, Any]]):
        """设置变量定义"""
        self.variables_json = json.dumps(value) if value else None
    
    @property
    def recommended_params(self) -> Optional[Dict[str, Any]]:
        """获取推荐参数"""
        if self.recommended_params_json:
            try:
                return json.loads(self.recommended_params_json)
            except:
                return None
        return None
    
    @recommended_params.setter
    def recommended_params(self, value: Dict[str, Any]):
        """设置推荐参数"""
        self.recommended_params_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "asset_type": self.asset_type,
            "asset_subtype": self.asset_subtype,
            "asset_category": self.asset_category,
            "template_cn": self.template_cn,
            "template_en": self.template_en,
            "negative_template": self.negative_template,
            "variables": self.variables,
            "recommended_model": self.recommended_model,
            "recommended_params": self.recommended_params,
            "is_default": self.is_default,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def render(self, **kwargs) -> str:
        """
        渲染模板
        
        Args:
            **kwargs: 变量值
            
        Returns:
            渲染后的提示词
        """
        template = self.template_cn
        for key, value in kwargs.items():
            template = template.replace(f"{{{key}}}", str(value))
        return template

