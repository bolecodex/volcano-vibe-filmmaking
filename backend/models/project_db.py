# -*- coding: utf-8 -*-
"""
项目数据库 SQLAlchemy ORM 模型定义

基于 docs/database_refactor_proposal.md 设计文档实现

包含:
- 公共库: style_templates, public_characters, public_props, public_scenes
- 项目层: projects, project_meta, style_anchors
- 实体层: characters, props, scenes, shots
- 关联层: shot_characters, shot_props, scene_characters, character_relations
- 素材层: assets
- 模型层: generation_models
"""
import json
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any

from sqlalchemy import (
    create_engine, Column, Integer, String, Text, Float, DateTime,
    ForeignKey, Index, UniqueConstraint, Boolean, event, Numeric
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, Session
from sqlalchemy.pool import QueuePool
from pathlib import Path

# 创建新的 Base，与旧的分析数据库分开
ProjectBase = declarative_base()


def generate_uuid() -> str:
    """生成 UUID 字符串"""
    return str(uuid.uuid4())


# ============================================================================
#                              公共库 (4张表)
# ============================================================================

class StyleTemplate(ProjectBase):
    """
    公共风格模版库
    
    全局共享的风格模版，不属于任何项目。可复制到项目的 style_anchors 使用。
    """
    __tablename__ = 'style_templates'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), unique=True, nullable=False, comment='风格名称 (如: 新海诚风)')
    category = Column(String(32), nullable=True, comment='anime/realistic/comic/watercolor/3d/pixel/sketch')
    description = Column(Text, nullable=True, comment='风格描述')
    style_prompt = Column(Text, nullable=True, comment='风格提示词')
    negative_prompt = Column(Text, nullable=True, comment='负向提示词')
    reference_images_json = Column(Text, nullable=True, comment='参考图片列表 (JSON)')
    preview_image_path = Column(String(512), nullable=True, comment='预览图路径')
    color_palette_json = Column(Text, nullable=True, comment='推荐色彩方案 (JSON)')
    lighting_style = Column(String(128), nullable=True, comment='推荐光影风格')
    tags_json = Column(Text, nullable=True, comment='标签 (JSON): ["日系", "清新"]')
    is_builtin = Column(Boolean, default=False, comment='是否内置模版')
    is_public = Column(Boolean, default=True, comment='是否公开')
    usage_count = Column(Integer, default=0, comment='使用次数统计')
    created_by = Column(String(100), nullable=True, comment='创建者')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 索引
    __table_args__ = (
        Index('idx_style_templates_category', 'category'),
        Index('idx_style_templates_builtin', 'is_builtin'),
    )
    
    @property
    def reference_images(self) -> List[str]:
        if self.reference_images_json:
            try:
                return json.loads(self.reference_images_json)
            except:
                return []
        return []
    
    @reference_images.setter
    def reference_images(self, value: List[str]):
        self.reference_images_json = json.dumps(value) if value else None
    
    @property
    def tags(self) -> List[str]:
        if self.tags_json:
            try:
                return json.loads(self.tags_json)
            except:
                return []
        return []
    
    @tags.setter
    def tags(self, value: List[str]):
        self.tags_json = json.dumps(value) if value else None
    
    @property
    def color_palette(self) -> Optional[Dict]:
        if self.color_palette_json:
            try:
                return json.loads(self.color_palette_json)
            except:
                return None
        return None
    
    @color_palette.setter
    def color_palette(self, value: Dict):
        self.color_palette_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "style_prompt": self.style_prompt,
            "negative_prompt": self.negative_prompt,
            "reference_images": self.reference_images,
            "preview_image_path": self.preview_image_path,
            "color_palette": self.color_palette,
            "lighting_style": self.lighting_style,
            "tags": self.tags,
            "is_builtin": self.is_builtin,
            "is_public": self.is_public,
            "usage_count": self.usage_count,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class PublicCharacter(ProjectBase):
    """
    公共角色库
    
    全局共享的角色资产，可从项目发布或导入到项目。
    """
    __tablename__ = 'public_characters'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), nullable=False, comment='角色名称')
    gender = Column(String(32), nullable=True, comment='性别')
    age = Column(String(64), nullable=True, comment='年龄/年龄段')
    personality = Column(Text, nullable=True, comment='性格特点')
    appearance = Column(Text, nullable=True, comment='外貌描述')
    background = Column(Text, nullable=True, comment='背景故事')
    abilities = Column(Text, nullable=True, comment='能力/技能')
    prompt = Column(Text, nullable=True, comment='绘画提示词')
    voice_description = Column(Text, nullable=True, comment='声音描述')
    images_json = Column(Text, nullable=True, comment='角色图片列表 (JSON) [{url, view_type, category}]')
    preview_image_path = Column(String(512), nullable=True, comment='预览图路径')
    tags_json = Column(Text, nullable=True, comment='标签 (JSON): ["男主", "热血"]')
    category = Column(String(32), nullable=True, comment='分类: protagonist/supporting/villain/...')
    source_project_id = Column(Integer, nullable=True, comment='来源项目ID (可选)')
    source_character_id = Column(Integer, nullable=True, comment='来源角色ID (可选)')
    is_builtin = Column(Boolean, default=False, comment='是否内置')
    is_public = Column(Boolean, default=True, comment='是否公开')
    usage_count = Column(Integer, default=0, comment='使用次数')
    created_by = Column(String(100), nullable=True, comment='创建者')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 索引
    __table_args__ = (
        Index('idx_public_characters_category', 'category'),
        Index('idx_public_characters_public', 'is_public'),
    )
    
    @property
    def images(self) -> List[Dict]:
        if self.images_json:
            try:
                return json.loads(self.images_json)
            except:
                return []
        return []
    
    @images.setter
    def images(self, value: List[Dict]):
        self.images_json = json.dumps(value) if value else None
    
    @property
    def tags(self) -> List[str]:
        if self.tags_json:
            try:
                return json.loads(self.tags_json)
            except:
                return []
        return []
    
    @tags.setter
    def tags(self, value: List[str]):
        self.tags_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "gender": self.gender,
            "age": self.age,
            "personality": self.personality,
            "appearance": self.appearance,
            "background": self.background,
            "abilities": self.abilities,
            "prompt": self.prompt,
            "voice_description": self.voice_description,
            "images": self.images,
            "preview_image_path": self.preview_image_path,
            "tags": self.tags,
            "category": self.category,
            "source_project_id": self.source_project_id,
            "source_character_id": self.source_character_id,
            "is_builtin": self.is_builtin,
            "is_public": self.is_public,
            "usage_count": self.usage_count,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class PublicProp(ProjectBase):
    """
    公共道具库
    
    全局共享的道具资产。
    """
    __tablename__ = 'public_props'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), nullable=False, comment='道具名称')
    category = Column(String(64), nullable=True, comment='weapon/tool/artifact/vehicle/...')
    description = Column(Text, nullable=True, comment='描述')
    significance = Column(Text, nullable=True, comment='重要性说明')
    prompt = Column(Text, nullable=True, comment='绘画提示词')
    images_json = Column(Text, nullable=True, comment='道具图片列表 (JSON)')
    preview_image_path = Column(String(512), nullable=True, comment='预览图路径')
    tags_json = Column(Text, nullable=True, comment='标签 (JSON)')
    source_project_id = Column(Integer, nullable=True, comment='来源项目ID')
    source_prop_id = Column(Integer, nullable=True, comment='来源道具ID')
    is_builtin = Column(Boolean, default=False, comment='是否内置')
    is_public = Column(Boolean, default=True, comment='是否公开')
    usage_count = Column(Integer, default=0, comment='使用次数')
    created_by = Column(String(100), nullable=True, comment='创建者')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 索引
    __table_args__ = (
        Index('idx_public_props_category', 'category'),
    )
    
    @property
    def images(self) -> List[Dict]:
        if self.images_json:
            try:
                return json.loads(self.images_json)
            except:
                return []
        return []
    
    @images.setter
    def images(self, value: List[Dict]):
        self.images_json = json.dumps(value) if value else None
    
    @property
    def tags(self) -> List[str]:
        if self.tags_json:
            try:
                return json.loads(self.tags_json)
            except:
                return []
        return []
    
    @tags.setter
    def tags(self, value: List[str]):
        self.tags_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "significance": self.significance,
            "prompt": self.prompt,
            "images": self.images,
            "preview_image_path": self.preview_image_path,
            "tags": self.tags,
            "source_project_id": self.source_project_id,
            "source_prop_id": self.source_prop_id,
            "is_builtin": self.is_builtin,
            "is_public": self.is_public,
            "usage_count": self.usage_count,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class PublicScene(ProjectBase):
    """
    公共场景库
    
    全局共享的场景资产。
    """
    __tablename__ = 'public_scenes'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(256), nullable=False, comment='场景名称')
    location = Column(Text, nullable=True, comment='地点描述')
    category = Column(String(64), nullable=True, comment='indoor/outdoor/urban/nature/fantasy/...')
    time_of_day = Column(String(32), nullable=True, comment='时段: day/night/dawn/dusk')
    weather = Column(String(32), nullable=True, comment='天气: sunny/rainy/snowy/...')
    atmosphere = Column(Text, nullable=True, comment='氛围描述')
    description = Column(Text, nullable=True, comment='详细描述')
    prompt = Column(Text, nullable=True, comment='绘画提示词')
    images_json = Column(Text, nullable=True, comment='场景图片列表 (JSON) [{url, view_type}]')
    preview_image_path = Column(String(512), nullable=True, comment='预览图路径')
    tags_json = Column(Text, nullable=True, comment='标签 (JSON)')
    source_project_id = Column(Integer, nullable=True, comment='来源项目ID')
    source_scene_id = Column(Integer, nullable=True, comment='来源场景ID')
    is_builtin = Column(Boolean, default=False, comment='是否内置')
    is_public = Column(Boolean, default=True, comment='是否公开')
    usage_count = Column(Integer, default=0, comment='使用次数')
    created_by = Column(String(100), nullable=True, comment='创建者')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 索引
    __table_args__ = (
        Index('idx_public_scenes_category', 'category'),
    )
    
    @property
    def images(self) -> List[Dict]:
        if self.images_json:
            try:
                return json.loads(self.images_json)
            except:
                return []
        return []
    
    @images.setter
    def images(self, value: List[Dict]):
        self.images_json = json.dumps(value) if value else None
    
    @property
    def tags(self) -> List[str]:
        if self.tags_json:
            try:
                return json.loads(self.tags_json)
            except:
                return []
        return []
    
    @tags.setter
    def tags(self, value: List[str]):
        self.tags_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "location": self.location,
            "category": self.category,
            "time_of_day": self.time_of_day,
            "weather": self.weather,
            "atmosphere": self.atmosphere,
            "description": self.description,
            "prompt": self.prompt,
            "images": self.images,
            "preview_image_path": self.preview_image_path,
            "tags": self.tags,
            "source_project_id": self.source_project_id,
            "source_scene_id": self.source_scene_id,
            "is_builtin": self.is_builtin,
            "is_public": self.is_public,
            "usage_count": self.usage_count,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ============================================================================
#                              项目层 (3张表)
# ============================================================================

class Project(ProjectBase):
    """
    项目主表
    
    以项目为核心的顶层结构
    """
    __tablename__ = 'projects'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String(64), unique=True, nullable=False, default=generate_uuid, comment='UUID，唯一标识')
    name = Column(String(256), nullable=False, comment='项目名称')
    description = Column(Text, nullable=True, comment='项目描述/概要')
    cover_image_url = Column(String(1024), nullable=True, comment='封面图URL')
    cover_image_path = Column(String(512), nullable=True, comment='封面图本地路径')
    source_type = Column(String(32), default='original', comment='novel/original/import')
    source_file = Column(String(512), nullable=True, comment='源文件路径')
    source_content = Column(Text, nullable=True, comment='原始内容')
    screenplay = Column(Text, nullable=True, comment='剧本内容（由原文内容生成）')
    status = Column(String(32), default='draft', comment='draft/active/completed/archived')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    meta = relationship("ProjectMeta", back_populates="project", uselist=False, cascade="all, delete-orphan")
    style_anchor = relationship("StyleAnchor", back_populates="project", uselist=False, cascade="all, delete-orphan")
    characters = relationship("Character", back_populates="project", cascade="all, delete-orphan")
    props = relationship("Prop", back_populates="project", cascade="all, delete-orphan")
    scenes = relationship("Scene", back_populates="project", cascade="all, delete-orphan")
    assets = relationship("ProjectAsset", back_populates="project", cascade="all, delete-orphan")
    character_relations = relationship("CharacterRelation", back_populates="project", cascade="all, delete-orphan")
    
    def to_dict(self, include_relations: bool = False) -> Dict[str, Any]:
        result = {
            "id": self.id,
            "project_id": self.project_id,
            "name": self.name,
            "description": self.description,
            "cover_image_url": self.cover_image_url,
            "cover_image_path": self.cover_image_path,
            "source_type": self.source_type,
            "source_file": self.source_file,
            "screenplay": self.screenplay,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_relations:
            result["meta"] = self.meta.to_dict() if self.meta else None
            result["style_anchor"] = self.style_anchor.to_dict() if self.style_anchor else None
            result["characters_count"] = len(self.characters) if self.characters else 0
            result["scenes_count"] = len(self.scenes) if self.scenes else 0
        return result


class ProjectMeta(ProjectBase):
    """
    项目元数据
    
    与项目 1:1 关联
    """
    __tablename__ = 'project_meta'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), unique=True, nullable=False)
    genre = Column(String(128), nullable=True, comment='题材类型')
    target_audience = Column(String(256), nullable=True, comment='目标受众')
    tone = Column(String(128), nullable=True, comment='基调')
    era = Column(String(128), nullable=True, comment='时代背景')
    world_setting = Column(Text, nullable=True, comment='世界观设定')
    synopsis = Column(Text, nullable=True, comment='故事概要')
    themes_json = Column(Text, nullable=True, comment='主题标签 (JSON)')
    default_aspect_ratio = Column(String(16), default='16:9', comment='默认画面比例 (16:9/9:16/1:1/4:3/3:4)')
    settings_json = Column(Text, nullable=True, comment='其他设置 (JSON)')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    project = relationship("Project", back_populates="meta")
    
    @property
    def themes(self) -> List[str]:
        if self.themes_json:
            try:
                return json.loads(self.themes_json)
            except:
                return []
        return []
    
    @themes.setter
    def themes(self, value: List[str]):
        self.themes_json = json.dumps(value) if value else None
    
    @property
    def settings(self) -> Optional[Dict]:
        if self.settings_json:
            try:
                return json.loads(self.settings_json)
            except:
                return None
        return None
    
    @settings.setter
    def settings(self, value: Dict):
        self.settings_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "genre": self.genre,
            "target_audience": self.target_audience,
            "tone": self.tone,
            "era": self.era,
            "world_setting": self.world_setting,
            "synopsis": self.synopsis,
            "themes": self.themes,
            "default_aspect_ratio": self.default_aspect_ratio,
            "settings": self.settings,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class StyleAnchor(ProjectBase):
    """
    风格锚点
    
    与项目 1:1 关联
    """
    __tablename__ = 'style_anchors'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), unique=True, nullable=False)
    template_id = Column(Integer, ForeignKey('style_templates.id', ondelete='SET NULL'), nullable=True, comment='来源模版ID (可选)')
    base_style = Column(String(128), nullable=True, comment='基础画风')
    art_style = Column(String(256), nullable=True, comment='艺术风格描述')
    style_prompt = Column(Text, nullable=True, comment='风格提示词')
    negative_prompt = Column(Text, nullable=True, comment='负向提示词')
    reference_images_json = Column(Text, nullable=True, comment='参考图片列表 (JSON)')
    color_palette_json = Column(Text, nullable=True, comment='色彩方案 (JSON)')
    lighting_style = Column(String(128), nullable=True, comment='光影风格')
    character_style_keywords = Column(Text, nullable=True, comment='角色风格关键词')
    background_style_keywords = Column(Text, nullable=True, comment='背景风格关键词')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    project = relationship("Project", back_populates="style_anchor")
    template = relationship("StyleTemplate")
    
    @property
    def reference_images(self) -> List[str]:
        if self.reference_images_json:
            try:
                return json.loads(self.reference_images_json)
            except:
                return []
        return []
    
    @reference_images.setter
    def reference_images(self, value: List[str]):
        self.reference_images_json = json.dumps(value) if value else None
    
    @property
    def color_palette(self) -> Optional[Dict]:
        if self.color_palette_json:
            try:
                return json.loads(self.color_palette_json)
            except:
                return None
        return None
    
    @color_palette.setter
    def color_palette(self, value: Dict):
        self.color_palette_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "template_id": self.template_id,
            "base_style": self.base_style,
            "art_style": self.art_style,
            "style_prompt": self.style_prompt,
            "negative_prompt": self.negative_prompt,
            "reference_images": self.reference_images,
            "color_palette": self.color_palette,
            "lighting_style": self.lighting_style,
            "character_style_keywords": self.character_style_keywords,
            "background_style_keywords": self.background_style_keywords,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ============================================================================
#                              实体层 (4张表)
# ============================================================================

class Character(ProjectBase):
    """
    角色表
    
    项目内的角色实体
    """
    __tablename__ = 'project_characters'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    source_public_id = Column(Integer, ForeignKey('public_characters.id', ondelete='SET NULL'), nullable=True, comment='公共库来源ID')
    name = Column(String(128), nullable=False, comment='角色名称')
    name_aliases_json = Column(Text, nullable=True, comment='别名列表 (JSON)')
    gender = Column(String(32), nullable=True, comment='性别')
    age = Column(String(64), nullable=True, comment='年龄/年龄段')
    role_type = Column(String(32), nullable=True, comment='protagonist/supporting/minor/extra')
    personality = Column(Text, nullable=True, comment='性格特点')
    appearance = Column(Text, nullable=True, comment='外貌描述')
    background = Column(Text, nullable=True, comment='背景故事')
    abilities = Column(Text, nullable=True, comment='能力/技能')
    prompt = Column(Text, nullable=True, comment='绘画提示词')
    voice_description = Column(Text, nullable=True, comment='声音描述 (如: 低沉沙哑/清脆甜美)')
    voice_id = Column(String(128), nullable=True, comment='语音合成ID')
    voice_sample_url = Column(String(1024), nullable=True, comment='语音样本URL')
    extra_data_json = Column(Text, nullable=True, comment='扩展数据 (JSON)')
    sort_order = Column(Integer, default=0, comment='排序顺序')
    is_visible = Column(Boolean, default=True, comment='是否显示')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    project = relationship("Project", back_populates="characters")
    source_public = relationship("PublicCharacter")
    shot_characters = relationship("ShotCharacter", back_populates="character", cascade="all, delete-orphan")
    scene_characters = relationship("SceneCharacter", back_populates="character", cascade="all, delete-orphan")
    owned_props = relationship("Prop", back_populates="owner_character")
    
    # 索引
    __table_args__ = (
        Index('idx_characters_project', 'project_id'),
        Index('idx_characters_role', 'role_type'),
    )
    
    @property
    def name_aliases(self) -> List[str]:
        if self.name_aliases_json:
            try:
                return json.loads(self.name_aliases_json)
            except:
                return []
        return []
    
    @name_aliases.setter
    def name_aliases(self, value: List[str]):
        self.name_aliases_json = json.dumps(value) if value else None
    
    @property
    def extra_data(self) -> Optional[Dict]:
        if self.extra_data_json:
            try:
                return json.loads(self.extra_data_json)
            except:
                return None
        return None
    
    @extra_data.setter
    def extra_data(self, value: Dict):
        self.extra_data_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "source_public_id": self.source_public_id,
            "name": self.name,
            "name_aliases": self.name_aliases,
            "gender": self.gender,
            "age": self.age,
            "role_type": self.role_type,
            "personality": self.personality,
            "appearance": self.appearance,
            "background": self.background,
            "abilities": self.abilities,
            "prompt": self.prompt,
            "voice_description": self.voice_description,
            "voice_id": self.voice_id,
            "voice_sample_url": self.voice_sample_url,
            "extra_data": self.extra_data,
            "sort_order": self.sort_order,
            "is_visible": self.is_visible,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Prop(ProjectBase):
    """
    道具表
    
    项目内的道具实体
    """
    __tablename__ = 'project_props'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    source_public_id = Column(Integer, ForeignKey('public_props.id', ondelete='SET NULL'), nullable=True, comment='公共库来源ID')
    name = Column(String(128), nullable=False, comment='道具名称')
    name_aliases_json = Column(Text, nullable=True, comment='别名列表 (JSON)')
    category = Column(String(64), nullable=True, comment='weapon/equipment/item/vehicle/other')
    description = Column(Text, nullable=True, comment='道具描述')
    significance = Column(String(32), default='normal', comment='key/important/normal')
    owner_character_id = Column(Integer, ForeignKey('project_characters.id', ondelete='SET NULL'), nullable=True, comment='所属角色')
    prompt = Column(Text, nullable=True, comment='绘画提示词')
    extra_data_json = Column(Text, nullable=True, comment='扩展数据 (JSON)')
    sort_order = Column(Integer, default=0, comment='排序顺序')
    is_visible = Column(Boolean, default=True, comment='是否显示')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    project = relationship("Project", back_populates="props")
    source_public = relationship("PublicProp")
    owner_character = relationship("Character", back_populates="owned_props")
    shot_props = relationship("ShotProp", back_populates="prop", cascade="all, delete-orphan")
    
    # 索引
    __table_args__ = (
        Index('idx_props_project', 'project_id'),
        Index('idx_props_category', 'category'),
    )
    
    @property
    def name_aliases(self) -> List[str]:
        """获取道具别名列表"""
        if self.name_aliases_json:
            try:
                return json.loads(self.name_aliases_json)
            except:
                return []
        return []
    
    @name_aliases.setter
    def name_aliases(self, value: List[str]):
        """设置道具别名列表"""
        self.name_aliases_json = json.dumps(value) if value else None
    
    @property
    def extra_data(self) -> Optional[Dict]:
        if self.extra_data_json:
            try:
                return json.loads(self.extra_data_json)
            except:
                return None
        return None
    
    @extra_data.setter
    def extra_data(self, value: Dict):
        self.extra_data_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "source_public_id": self.source_public_id,
            "name": self.name,
            "name_aliases": self.name_aliases,
            "category": self.category,
            "description": self.description,
            "significance": self.significance,
            "owner_character_id": self.owner_character_id,
            "prompt": self.prompt,
            "extra_data": self.extra_data,
            "sort_order": self.sort_order,
            "is_visible": self.is_visible,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Scene(ProjectBase):
    """
    场景表
    
    项目内的场景实体
    """
    __tablename__ = 'project_scenes'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    source_public_id = Column(Integer, ForeignKey('public_scenes.id', ondelete='SET NULL'), nullable=True, comment='公共库来源ID')
    scene_number = Column(Integer, nullable=False, comment='场景序号')
    name = Column(String(256), nullable=False, comment='场景名称')
    location = Column(Text, nullable=True, comment='地点描述')
    time_period = Column(String(128), nullable=True, comment='时代背景')
    time_of_day = Column(String(64), nullable=True, comment='时间段')
    weather = Column(String(64), nullable=True, comment='天气')
    atmosphere = Column(String(256), nullable=True, comment='氛围')
    description = Column(Text, nullable=True, comment='场景描述')
    source_text = Column(Text, nullable=True, comment='场景原文（剧本片段）')
    prompt = Column(Text, nullable=True, comment='绘画提示词')
    extra_data_json = Column(Text, nullable=True, comment='扩展数据 (JSON)')
    is_visible = Column(Boolean, default=True, comment='是否显示')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    project = relationship("Project", back_populates="scenes")
    source_public = relationship("PublicScene")
    shots = relationship("Shot", back_populates="scene", cascade="all, delete-orphan", order_by="Shot.shot_number")
    scene_characters = relationship("SceneCharacter", back_populates="scene", cascade="all, delete-orphan")
    camera_angles = relationship("SceneCameraAngle", back_populates="scene", cascade="all, delete-orphan", order_by="SceneCameraAngle.angle_index")
    
    # 索引
    __table_args__ = (
        Index('idx_scenes_project', 'project_id'),
        Index('idx_scenes_number', 'project_id', 'scene_number'),
    )
    
    @property
    def extra_data(self) -> Optional[Dict]:
        if self.extra_data_json:
            try:
                return json.loads(self.extra_data_json)
            except:
                return None
        return None
    
    @extra_data.setter
    def extra_data(self, value: Dict):
        self.extra_data_json = json.dumps(value) if value else None
    
    def to_dict(self, include_shots: bool = False, include_camera_angles: bool = False) -> Dict[str, Any]:
        result = {
            "id": self.id,
            "project_id": self.project_id,
            "source_public_id": self.source_public_id,
            "scene_number": self.scene_number,
            "name": self.name,
            "location": self.location,
            "time_period": self.time_period,
            "time_of_day": self.time_of_day,
            "weather": self.weather,
            "atmosphere": self.atmosphere,
            "description": self.description,
            "source_text": self.source_text,
            "prompt": self.prompt,
            "extra_data": self.extra_data,
            "is_visible": self.is_visible,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_shots:
            result["shots"] = [shot.to_dict() for shot in self.shots]
        if include_camera_angles:
            result["camera_angles"] = [angle.to_dict() for angle in self.camera_angles]
        return result


class SceneCameraAngle(ProjectBase):
    """
    场景多角度镜头表
    
    存储每个场景的多角度镜头信息，用于生成多角度场景图
    """
    __tablename__ = 'scene_camera_angles'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    scene_id = Column(Integer, ForeignKey('project_scenes.id', ondelete='CASCADE'), nullable=False)
    
    # 基础信息
    angle_index = Column(Integer, nullable=False, default=0, comment='角度序号（0为主视角）')
    angle_name = Column(String(128), nullable=False, comment='角度名称')
    
    # 镜头参数
    shot_type = Column(String(64), default='wide', comment='景别')
    camera_position = Column(String(256), nullable=True, comment='机位方位')
    camera_height = Column(String(128), nullable=True, comment='机位高度')
    focal_length = Column(String(64), nullable=True, comment='焦段')
    shooting_distance = Column(String(128), nullable=True, comment='拍摄距离')
    depth_of_field = Column(String(64), nullable=True, comment='景深')
    focus_point = Column(String(256), nullable=True, comment='对焦点')
    
    # 画面描述
    camera_angle_sentence = Column(Text, nullable=True, comment='镜头角度句')
    composition_description = Column(Text, nullable=True, comment='构图描述')
    
    # 生成的提示词（四段式）
    prompt = Column(Text, nullable=True, comment='绘图提示词')
    
    # 生成的图像
    image_url = Column(Text, nullable=True, comment='生成的图像URL')
    status = Column(String(20), default='none', comment='生成状态: none/pending/generating/completed/failed')
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    scene = relationship("Scene", back_populates="camera_angles")
    
    # 索引
    __table_args__ = (
        Index('idx_camera_angles_scene', 'scene_id'),
        Index('idx_camera_angles_scene_index', 'scene_id', 'angle_index'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "scene_id": self.scene_id,
            "angle_index": self.angle_index,
            "angle_name": self.angle_name,
            "shot_type": self.shot_type,
            "camera_position": self.camera_position,
            "camera_height": self.camera_height,
            "focal_length": self.focal_length,
            "shooting_distance": self.shooting_distance,
            "depth_of_field": self.depth_of_field,
            "focus_point": self.focus_point,
            "camera_angle_sentence": self.camera_angle_sentence,
            "composition_description": self.composition_description,
            "prompt": self.prompt,
            "image_url": self.image_url,
            "status": self.status or 'pending',
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Shot(ProjectBase):
    """
    分镜头表
    
    场景下的分镜头
    """
    __tablename__ = 'project_shots'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    scene_id = Column(Integer, ForeignKey('project_scenes.id', ondelete='CASCADE'), nullable=False)
    shot_number = Column(Integer, nullable=False, comment='镜头序号')
    duration_seconds = Column(Float, default=3.0, comment='时长（秒）')
    shot_type = Column(String(64), nullable=True, comment='镜头类型')
    camera_angle = Column(String(64), nullable=True, comment='相机角度')
    camera_movement = Column(String(64), nullable=True, comment='相机运动')
    composition = Column(Text, nullable=True, comment='构图描述')
    action_description = Column(Text, nullable=True, comment='动作描述')
    dialogue = Column(Text, nullable=True, comment='台词/旁白')
    dialogue_speaker = Column(String(128), nullable=True, comment='说话人')
    dialogue_type = Column(String(32), nullable=True, comment='narration/inner/dialogue')
    sound_effects = Column(Text, nullable=True, comment='音效描述')
    bgm_hint = Column(String(256), nullable=True, comment='背景音乐提示')
    image_prompt = Column(Text, nullable=True, comment='图片提示词')
    video_prompt = Column(Text, nullable=True, comment='视频提示词')
    extra_data_json = Column(Text, nullable=True, comment='扩展数据 (JSON)')
    is_visible = Column(Boolean, default=True, comment='是否显示')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    scene = relationship("Scene", back_populates="shots")
    shot_characters = relationship("ShotCharacter", back_populates="shot", cascade="all, delete-orphan")
    shot_props = relationship("ShotProp", back_populates="shot", cascade="all, delete-orphan")
    
    # 索引
    __table_args__ = (
        Index('idx_shots_scene', 'scene_id'),
        Index('idx_shots_number', 'scene_id', 'shot_number'),
    )
    
    @property
    def extra_data(self) -> Optional[Dict]:
        if self.extra_data_json:
            try:
                return json.loads(self.extra_data_json)
            except:
                return None
        return None
    
    @extra_data.setter
    def extra_data(self, value: Dict):
        self.extra_data_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "scene_id": self.scene_id,
            "shot_number": self.shot_number,
            "duration_seconds": self.duration_seconds,
            "shot_type": self.shot_type,
            "camera_angle": self.camera_angle,
            "camera_movement": self.camera_movement,
            "composition": self.composition,
            "action_description": self.action_description,
            "dialogue": self.dialogue,
            "dialogue_speaker": self.dialogue_speaker,
            "dialogue_type": self.dialogue_type,
            "sound_effects": self.sound_effects,
            "bgm_hint": self.bgm_hint,
            "image_prompt": self.image_prompt,
            "video_prompt": self.video_prompt,
            "extra_data": self.extra_data,
            "is_visible": self.is_visible,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ============================================================================
#                              关联层 (4张表)
# ============================================================================

class ShotCharacter(ProjectBase):
    """
    镜头-角色关联表
    """
    __tablename__ = 'project_shot_characters'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    shot_id = Column(Integer, ForeignKey('project_shots.id', ondelete='CASCADE'), nullable=False)
    character_id = Column(Integer, ForeignKey('project_characters.id', ondelete='CASCADE'), nullable=False)
    position_hint = Column(String(64), nullable=True, comment='left/center/right/background')
    action = Column(Text, nullable=True, comment='角色动作')
    expression = Column(String(64), nullable=True, comment='表情')
    is_main_focus = Column(Boolean, default=False, comment='是否主焦点')
    
    # 关系
    shot = relationship("Shot", back_populates="shot_characters")
    character = relationship("Character", back_populates="shot_characters")
    
    # 唯一约束
    __table_args__ = (
        UniqueConstraint('shot_id', 'character_id', name='uq_shot_character'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "shot_id": self.shot_id,
            "character_id": self.character_id,
            "position_hint": self.position_hint,
            "action": self.action,
            "expression": self.expression,
            "is_main_focus": self.is_main_focus,
        }


class ShotProp(ProjectBase):
    """
    镜头-道具关联表
    """
    __tablename__ = 'project_shot_props'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    shot_id = Column(Integer, ForeignKey('project_shots.id', ondelete='CASCADE'), nullable=False)
    prop_id = Column(Integer, ForeignKey('project_props.id', ondelete='CASCADE'), nullable=False)
    position_hint = Column(String(64), nullable=True, comment='位置提示')
    state = Column(Text, nullable=True, comment='道具状态描述')
    is_main_focus = Column(Boolean, default=False, comment='是否主焦点')
    
    # 关系
    shot = relationship("Shot", back_populates="shot_props")
    prop = relationship("Prop", back_populates="shot_props")
    
    # 唯一约束
    __table_args__ = (
        UniqueConstraint('shot_id', 'prop_id', name='uq_shot_prop'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "shot_id": self.shot_id,
            "prop_id": self.prop_id,
            "position_hint": self.position_hint,
            "state": self.state,
            "is_main_focus": self.is_main_focus,
        }


class SceneCharacter(ProjectBase):
    """
    场景-角色关联表
    """
    __tablename__ = 'project_scene_characters'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    scene_id = Column(Integer, ForeignKey('project_scenes.id', ondelete='CASCADE'), nullable=False)
    character_id = Column(Integer, ForeignKey('project_characters.id', ondelete='CASCADE'), nullable=False)
    role_in_scene = Column(Text, nullable=True, comment='角色在场景中的作用')
    
    # 关系
    scene = relationship("Scene", back_populates="scene_characters")
    character = relationship("Character", back_populates="scene_characters")
    
    # 唯一约束
    __table_args__ = (
        UniqueConstraint('scene_id', 'character_id', name='uq_scene_character'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "scene_id": self.scene_id,
            "character_id": self.character_id,
            "role_in_scene": self.role_in_scene,
        }


class CharacterRelation(ProjectBase):
    """
    角色关系表
    """
    __tablename__ = 'project_character_relations'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    character_id_1 = Column(Integer, ForeignKey('project_characters.id', ondelete='CASCADE'), nullable=False)
    character_id_2 = Column(Integer, ForeignKey('project_characters.id', ondelete='CASCADE'), nullable=False)
    relation_type = Column(String(64), nullable=True, comment='family/friend/lover/rival/enemy')
    relation_label = Column(String(128), nullable=True, comment='关系标签')
    description = Column(Text, nullable=True, comment='关系描述')
    is_bidirectional = Column(Boolean, default=True, comment='是否双向')
    
    # 关系
    project = relationship("Project", back_populates="character_relations")
    character_1 = relationship("Character", foreign_keys=[character_id_1])
    character_2 = relationship("Character", foreign_keys=[character_id_2])
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "character_id_1": self.character_id_1,
            "character_id_2": self.character_id_2,
            "relation_type": self.relation_type,
            "relation_label": self.relation_label,
            "description": self.description,
            "is_bidirectional": self.is_bidirectional,
        }


# ============================================================================
#                              素材层 (1张表)
# ============================================================================

class ProjectAsset(ProjectBase):
    """
    统一素材表
    
    统一管理所有类型素材：图片、视频、音频。通过 owner_type + owner_id 关联到各实体。
    """
    __tablename__ = 'project_assets'
    
    id = Column(String(64), primary_key=True, default=generate_uuid)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    owner_type = Column(String(32), nullable=False, comment='character/prop/scene/shot')
    owner_id = Column(Integer, nullable=False, comment='所属实体ID')
    asset_type = Column(String(20), nullable=False, comment='image/video/audio')
    asset_category = Column(String(32), nullable=True, comment='portrait/full_body/keyframe/dialogue...')
    view_type = Column(String(32), nullable=True, comment='视角类型 (front/side/back/aerial/...)')
    file_path = Column(Text, nullable=True, comment='本地文件路径')
    file_url = Column(Text, nullable=True, comment='远程URL')
    file_format = Column(String(20), nullable=True, comment='png/jpg/mp4/mp3')
    file_size = Column(Integer, nullable=True, comment='文件大小(bytes)')
    thumbnail_path = Column(Text, nullable=True, comment='缩略图路径 (兼容旧版)')
    # 多尺寸缩略图 (新版优化)
    thumbnail_blur = Column(Text, nullable=True, comment='8x8 blur base64 占位图')
    thumbnail_small = Column(Text, nullable=True, comment='100px 小缩略图路径')
    thumbnail_medium = Column(Text, nullable=True, comment='300px 中缩略图路径')
    thumbnail_large = Column(Text, nullable=True, comment='600px 大缩略图路径')
    width = Column(Integer, nullable=True, comment='宽度')
    height = Column(Integer, nullable=True, comment='高度')
    duration_ms = Column(Integer, nullable=True, comment='时长(毫秒)')
    generation_mode = Column(String(32), nullable=True, comment='txt2img/img2img/txt2video')
    model_id = Column(String(128), ForeignKey('generation_models.model_id', ondelete='SET NULL'), nullable=True, comment='使用的模型')
    prompt_used = Column(Text, nullable=True, comment='使用的提示词')
    negative_prompt = Column(Text, nullable=True, comment='负向提示词')
    generation_params_json = Column(Text, nullable=True, comment='生成参数 (JSON)')
    generation_time_ms = Column(Integer, nullable=True, comment='生成耗时')
    version = Column(Integer, default=1, comment='版本号')
    is_current = Column(Boolean, default=True, comment='是否当前版本')
    parent_id = Column(String(64), nullable=True, comment='父版本ID')
    status = Column(String(20), default='pending', comment='pending/generating/completed/failed')
    error_message = Column(Text, nullable=True, comment='错误信息')
    metadata_json = Column(Text, nullable=True, comment='扩展元数据 (JSON)')
    tags_json = Column(Text, nullable=True, comment='标签 (JSON)')
    created_by = Column(String(100), nullable=True, comment='创建者')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    project = relationship("Project", back_populates="assets")
    generation_model = relationship("GenerationModel")
    
    # 索引
    __table_args__ = (
        Index('idx_project_assets_project', 'project_id'),
        Index('idx_project_assets_owner', 'owner_type', 'owner_id'),
        Index('idx_project_assets_type', 'asset_type', 'asset_category'),
        Index('idx_project_assets_status', 'status'),
        Index('idx_project_assets_current', 'is_current'),
        Index('idx_project_assets_model', 'model_id'),
    )
    
    @property
    def generation_params(self) -> Optional[Dict]:
        if self.generation_params_json:
            try:
                return json.loads(self.generation_params_json)
            except:
                return None
        return None
    
    @generation_params.setter
    def generation_params(self, value: Dict):
        self.generation_params_json = json.dumps(value) if value else None
    
    @property
    def extra_metadata(self) -> Optional[Dict]:
        if self.metadata_json:
            try:
                return json.loads(self.metadata_json)
            except:
                return None
        return None
    
    @extra_metadata.setter
    def extra_metadata(self, value: Dict):
        self.metadata_json = json.dumps(value) if value else None
    
    @property
    def tags(self) -> List[str]:
        if self.tags_json:
            try:
                return json.loads(self.tags_json)
            except:
                return []
        return []
    
    @tags.setter
    def tags(self, value: List[str]):
        self.tags_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "owner_type": self.owner_type,
            "owner_id": self.owner_id,
            "asset_type": self.asset_type,
            "asset_category": self.asset_category,
            "view_type": self.view_type,
            "file_path": self.file_path,
            "file_url": self.file_url,
            "file_format": self.file_format,
            "file_size": self.file_size,
            "thumbnail_path": self.thumbnail_path,
            "thumbnails": {
                "blur": self.thumbnail_blur,
                "small": self.thumbnail_small,
                "medium": self.thumbnail_medium,
                "large": self.thumbnail_large,
            },
            "width": self.width,
            "height": self.height,
            "duration_ms": self.duration_ms,
            "generation_mode": self.generation_mode,
            "model_id": self.model_id,
            "prompt_used": self.prompt_used,
            "negative_prompt": self.negative_prompt,
            "generation_params": self.generation_params,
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


# ============================================================================
#                              模型层 (1张表)
# ============================================================================

class GenerationModel(ProjectBase):
    """
    生成模型记录表
    
    记录所有可用的 AI 生成模型信息，供素材生成时选择和追溯。
    """
    __tablename__ = 'generation_models'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    model_id = Column(String(128), unique=True, nullable=False, comment='模型唯一标识 (如: flux-pro-v1.1)')
    name = Column(String(128), nullable=False, comment='模型显示名称')
    provider = Column(String(64), nullable=False, comment='服务商 (fal/replicate/comfyui/local)')
    model_type = Column(String(32), nullable=False, comment='模型类型 (txt2img/img2img/txt2video/tts/...)')
    version = Column(String(64), nullable=True, comment='模型版本号')
    api_endpoint = Column(Text, nullable=True, comment='API 端点地址')
    base_model = Column(String(128), nullable=True, comment='基础模型 (如: SDXL/SD1.5/Flux)')
    capabilities_json = Column(Text, nullable=True, comment='能力描述 (JSON): {"max_resolution": 2048, "supports_lora": true}')
    default_params_json = Column(Text, nullable=True, comment='默认参数 (JSON): {"steps": 30, "cfg_scale": 7.5}')
    supported_aspect_ratios = Column(Text, nullable=True, comment='支持的宽高比 (JSON): ["1:1", "16:9", "9:16"]')
    max_resolution = Column(Integer, nullable=True, comment='最大分辨率')
    avg_generation_time_ms = Column(Integer, nullable=True, comment='平均生成时间(毫秒)')
    cost_per_generation = Column(Numeric(10, 4), nullable=True, comment='每次生成成本(USD)')
    quality_score = Column(Numeric(3, 2), nullable=True, comment='质量评分 (0-5)')
    speed_score = Column(Numeric(3, 2), nullable=True, comment='速度评分 (0-5)')
    is_available = Column(Boolean, default=True, comment='是否可用')
    is_default = Column(Boolean, default=False, comment='是否为默认模型')
    priority = Column(Integer, default=0, comment='优先级（越高越优先）')
    usage_count = Column(Integer, default=0, comment='使用次数统计')
    success_rate = Column(Numeric(5, 2), nullable=True, comment='成功率(%)')
    last_used_at = Column(DateTime, nullable=True, comment='最后使用时间')
    tags_json = Column(Text, nullable=True, comment='标签 (JSON): ["anime", "realistic", "fast"]')
    notes = Column(Text, nullable=True, comment='备注说明')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 索引
    __table_args__ = (
        Index('idx_models_provider', 'provider'),
        Index('idx_models_type', 'model_type'),
        Index('idx_models_available', 'is_available', 'is_default'),
    )
    
    @property
    def capabilities(self) -> Optional[Dict]:
        if self.capabilities_json:
            try:
                return json.loads(self.capabilities_json)
            except:
                return None
        return None
    
    @capabilities.setter
    def capabilities(self, value: Dict):
        self.capabilities_json = json.dumps(value) if value else None
    
    @property
    def default_params(self) -> Optional[Dict]:
        if self.default_params_json:
            try:
                return json.loads(self.default_params_json)
            except:
                return None
        return None
    
    @default_params.setter
    def default_params(self, value: Dict):
        self.default_params_json = json.dumps(value) if value else None
    
    @property
    def aspect_ratios(self) -> List[str]:
        if self.supported_aspect_ratios:
            try:
                return json.loads(self.supported_aspect_ratios)
            except:
                return []
        return []
    
    @aspect_ratios.setter
    def aspect_ratios(self, value: List[str]):
        self.supported_aspect_ratios = json.dumps(value) if value else None
    
    @property
    def tags(self) -> List[str]:
        if self.tags_json:
            try:
                return json.loads(self.tags_json)
            except:
                return []
        return []
    
    @tags.setter
    def tags(self, value: List[str]):
        self.tags_json = json.dumps(value) if value else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "model_id": self.model_id,
            "name": self.name,
            "provider": self.provider,
            "model_type": self.model_type,
            "version": self.version,
            "api_endpoint": self.api_endpoint,
            "base_model": self.base_model,
            "capabilities": self.capabilities,
            "default_params": self.default_params,
            "supported_aspect_ratios": self.aspect_ratios,
            "max_resolution": self.max_resolution,
            "avg_generation_time_ms": self.avg_generation_time_ms,
            "cost_per_generation": float(self.cost_per_generation) if self.cost_per_generation else None,
            "quality_score": float(self.quality_score) if self.quality_score else None,
            "speed_score": float(self.speed_score) if self.speed_score else None,
            "is_available": self.is_available,
            "is_default": self.is_default,
            "priority": self.priority,
            "usage_count": self.usage_count,
            "success_rate": float(self.success_rate) if self.success_rate else None,
            "last_used_at": self.last_used_at.isoformat() if self.last_used_at else None,
            "tags": self.tags,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ============================================================================
#                              任务队列层 (2张表)
# ============================================================================

class TaskQueue(ProjectBase):
    """
    任务队列表
    
    用于管理图片、视频、音频生成任务的队列
    """
    __tablename__ = 'task_queue'
    
    id = Column(String(64), primary_key=True, default=generate_uuid)
    task_type = Column(String(32), nullable=False, comment='任务类型: image/video/audio')
    task_subtype = Column(String(32), nullable=True, comment='子类型: txt2img/img2img/txt2video等')
    priority = Column(Integer, default=5, comment='优先级1-10，越小越优先')
    status = Column(String(20), default='pending', comment='状态: pending/queued/running/completed/failed/cancelled')
    
    # 关联信息
    project_id = Column(String(64), nullable=True, index=True, comment='关联项目ID')
    entity_type = Column(String(32), nullable=True, comment='实体类型: character/scene/shot')
    entity_id = Column(Integer, nullable=True, comment='实体ID')
    
    # 任务参数与结果
    input_params = Column(Text, nullable=True, comment='输入参数 (JSON)')
    output_result = Column(Text, nullable=True, comment='输出结果 (JSON)')
    
    # 重试机制
    retry_count = Column(Integer, default=0, comment='已重试次数')
    max_retries = Column(Integer, default=3, comment='最大重试次数')
    
    # 时间追踪
    created_at = Column(DateTime, default=datetime.utcnow)
    queued_at = Column(DateTime, nullable=True, comment='进入队列时间')
    started_at = Column(DateTime, nullable=True, comment='开始执行时间')
    completed_at = Column(DateTime, nullable=True, comment='完成时间')
    
    # 错误信息
    error_message = Column(Text, nullable=True)
    
    # 批次信息
    batch_id = Column(String(64), nullable=True, index=True, comment='批次ID')
    batch_index = Column(Integer, nullable=True, comment='批次内序号')
    
    # 索引
    __table_args__ = (
        Index('idx_task_queue_status', 'status'),
        Index('idx_task_queue_type_status', 'task_type', 'status'),
        Index('idx_task_queue_priority', 'priority', 'created_at'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "task_type": self.task_type,
            "task_subtype": self.task_subtype,
            "priority": self.priority,
            "status": self.status,
            "project_id": self.project_id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "input_params": json.loads(self.input_params) if self.input_params else None,
            "output_result": json.loads(self.output_result) if self.output_result else None,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "batch_id": self.batch_id,
            "batch_index": self.batch_index,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "queued_at": self.queued_at.isoformat() if self.queued_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "error_message": self.error_message,
        }


class TaskBatch(ProjectBase):
    """
    任务批次表
    
    用于管理批量任务
    """
    __tablename__ = 'task_batches'
    
    id = Column(String(64), primary_key=True, default=generate_uuid)
    name = Column(String(256), nullable=True, comment='批次名称')
    batch_type = Column(String(32), nullable=True, comment='批次类型: image_batch/video_batch')
    project_id = Column(String(64), nullable=True, index=True, comment='关联项目ID')
    
    # 统计
    total_count = Column(Integer, default=0, comment='总任务数')
    pending_count = Column(Integer, default=0, comment='待执行数')
    running_count = Column(Integer, default=0, comment='执行中数')
    completed_count = Column(Integer, default=0, comment='已完成数')
    failed_count = Column(Integer, default=0, comment='失败数')
    
    status = Column(String(20), default='pending', comment='状态: pending/running/completed/partial/cancelled')
    
    # 时间追踪
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True, comment='开始时间')
    completed_at = Column(DateTime, nullable=True, comment='完成时间')
    
    # 配置
    config_json = Column(Text, nullable=True, comment='批次配置 (JSON)')
    
    def to_dict(self) -> Dict[str, Any]:
        total = self.total_count or 0
        completed = self.completed_count or 0
        return {
            "id": self.id,
            "name": self.name,
            "batch_type": self.batch_type,
            "project_id": self.project_id,
            "status": self.status,
            "progress": {
                "total": total,
                "pending": self.pending_count or 0,
                "running": self.running_count or 0,
                "completed": completed,
                "failed": self.failed_count or 0,
                "percentage": round(completed / total * 100) if total > 0 else 0,
            },
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


# ============================================================================
#                              系统配置层 (1张表)
# ============================================================================

class SystemSettings(ProjectBase):
    """
    系统配置表
    
    存储全局系统配置，如 API Key、默认模型、默认参数等。
    使用 Key-Value 形式存储，支持分组管理。
    
    配置分组 (category):
    - api: API 相关配置 (api_key, api_base_url)
    - llm: LLM 模型配置 (current_model, temperature)
    - image: 图片生成配置 (default_model, default_size)
    - video: 视频生成配置 (default_model, default_duration)
    - system: 系统配置 (language, theme)
    """
    __tablename__ = 'system_settings'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(String(128), unique=True, nullable=False, comment='配置键名')
    value = Column(Text, nullable=True, comment='配置值')
    value_type = Column(String(32), default='string', comment='值类型: string/int/float/bool/json')
    category = Column(String(64), default='system', comment='配置分组: api/llm/image/video/system')
    label = Column(String(256), nullable=True, comment='显示标签（中文）')
    description = Column(Text, nullable=True, comment='配置说明')
    is_secret = Column(Boolean, default=False, comment='是否敏感信息（前端显示时隐藏）')
    is_editable = Column(Boolean, default=True, comment='是否可编辑')
    sort_order = Column(Integer, default=0, comment='排序顺序')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 索引
    __table_args__ = (
        Index('idx_system_settings_category', 'category'),
        Index('idx_system_settings_key', 'key'),
    )
    
    def get_typed_value(self) -> Any:
        """获取类型转换后的值"""
        if self.value is None:
            return None
        
        try:
            if self.value_type == 'int':
                return int(self.value)
            elif self.value_type == 'float':
                return float(self.value)
            elif self.value_type == 'bool':
                return self.value.lower() in ('true', '1', 'yes')
            elif self.value_type == 'json':
                return json.loads(self.value)
            else:
                return self.value
        except:
            return self.value
    
    def set_typed_value(self, value: Any) -> None:
        """设置值并自动转换类型"""
        if value is None:
            self.value = None
        elif isinstance(value, bool):
            self.value = 'true' if value else 'false'
            self.value_type = 'bool'
        elif isinstance(value, int):
            self.value = str(value)
            self.value_type = 'int'
        elif isinstance(value, float):
            self.value = str(value)
            self.value_type = 'float'
        elif isinstance(value, (dict, list)):
            self.value = json.dumps(value, ensure_ascii=False)
            self.value_type = 'json'
        else:
            self.value = str(value)
            self.value_type = 'string'
    
    def to_dict(self, hide_secret: bool = True) -> Dict[str, Any]:
        """转换为字典，可选隐藏敏感值"""
        value = self.get_typed_value()
        
        # 如果是敏感信息且需要隐藏，只显示部分
        if hide_secret and self.is_secret and value:
            if isinstance(value, str) and len(value) > 8:
                value = value[:4] + '****' + value[-4:]
            else:
                value = '****'
        
        return {
            "id": self.id,
            "key": self.key,
            "value": value,
            "value_type": self.value_type,
            "category": self.category,
            "label": self.label,
            "description": self.description,
            "is_secret": self.is_secret,
            "is_editable": self.is_editable,
            "sort_order": self.sort_order,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ============================================================================
#                              剪辑草稿层 (1张表)
# ============================================================================

class EditorDraft(ProjectBase):
    """
    剪辑草稿索引表
    
    实际工程内容存储在 JSON 文件中，此表仅作索引和元数据存储。
    文件路径: drafts/editor/{project_uuid}/{draft_id}.json
    
    类似剪映的工程文件机制：
    - 首次进入草稿时初始化
    - 后续操作实时保存到 JSON 文件
    """
    __tablename__ = 'editor_drafts'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    draft_id = Column(String(36), unique=True, nullable=False, default=generate_uuid, comment='草稿 UUID')
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), nullable=False, comment='所属项目')
    name = Column(String(255), nullable=True, comment='草稿名称')
    file_path = Column(String(512), nullable=False, comment='JSON 工程文件相对路径')
    
    # 元数据（从 JSON 文件同步，用于列表展示）
    version = Column(Integer, default=1, comment='工程版本号')
    duration_ms = Column(Integer, default=0, comment='总时长(毫秒)')
    clip_count = Column(Integer, default=0, comment='片段数量')
    
    # 画布设置（便于快速查询）
    aspect_ratio = Column(String(16), default='16:9', comment='画面比例')
    resolution_width = Column(Integer, default=1920, comment='分辨率宽')
    resolution_height = Column(Integer, default=1080, comment='分辨率高')
    frame_rate = Column(Integer, default=30, comment='帧率')
    
    # 状态
    is_active = Column(Boolean, default=True, comment='是否激活（软删除标记）')
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联
    project = relationship("Project", backref="editor_drafts")
    
    # 索引
    __table_args__ = (
        Index('idx_editor_drafts_project', 'project_id'),
        Index('idx_editor_drafts_active', 'is_active'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "draft_id": self.draft_id,
            "project_id": self.project_id,
            "name": self.name,
            "file_path": self.file_path,
            "version": self.version,
            "duration_ms": self.duration_ms,
            "clip_count": self.clip_count,
            "aspect_ratio": self.aspect_ratio,
            "resolution_width": self.resolution_width,
            "resolution_height": self.resolution_height,
            "frame_rate": self.frame_rate,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ============================================================================
#                              项目日志层 (1张表)
# ============================================================================

class ProjectLog(ProjectBase):
    """
    项目日志持久化表
    
    存储项目分析过程中的日志，支持退出后再进入时恢复查看。
    每条日志记录包含消息内容、级别和时间戳。
    """
    __tablename__ = 'project_logs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String(64), nullable=False, index=True, comment='项目 UUID')
    message = Column(Text, nullable=False, comment='日志消息内容')
    level = Column(String(20), default='info', comment='日志级别: info/warning/error/success/token')
    created_at = Column(DateTime, default=datetime.utcnow, comment='创建时间')
    
    # 索引
    __table_args__ = (
        Index('idx_project_logs_project_created', 'project_id', 'created_at'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "project_id": self.project_id,
            "message": self.message,
            "level": self.level,
            "timestamp": self.created_at.isoformat() if self.created_at else None,
        }


# ============================================================================
#                              数据库管理器
# ============================================================================

def _get_data_dir() -> Path:
    """
    获取数据目录路径
    
    支持以下优先级:
    1. 环境变量 DATA_DIR
    2. 打包环境: 当前工作目录下的 data
    3. 开发环境: 项目根目录下的 data
    """
    import sys
    import os
    
    # 优先使用环境变量
    data_dir = os.environ.get('DATA_DIR')
    if data_dir:
        return Path(data_dir)
    
    # 检查是否是打包环境
    is_frozen = getattr(sys, 'frozen', False)
    
    if is_frozen:
        # 打包环境：使用当前工作目录
        return Path.cwd() / "data"
    else:
        # 开发环境：使用项目根目录
        return Path(__file__).parent.parent.parent / "data"


class ProjectDatabase:
    """
    项目数据库管理器
    
    用于管理 SQLite 数据库连接和操作
    """
    
    @staticmethod
    def get_default_db_path() -> Path:
        """获取默认数据库路径（支持打包环境）"""
        return _get_data_dir() / "project.db"
    
    def __init__(self, db_path: Optional[str] = None):
        """
        初始化数据库管理器
        
        Args:
            db_path: 数据库文件路径，默认为 data/project.db
        """
        self.db_path = Path(db_path) if db_path else self.get_default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 创建数据库引擎
        # 使用 QueuePool 支持多线程环境，避免 SQLite "bad parameter" 错误
        self.engine = create_engine(
            f"sqlite:///{self.db_path}",
            connect_args={"check_same_thread": False},
            poolclass=QueuePool,
            pool_size=5,           # 连接池大小
            max_overflow=10,       # 最大溢出连接数
            pool_pre_ping=True,    # 检查连接是否有效
            echo=False
        )
        
        # 启用外键约束
        @event.listens_for(self.engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
        
        # 导入 TTS 模型，确保它们在 create_all 之前注册到 metadata
        # 注意：TTS 模型也继承自 ProjectBase，需要在这里导入才能创建表
        try:
            from backend.doubao_tts_v2.tts_db_models import (
                TTSSession, TTSDialogueItem, TTSVoiceMapping
            )
        except ImportError:
            pass  # TTS 模块可能不存在，忽略
        
        # 创建所有表
        ProjectBase.metadata.create_all(self.engine)
        
        # 自动迁移：添加缺失的列
        self._migrate_add_missing_columns()
        
        # 创建会话工厂
        self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
    
    def _migrate_add_missing_columns(self):
        """自动迁移：检查并添加缺失的列"""
        from sqlalchemy import inspect, text
        
        inspector = inspect(self.engine)
        
        # 定义需要检查的表和列
        migrations = {
            'project_assets': [
                ('thumbnail_blur', 'TEXT'),
                ('thumbnail_small', 'TEXT'),
                ('thumbnail_medium', 'TEXT'),
                ('thumbnail_large', 'TEXT'),
            ],
        }
        
        with self.engine.connect() as conn:
            for table_name, columns in migrations.items():
                # 检查表是否存在
                if table_name not in inspector.get_table_names():
                    continue
                
                # 获取现有列
                existing_columns = {col['name'] for col in inspector.get_columns(table_name)}
                
                # 添加缺失的列
                for col_name, col_type in columns:
                    if col_name not in existing_columns:
                        try:
                            conn.execute(text(f'ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}'))
                            conn.commit()
                            print(f'[DB Migration] Added column {table_name}.{col_name}')
                        except Exception as e:
                            print(f'[DB Migration] Failed to add {table_name}.{col_name}: {e}')
    
    def get_session(self) -> Session:
        """获取数据库会话"""
        return self.SessionLocal()
    
    def close(self):
        """关闭数据库连接"""
        self.engine.dispose()
    
    def init_default_models(self):
        """初始化默认的生成模型"""
        session = self.get_session()
        try:
            # 检查是否已有模型
            existing = session.query(GenerationModel).first()
            if existing:
                return
            
            # 添加默认模型
            default_models = [
                GenerationModel(
                    model_id='fal-ai/flux-pro/v1.1',
                    name='Flux Pro 1.1',
                    provider='fal',
                    model_type='txt2img',
                    base_model='Flux',
                    is_default=True,
                    is_available=True,
                ),
                GenerationModel(
                    model_id='fal-ai/flux/dev',
                    name='Flux Dev',
                    provider='fal',
                    model_type='txt2img',
                    base_model='Flux',
                    is_available=True,
                ),
                GenerationModel(
                    model_id='fal-ai/kling-video/v1.6/pro',
                    name='Kling 1.6 Pro',
                    provider='fal',
                    model_type='txt2video',
                    base_model='Kling',
                    is_default=True,
                    is_available=True,
                ),
                GenerationModel(
                    model_id='fal-ai/f5-tts',
                    name='F5 TTS',
                    provider='fal',
                    model_type='tts',
                    base_model='F5',
                    is_default=True,
                    is_available=True,
                ),
            ]
            
            for model in default_models:
                session.add(model)
            
            session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    # 内置风格模版数据（硬编码）
    BUILTIN_STYLE_TEMPLATES = [
        {
            'name': '国风仙侠',
            'category': 'anime',
            'description': '二次元国风仙侠风格（国漫赛璐璐+轻厚涂融合，干净利落线稿，边缘锐利清晰，柔和日光高键光，明快高饱和配色，高清细节）',
            'image': 'https://ts-web.oss-cn-hongkong.aliyuncs.com/styles/%E5%9B%BD%E9%A3%8E%E4%BB%99%E4%BE%A0.jpg',
        },
        {
            'name': '日漫新海诚',
            'category': 'anime',
            'description': '日漫新海诚风格（写实细腻的现代风格，高细节刻画与干净线稿，冷暖对比明显，体积光、边缘高光，电影级构图与景深，8k超高清，高质量）',
            'image': 'https://ts-web.oss-cn-hongkong.aliyuncs.com/styles/%E6%97%A5%E6%BC%AB%E6%96%B0%E6%B5%B7%E8%AF%9A.jpg',
        },
        {
            'name': '宫崎骏',
            'category': 'anime',
            'description': '宫崎骏风格（温暖柔和的色彩，细腻且充满想象力的奇幻风格，治愈系氛围，高清高质量）',
            'image': 'https://ts-web.oss-cn-hongkong.aliyuncs.com/styles/%E5%AE%AB%E5%B4%8E%E9%AA%8F.jpg',
        },
        {
            'name': '赛璐璐',
            'category': 'anime',
            'description': '赛璐璐风格（干净利落的线条，柔和的光影，明快的配色，适合表现清新可爱的画面）',
            'image': 'https://ts-web.oss-cn-hongkong.aliyuncs.com/styles/%E8%B5%9B%E7%92%90%E7%92%90.jpg',
        },
        {
            'name': '奇幻卡通',
            'category': 'anime',
            'description': '奇幻卡通风格（明亮高饱和配色，夸张想象力的奇幻风格，圆润造型与简洁线条，柔和体积光与梦幻氛围，轻松幽默气质，高清细节）',
            'image': 'https://ts-web.oss-cn-hongkong.aliyuncs.com/styles/%E5%A5%87%E5%B9%BB%E5%8D%A1%E9%80%9A.jpg',
        },
        {
            'name': '日漫异世界',
            'category': 'anime',
            'description': '日漫异世界风格（典型日系动画线稿与清晰描边，奇幻中世纪魔法风格，冷暖对比光影，电影感构图，高清高质量）',
            'image': 'https://ts-web.oss-cn-hongkong.aliyuncs.com/styles/%E6%97%A5%E6%BC%AB%E5%BC%82%E4%B8%96%E7%95%8C.jpg',
        },
        {
            'name': '韩漫都市',
            'category': 'comic',
            'description': '韩漫都市风格（韩系网漫质感，线条干净利落，偏写实比例，柔和渐变上色与高光阴影塑形，清晰质感，高清）',
            'image': 'https://ts-web.oss-cn-hongkong.aliyuncs.com/styles/%E9%9F%A9%E6%BC%AB%E9%83%BD%E5%B8%82.jpg',
        },
        {
            'name': '都市动漫',
            'category': 'anime',
            'description': '都市动漫风格（现代日常二次元风格，干净线稿与清爽配色，柔和自然光，画面明快、节奏轻松，轻电影感构图，高清细节）',
            'image': 'https://ts-web.oss-cn-hongkong.aliyuncs.com/styles/%E9%83%BD%E5%B8%82%E5%8A%A8%E6%BC%AB.jpg',
        },
        {
            'name': '校园日漫',
            'category': 'anime',
            'description': '校园日漫风格（日系动画风格，简洁线条，青春活力与轻松幽默氛围，高清）',
            'image': 'https://ts-web.oss-cn-hongkong.aliyuncs.com/styles/%E6%A0%A1%E5%9B%AD%E6%97%A5%E6%BC%AB.jpg',
        },
    ]
    
    def init_default_style_templates(self):
        """
        初始化默认的风格模版
        
        检测机制：逐个检查内置模版是否存在，不存在则创建。
        即使用户删除了某些内置模版，重启后也会自动恢复。
        """
        session = self.get_session()
        created_count = 0
        
        try:
            for style_data in self.BUILTIN_STYLE_TEMPLATES:
                name = style_data.get('name')
                if not name:
                    continue
                
                # 检查该模版是否已存在（按名称查找）
                existing = session.query(StyleTemplate).filter(
                    StyleTemplate.name == name
                ).first()
                
                if existing:
                    # 模版已存在，跳过（不更新，保留用户可能的修改）
                    continue
                
                # 创建新的内置模版
                # description 同时作为 style_prompt 使用
                template = StyleTemplate(
                    name=name,
                    category=style_data.get('category', 'anime'),
                    description=style_data.get('description'),
                    style_prompt=style_data.get('description'),
                    negative_prompt='low quality, blurry, distorted, deformed',
                    preview_image_path=style_data.get('image'),
                    is_builtin=True,
                    is_public=True,
                    usage_count=0,
                )
                session.add(template)
                created_count += 1
            
            if created_count > 0:
                session.commit()
                print(f"[OK] 已初始化 {created_count} 个内置风格模版")
            
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    # 内置系统配置数据
    BUILTIN_SYSTEM_SETTINGS = [
        # API 配置
        {
            'key': 'api_key',
            'value': '',  # 不要硬编码真实的 API Key，打包后会泄露
            'value_type': 'string',
            'category': 'api',
            'label': 'API Key',
            'description': '统一 API 密钥，用于访问所有 AI 服务（请在设置中配置）',
            'is_secret': True,
            'sort_order': 1,
        },
        {
            'key': 'api_base_url',
            'value': 'https://ark.cn-beijing.volces.com/api/v3',
            'value_type': 'string',
            'category': 'api',
            'label': 'API 基础地址',
            'description': 'API 服务的基础 URL',
            'is_secret': False,
            'sort_order': 2,
        },
        # LLM 配置
        {
            'key': 'llm_model',
            'value': 'doubao-seed-2-0-pro-260215',
            'value_type': 'string',
            'category': 'llm',
            'label': '当前 LLM 模型',
            'description': '默认使用的大语言模型',
            'is_secret': False,
            'sort_order': 1,
        },
        {
            'key': 'llm_temperature',
            'value': '0.7',
            'value_type': 'float',
            'category': 'llm',
            'label': 'LLM 温度',
            'description': '模型输出的随机性 (0-1)',
            'is_secret': False,
            'sort_order': 2,
        },
        {
            'key': 'llm_max_tokens',
            'value': '60000',
            'value_type': 'int',
            'category': 'llm',
            'label': '最大 Token 数',
            'description': '单次请求的最大 Token 数量',
            'is_secret': False,
            'sort_order': 3,
        },
        {
            'key': 'llm_available_models',
            'value': '["gpt-5-nano", "gpt-5-mini", "claude-sonnet-4-5-20250929", "doubao-seed-2-0-pro-260215", "doubao-seed-1-8-251228"]',
            'value_type': 'json',
            'category': 'llm',
            'label': '可用模型列表',
            'description': '可选择的 LLM 模型',
            'is_secret': False,
            'is_editable': False,
            'sort_order': 4,
        },
        # 注意: 图片和视频模型配置不在这里，因为模型需要代码修改才能添加
        # 这些配置保留在各自的 provider config.py 文件中
        
        # 文件路径配置
        {
            'key': 'output_base_dir',
            'value': 'output',
            'value_type': 'string',
            'category': 'path',
            'label': '主输出目录',
            'description': '所有输出文件的根目录（相对于项目根目录）',
            'is_secret': False,
            'sort_order': 1,
        },
        {
            'key': 'temp_download_dir',
            'value': '/tmp/novel_split_downloads',
            'value_type': 'string',
            'category': 'path',
            'label': '下载临时目录',
            'description': '媒体下载时的临时存放目录',
            'is_secret': False,
            'sort_order': 2,
        },
        {
            'key': 'processed_dir',
            'value': 'output/processed',
            'value_type': 'string',
            'category': 'path',
            'label': '处理后文件目录',
            'description': '媒体处理完成后的输出目录',
            'is_secret': False,
            'sort_order': 3,
        },
        {
            'key': 'temp_processing_dir',
            'value': 'output/temp',
            'value_type': 'string',
            'category': 'path',
            'label': '处理临时目录',
            'description': '媒体处理时的临时文件目录',
            'is_secret': False,
            'sort_order': 4,
        },
        {
            'key': 'data_dir',
            'value': 'data',
            'value_type': 'string',
            'category': 'path',
            'label': '数据目录',
            'description': '数据库和配置文件存放目录',
            'is_secret': False,
            'sort_order': 5,
        },
    ]
    
    def init_default_system_settings(self):
        """
        初始化默认的系统配置
        
        检测机制：逐个检查配置是否存在，不存在则创建。
        已存在的配置不会被覆盖，保留用户修改。
        """
        session = self.get_session()
        created_count = 0
        
        try:
            for setting_data in self.BUILTIN_SYSTEM_SETTINGS:
                key = setting_data.get('key')
                if not key:
                    continue
                
                # 检查该配置是否已存在
                existing = session.query(SystemSettings).filter(
                    SystemSettings.key == key
                ).first()
                
                if existing:
                    # 配置已存在，跳过
                    continue
                
                # 创建新的配置项
                setting = SystemSettings(
                    key=key,
                    value=setting_data.get('value'),
                    value_type=setting_data.get('value_type', 'string'),
                    category=setting_data.get('category', 'system'),
                    label=setting_data.get('label'),
                    description=setting_data.get('description'),
                    is_secret=setting_data.get('is_secret', False),
                    is_editable=setting_data.get('is_editable', True),
                    sort_order=setting_data.get('sort_order', 0),
                )
                session.add(setting)
                created_count += 1
            
            if created_count > 0:
                session.commit()
                print(f"[OK] 已初始化 {created_count} 个系统配置项")
            
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()


# 全局数据库实例
_project_db_instance: Optional[ProjectDatabase] = None


def get_project_database() -> ProjectDatabase:
    """获取全局项目数据库实例"""
    global _project_db_instance
    if _project_db_instance is None:
        _project_db_instance = ProjectDatabase()
        # 初始化默认数据
        _project_db_instance.init_default_models()
        _project_db_instance.init_default_style_templates()
        _project_db_instance.init_default_system_settings()
    return _project_db_instance


def get_project_db_session() -> Session:
    """获取项目数据库会话（用于 FastAPI 依赖注入）"""
    db = get_project_database()
    session = db.get_session()
    try:
        yield session
    finally:
        session.close()


# ============================================================================
#                              导出
# ============================================================================

__all__ = [
    # Base
    'ProjectBase',
    
    # 公共库
    'StyleTemplate',
    'PublicCharacter',
    'PublicProp',
    'PublicScene',
    
    # 项目层
    'Project',
    'ProjectMeta',
    'StyleAnchor',
    
    # 实体层
    'Character',
    'Prop',
    'Scene',
    'Shot',
    
    # 关联层
    'ShotCharacter',
    'ShotProp',
    'SceneCharacter',
    'CharacterRelation',
    
    # 素材层
    'ProjectAsset',
    
    # 模型层
    'GenerationModel',
    
    # 任务队列层
    'TaskQueue',
    'TaskBatch',
    
    # 系统配置层
    'SystemSettings',
    
    # 剪辑草稿层
    'EditorDraft',
    
    # 数据库管理
    'ProjectDatabase',
    'get_project_database',
    'get_project_db_session',
    
    # 工具函数
    'generate_uuid',
]
