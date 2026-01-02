"""
小说分析结果 SQLAlchemy ORM 模型定义

基于 docs/novel_analysis_sqlite_design.md 设计文档实现
"""
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path

from sqlalchemy import (
    create_engine, Column, Integer, String, Text, Float, DateTime,
    ForeignKey, Index, UniqueConstraint, Boolean, event
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, Session
from sqlalchemy.pool import StaticPool

Base = declarative_base()

# 导出 Base 以便其他模块使用
__all__ = ['Base', 'NovelAnalysis', 'Synopsis', 'Character', 'Scene', 'StoryboardScene', 
           'StoryboardShot', 'ShotCharacter', 'ShotDialogue', 'ShotImageHistory',
           'AnalysisDatabase', 'get_database', 'get_db_session']


# ============ 主表 ============

class NovelAnalysis(Base):
    """小说分析主表 - 存储分析任务的核心信息"""
    __tablename__ = 'novel_analyses'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(String(64), unique=True, nullable=False, comment='UUID，防重复导入')
    content_hash = Column(String(64), unique=True, nullable=True, comment='内容哈希，防重复分析')
    source_file = Column(String(512), nullable=True, comment='源文件路径')
    novel_content = Column(Text, nullable=True, comment='小说原文内容')
    content_length = Column(Integer, default=0, comment='内容长度')
    import_status = Column(String(32), default='imported', comment='导入状态: pending/importing/imported/failed')
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    synopsis = relationship("Synopsis", back_populates="analysis", uselist=False, cascade="all, delete-orphan")
    art_style = relationship("ArtStyle", back_populates="analysis", uselist=False, cascade="all, delete-orphan")
    highlights = relationship("Highlight", back_populates="analysis", cascade="all, delete-orphan")
    characters = relationship("Character", back_populates="analysis", cascade="all, delete-orphan")
    scenes = relationship("Scene", back_populates="analysis", cascade="all, delete-orphan")
    storyboard_scenes = relationship("StoryboardScene", back_populates="analysis", cascade="all, delete-orphan")
    import_logs = relationship("ImportLog", back_populates="analysis", cascade="all, delete-orphan")


# ============ Phase 1 分析结果层 ============

class Synopsis(Base):
    """概要信息表"""
    __tablename__ = 'synopses'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey('novel_analyses.id', ondelete='CASCADE'), unique=True, nullable=False)
    title = Column(String(256), nullable=True, comment='标题')
    genre = Column(String(128), nullable=True, comment='题材')
    summary = Column(Text, nullable=True, comment='摘要')
    core_conflict = Column(Text, nullable=True, comment='核心冲突')
    setting = Column(Text, nullable=True, comment='背景设定')
    tone = Column(String(128), nullable=True, comment='基调')
    target_audience = Column(String(256), nullable=True, comment='目标受众')
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关系
    analysis = relationship("NovelAnalysis", back_populates="synopsis")
    main_characters = relationship("SynopsisMainCharacter", back_populates="synopsis", cascade="all, delete-orphan")


class SynopsisMainCharacter(Base):
    """概要中的主要角色"""
    __tablename__ = 'synopsis_main_characters'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    synopsis_id = Column(Integer, ForeignKey('synopses.id', ondelete='CASCADE'), nullable=False)
    character_name = Column(String(128), nullable=False)
    
    # 关系
    synopsis = relationship("Synopsis", back_populates="main_characters")


class ArtStyle(Base):
    """美术风格表"""
    __tablename__ = 'art_styles'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey('novel_analyses.id', ondelete='CASCADE'), unique=True, nullable=False)
    matched_style_id = Column(Integer, nullable=True, comment='匹配的风格ID')
    matched_style_name = Column(String(128), nullable=True, comment='风格名称')
    matched_style_desc = Column(Text, nullable=True, comment='风格描述')
    matched_style_image = Column(String(512), nullable=True, comment='风格示例图片URL')
    match_reason = Column(Text, nullable=True, comment='匹配原因')
    match_confidence = Column(Float, nullable=True, comment='匹配置信度')
    base_style = Column(String(128), nullable=True, comment='基础画风')
    genre = Column(String(128), nullable=True, comment='题材')
    mood = Column(String(128), nullable=True, comment='情绪')
    era = Column(String(128), nullable=True, comment='时代')
    visual_direction = Column(String(128), nullable=True, comment='视觉方向')
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关系
    analysis = relationship("NovelAnalysis", back_populates="art_style")
    keywords = relationship("StyleKeyword", back_populates="art_style", cascade="all, delete-orphan")


class StyleKeyword(Base):
    """风格关键词"""
    __tablename__ = 'style_keywords'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    art_style_id = Column(Integer, ForeignKey('art_styles.id', ondelete='CASCADE'), nullable=False)
    keyword = Column(String(128), nullable=False)
    
    # 关系
    art_style = relationship("ArtStyle", back_populates="keywords")


class Highlight(Base):
    """亮点表"""
    __tablename__ = 'highlights'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey('novel_analyses.id', ondelete='CASCADE'), nullable=False)
    index = Column(Integer, nullable=False, comment='序号')
    title = Column(String(256), nullable=True, comment='标题')
    description = Column(Text, nullable=True, comment='描述')
    highlight_type = Column(String(64), nullable=True, comment='类型')
    scene_description = Column(Text, nullable=True, comment='场景描述')
    emotional_impact = Column(Text, nullable=True, comment='情感影响')
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关系
    analysis = relationship("NovelAnalysis", back_populates="highlights")
    key_elements = relationship("HighlightKeyElement", back_populates="highlight", cascade="all, delete-orphan")


class HighlightKeyElement(Base):
    """亮点关键元素"""
    __tablename__ = 'highlight_key_elements'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    highlight_id = Column(Integer, ForeignKey('highlights.id', ondelete='CASCADE'), nullable=False)
    element = Column(String(256), nullable=False)
    
    # 关系
    highlight = relationship("Highlight", back_populates="key_elements")


# ============ Phase 2 实体提取层 ============

class Character(Base):
    """角色表 - 支持绘画任务"""
    __tablename__ = 'characters'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey('novel_analyses.id', ondelete='CASCADE'), nullable=False)
    element_id = Column(String(64), nullable=True, comment='元素唯一ID')
    trans_id = Column(String(64), nullable=True, comment='传输ID')
    name = Column(String(128), nullable=False, comment='角色名')
    tone = Column(String(256), nullable=True, comment='语调/性格')
    style = Column(String(128), nullable=True, comment='绘画风格')
    gender = Column(String(32), nullable=True, comment='性别')
    age_group = Column(String(64), nullable=True, comment='年龄段')
    character_type = Column(String(64), nullable=True, comment='类型: human/non-human')
    prompt = Column(Text, nullable=True, comment='绘画提示词 ★')
    
    # 绘画状态追踪
    image_status = Column(String(32), default='pending', comment='pending/generating/completed/failed')
    front_image_url = Column(String(1024), nullable=True, comment='正面图片URL')
    front_image_path = Column(String(512), nullable=True, comment='本地图片路径')
    generation_params = Column(Text, nullable=True, comment='生成参数(JSON)')
    generated_at = Column(DateTime, nullable=True, comment='生成时间')
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    analysis = relationship("NovelAnalysis", back_populates="characters")
    
    # 索引
    __table_args__ = (
        Index('idx_characters_analysis', 'analysis_id'),
        Index('idx_characters_status', 'image_status'),
    )


class Scene(Base):
    """场景表 - 支持绘画任务"""
    __tablename__ = 'scenes'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey('novel_analyses.id', ondelete='CASCADE'), nullable=False)
    element_id = Column(String(64), nullable=True, comment='元素唯一ID')
    trans_id = Column(String(64), nullable=True, comment='传输ID')
    name = Column(String(256), nullable=False, comment='场景名')
    style = Column(String(128), nullable=True, comment='风格')
    prompt = Column(Text, nullable=True, comment='绘画提示词')
    
    # 绘画状态追踪
    image_status = Column(String(32), default='pending', comment='pending/generating/completed/failed')
    image_url = Column(String(1024), nullable=True, comment='图片URL')
    image_path = Column(String(512), nullable=True, comment='本地图片路径')
    generation_params = Column(Text, nullable=True, comment='生成参数(JSON)')
    generated_at = Column(DateTime, nullable=True, comment='生成时间')
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    analysis = relationship("NovelAnalysis", back_populates="scenes")
    
    # 索引
    __table_args__ = (
        Index('idx_scenes_analysis', 'analysis_id'),
        Index('idx_scenes_status', 'image_status'),
    )


# ============ Phase 4 分镜层 ============

class StoryboardScene(Base):
    """分镜场景表"""
    __tablename__ = 'storyboard_scenes'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey('novel_analyses.id', ondelete='CASCADE'), nullable=False)
    scene_id = Column(Integer, nullable=False, comment='场景序号')
    scene_name = Column(String(256), nullable=True, comment='场景名称')
    location = Column(Text, nullable=True, comment='地点描述')
    time_of_day = Column(String(64), nullable=True, comment='时间')
    description = Column(Text, nullable=True, comment='场景描述')
    atmosphere = Column(String(256), nullable=True, comment='氛围')
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关系
    analysis = relationship("NovelAnalysis", back_populates="storyboard_scenes")
    shots = relationship("StoryboardShot", back_populates="storyboard_scene", cascade="all, delete-orphan")


class StoryboardShot(Base):
    """分镜镜头表 - 支持图片和视频生成"""
    __tablename__ = 'storyboard_shots'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    storyboard_scene_id = Column(Integer, ForeignKey('storyboard_scenes.id', ondelete='CASCADE'), nullable=False)
    shot_number = Column(Integer, nullable=False, comment='镜头序号')
    shot_type = Column(String(64), nullable=True, comment='镜头类型')
    camera_angle = Column(String(64), nullable=True, comment='相机角度')
    camera_movement = Column(String(64), nullable=True, comment='相机运动')
    composition = Column(Text, nullable=True, comment='构图描述')
    image_prompt = Column(Text, nullable=True, comment='图片绘制提示词 ★')
    video_prompt = Column(Text, nullable=True, comment='视频生成提示词')
    
    # 图片生成状态
    image_status = Column(String(32), default='pending', comment='pending/generating/completed/failed')
    image_url = Column(String(1024), nullable=True, comment='图片URL')
    image_path = Column(String(512), nullable=True, comment='本地图片路径')
    
    # 视频生成状态
    video_status = Column(String(32), default='pending', comment='pending/generating/completed/failed')
    video_url = Column(String(1024), nullable=True, comment='视频URL')
    video_path = Column(String(512), nullable=True, comment='本地视频路径')
    
    generation_params = Column(Text, nullable=True, comment='生成参数(JSON)')
    generated_at = Column(DateTime, nullable=True, comment='生成完成时间')
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    storyboard_scene = relationship("StoryboardScene", back_populates="shots")
    characters = relationship("ShotCharacter", back_populates="shot", cascade="all, delete-orphan")
    dialogues = relationship("ShotDialogue", back_populates="shot", cascade="all, delete-orphan")
    image_history = relationship("ShotImageHistory", back_populates="shot", cascade="all, delete-orphan", order_by="desc(ShotImageHistory.version)")
    
    # 索引
    __table_args__ = (
        Index('idx_shots_status', 'image_status'),
        Index('idx_shots_video_status', 'video_status'),
    )


class ShotCharacter(Base):
    """镜头中的角色"""
    __tablename__ = 'shot_characters'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    shot_id = Column(Integer, ForeignKey('storyboard_shots.id', ondelete='CASCADE'), nullable=False)
    character_name = Column(String(128), nullable=False)
    character_id = Column(Integer, ForeignKey('characters.id', ondelete='SET NULL'), nullable=True)
    
    # 关系
    shot = relationship("StoryboardShot", back_populates="characters")


class ShotDialogue(Base):
    """镜头中的对白"""
    __tablename__ = 'shot_dialogues'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    shot_id = Column(Integer, ForeignKey('storyboard_shots.id', ondelete='CASCADE'), nullable=False)
    dialogue_type = Column(String(32), nullable=True, comment='narration/inner/dialogue')
    speaker = Column(String(128), nullable=True, comment='说话人')
    text = Column(Text, nullable=True, comment='对白内容')
    
    # 关系
    shot = relationship("StoryboardShot", back_populates="dialogues")


# ============ 分镜头图片历史记录表 ============

class ShotImageHistory(Base):
    """
    分镜头图片历史记录表
    
    保存每次分镜头图片生成的完整历史记录，支持版本管理和回退
    """
    __tablename__ = 'shot_image_history'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    shot_id = Column(Integer, ForeignKey('storyboard_shots.id', ondelete='CASCADE'), nullable=False)
    version = Column(Integer, nullable=False, comment='版本号，从1开始递增')
    is_current = Column(Boolean, default=False, comment='是否为当前使用的版本')
    
    # 图片信息
    image_url = Column(String(1024), nullable=True, comment='生成的图片URL')
    image_path = Column(String(512), nullable=True, comment='本地图片路径')
    image_thumbnail = Column(String(512), nullable=True, comment='缩略图路径')
    
    # 生成信息
    generation_type = Column(String(32), nullable=True, comment='生成类型: txt2img / img2img')
    generation_params = Column(Text, nullable=True, comment='生成参数(JSON): size, aspect_ratio等')
    reference_characters = Column(Text, nullable=True, comment='参考角色列表(JSON): img2img时使用的角色')
    prompt_used = Column(Text, nullable=True, comment='实际使用的提示词')
    
    # 状态信息
    status = Column(String(32), default='completed', comment='状态: completed/failed/deleted')
    error_message = Column(Text, nullable=True, comment='失败时的错误信息')
    file_size = Column(Integer, nullable=True, comment='文件大小(bytes)')
    image_width = Column(Integer, nullable=True, comment='图片宽度(pixels)')
    image_height = Column(Integer, nullable=True, comment='图片高度(pixels)')
    
    # 元数据
    created_by = Column(String(32), default='api', comment='创建来源: api/batch/manual')
    created_at = Column(DateTime, default=datetime.utcnow, comment='创建时间')
    note = Column(Text, nullable=True, comment='用户备注')
    
    # 关系
    shot = relationship("StoryboardShot", back_populates="image_history")
    
    # 索引
    __table_args__ = (
        Index('idx_shot_history_shot_id', 'shot_id'),
        Index('idx_shot_history_current', 'shot_id', 'is_current'),
        Index('idx_shot_history_created', 'created_at'),
        UniqueConstraint('shot_id', 'version', name='uq_shot_version'),
    )


# ============ 辅助追踪表 ============

class ImportLog(Base):
    """导入日志表"""
    __tablename__ = 'import_logs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey('novel_analyses.id', ondelete='CASCADE'), nullable=False)
    import_time = Column(DateTime, default=datetime.utcnow, comment='导入时间')
    source_json_path = Column(String(512), nullable=True, comment='源JSON路径')
    import_result = Column(String(32), nullable=True, comment='success/failed')
    error_message = Column(Text, nullable=True, comment='错误信息')
    phase_data = Column(Text, nullable=True, comment='各阶段原始JSON')
    
    # 关系
    analysis = relationship("NovelAnalysis", back_populates="import_logs")


class GenerationTask(Base):
    """生成任务表"""
    __tablename__ = 'generation_tasks'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey('novel_analyses.id', ondelete='CASCADE'), nullable=False)
    task_type = Column(String(32), nullable=False, comment='character/scene/shot')
    target_id = Column(Integer, nullable=False, comment='目标记录ID')
    status = Column(String(32), default='pending', comment='pending/running/completed/failed')
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)


# ============ 数据库管理器 ============

class AnalysisDatabase:
    """
    分析数据库管理器
    
    用于管理 SQLite 数据库连接和操作
    """
    
    DEFAULT_DB_PATH = Path(__file__).parent.parent.parent / "data" / "novel_analysis.db"
    
    def __init__(self, db_path: Optional[str] = None):
        """
        初始化数据库管理器
        
        Args:
            db_path: 数据库文件路径，默认为 data/novel_analysis.db
        """
        self.db_path = Path(db_path) if db_path else self.DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 创建数据库引擎
        self.engine = create_engine(
            f"sqlite:///{self.db_path}",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            echo=False  # 设为 True 可以看到 SQL 语句
        )
        
        # 启用外键约束
        @event.listens_for(self.engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
        
        # 导入素材相关模型以确保表被创建
        try:
            from .asset_db import Asset, AssetEntityLink, PromptTemplate
        except ImportError:
            pass  # 模块可能尚未创建
        
        # 创建所有表
        Base.metadata.create_all(self.engine)
        
        # 创建会话工厂
        self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
    
    def get_session(self) -> Session:
        """获取数据库会话"""
        return self.SessionLocal()
    
    def close(self):
        """关闭数据库连接"""
        self.engine.dispose()


# 全局数据库实例
_db_instance: Optional[AnalysisDatabase] = None


def get_database() -> AnalysisDatabase:
    """获取全局数据库实例"""
    global _db_instance
    if _db_instance is None:
        _db_instance = AnalysisDatabase()
    return _db_instance


def get_db_session() -> Session:
    """获取数据库会话（用于 FastAPI 依赖注入）"""
    db = get_database()
    session = db.get_session()
    try:
        yield session
    finally:
        session.close()

