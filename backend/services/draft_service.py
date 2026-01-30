# -*- coding: utf-8 -*-
"""
剪辑草稿服务

提供剪辑工程文件的持久化存储和管理。
类似剪映的工程文件机制：
- 首次进入草稿时初始化 JSON 工程文件
- 后续操作实时保存到文件
- 数据库仅存储索引和元数据

存储结构:
- drafts/editor/{project_uuid}/{draft_id}.json
"""

import os
import sys
import json
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, asdict
from pydantic import BaseModel, Field

from backend.models.project_db import (
    get_project_database,
    EditorDraft,
    Project,
    ProjectAsset,
    Shot,
    Scene,
)
from backend.db_tools.base_tools import resolve_project_id


# ============================================================================
#                              常量定义
# ============================================================================

# 草稿文件版本
DRAFT_FILE_VERSION = "1.0.0"

# 默认时长（微秒）
DEFAULT_IMAGE_DURATION_US = 5_000_000  # 5秒
DEFAULT_VIDEO_DURATION_US = 5_000_000  # 5秒（无法获取真实时长时）

# 每秒微秒数
MICROSECONDS_PER_SECOND = 1_000_000


# ============================================================================
#                              Pydantic 模型
# ============================================================================

class CanvasConfig(BaseModel):
    """画布配置"""
    aspectRatio: str = "16:9"
    width: int = 1920
    height: int = 1080
    frameRate: int = 30


class TimelineClip(BaseModel):
    """时间轴片段"""
    id: str
    assetId: str
    assetType: str  # 'image' | 'video'
    startTime: int  # 微秒
    duration: int   # 微秒
    thumbnailUrl: str = ""
    sourceUrl: str = ""
    shotId: int = 0
    sceneId: int = 0
    shotNumber: int = 0
    # 可选的高级属性
    inPoint: int = 0
    outPoint: int = 0
    speed: float = 1.0
    volume: float = 1.0


class TimelineState(BaseModel):
    """时间轴视图状态"""
    zoom: float = 1.0
    scrollX: int = 0
    lastCurrentTime: int = 0  # 微秒


class ExportConfig(BaseModel):
    """导出配置"""
    resolution: str = "1080p"
    format: str = "mp4"
    frameRate: int = 30
    includeAudio: bool = True


class DraftContent(BaseModel):
    """完整的草稿工程文件内容"""
    version: str = DRAFT_FILE_VERSION
    draftId: str
    projectId: str
    name: str = "未命名草稿"
    
    canvas: CanvasConfig = Field(default_factory=CanvasConfig)
    clips: List[TimelineClip] = Field(default_factory=list)
    subtitleTrack: List[dict] = Field(default_factory=list)
    audioTrack: List[dict] = Field(default_factory=list)
    timeline: TimelineState = Field(default_factory=TimelineState)
    exportConfig: ExportConfig = Field(default_factory=ExportConfig)
    
    createdAt: str = ""
    updatedAt: str = ""


class DraftInfo(BaseModel):
    """草稿列表信息（不含完整 clips）"""
    draftId: str
    projectId: str
    name: str
    durationMs: int = 0
    clipCount: int = 0
    aspectRatio: str = "16:9"
    resolutionWidth: int = 1920
    resolutionHeight: int = 1080
    frameRate: int = 30
    createdAt: str
    updatedAt: str


# ============================================================================
#                              工具函数
# ============================================================================

def _get_drafts_base_dir() -> Path:
    """
    获取草稿存储根目录
    
    支持以下优先级:
    1. 环境变量 DATA_DIR
    2. 打包环境: 当前工作目录下的 drafts
    3. 开发环境: 项目根目录下的 drafts
    """
    data_dir = os.environ.get('DATA_DIR')
    if data_dir:
        return Path(data_dir).parent / "drafts" / "editor"
    
    is_frozen = getattr(sys, 'frozen', False)
    
    if is_frozen:
        return Path.cwd() / "drafts" / "editor"
    else:
        return Path(__file__).parent.parent.parent / "drafts" / "editor"


def _generate_draft_id() -> str:
    """生成草稿 UUID"""
    return str(uuid.uuid4())


def _now_iso() -> str:
    """获取当前时间 ISO 格式"""
    return datetime.utcnow().isoformat() + "Z"


def _microseconds_to_milliseconds(us: int) -> int:
    """微秒转毫秒"""
    return us // 1000


def _seconds_to_microseconds(seconds: float) -> int:
    """秒转微秒"""
    return int(seconds * MICROSECONDS_PER_SECOND)


# ============================================================================
#                              草稿服务类
# ============================================================================

class DraftService:
    """
    剪辑草稿服务
    
    管理草稿的创建、读取、更新、删除。
    草稿内容存储在 JSON 文件，索引存储在数据库。
    """
    
    def __init__(self):
        self.base_dir = _get_drafts_base_dir()
    
    def _get_draft_dir(self, project_uuid: str) -> Path:
        """获取项目草稿目录"""
        return self.base_dir / project_uuid
    
    def _get_draft_path(self, project_uuid: str, draft_id: str) -> Path:
        """获取草稿文件路径"""
        return self._get_draft_dir(project_uuid) / f"{draft_id}.json"
    
    def _get_relative_path(self, project_uuid: str, draft_id: str) -> str:
        """获取相对路径（存储到数据库）"""
        return f"drafts/editor/{project_uuid}/{draft_id}.json"
    
    def _ensure_dir(self, project_uuid: str) -> None:
        """确保草稿目录存在"""
        draft_dir = self._get_draft_dir(project_uuid)
        draft_dir.mkdir(parents=True, exist_ok=True)
    
    def _load_file(self, project_uuid: str, draft_id: str) -> Optional[Dict[str, Any]]:
        """从文件加载草稿内容"""
        path = self._get_draft_path(project_uuid, draft_id)
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARN] 加载草稿文件失败: {e}")
            return None
    
    def _save_file(self, project_uuid: str, draft_id: str, data: Dict[str, Any]) -> bool:
        """保存草稿内容到文件"""
        try:
            self._ensure_dir(project_uuid)
            path = self._get_draft_path(project_uuid, draft_id)
            
            # 更新时间戳
            data["updatedAt"] = _now_iso()
            
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"[WARN] 保存草稿文件失败: {e}")
            return False
    
    def _delete_file(self, project_uuid: str, draft_id: str) -> bool:
        """删除草稿文件"""
        path = self._get_draft_path(project_uuid, draft_id)
        if path.exists():
            try:
                path.unlink()
                return True
            except Exception as e:
                print(f"[WARN] 删除草稿文件失败: {e}")
                return False
        return True
    
    # ========== 核心业务方法 ==========
    
    def get_or_create_draft(
        self,
        project_uuid: str,
        draft_id: Optional[str] = None,
        name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        获取或创建草稿
        
        首次进入剪辑页面时调用：
        - 如果 draft_id 存在，加载现有草稿
        - 如果不存在，基于项目镜头数据初始化新草稿
        
        Args:
            project_uuid: 项目 UUID
            draft_id: 草稿 ID（可选）
            name: 草稿名称（创建时使用）
            
        Returns:
            草稿完整内容
        """
        db = get_project_database()
        session = db.get_session()
        
        try:
            # 解析项目
            result = resolve_project_id(project_uuid)
            if not result:
                return {"error": "项目不存在"}
            
            db_project_id = result[0]
            project_name = result[1] if len(result) > 1 else "未命名项目"
            
            # 如果提供了 draft_id，尝试加载
            if draft_id:
                draft = session.query(EditorDraft).filter(
                    EditorDraft.draft_id == draft_id,
                    EditorDraft.is_active == True
                ).first()
                
                if draft:
                    content = self._load_file(project_uuid, draft_id)
                    if content:
                        return content
            
            # 查找该项目最新的激活草稿
            latest_draft = session.query(EditorDraft).filter(
                EditorDraft.project_id == db_project_id,
                EditorDraft.is_active == True
            ).order_by(EditorDraft.updated_at.desc()).first()
            
            if latest_draft:
                content = self._load_file(project_uuid, latest_draft.draft_id)
                if content:
                    return content
            
            # 不存在草稿，创建新的
            return self._create_new_draft(
                session=session,
                project_uuid=project_uuid,
                db_project_id=db_project_id,
                project_name=project_name,
                name=name
            )
            
        finally:
            session.close()
    
    def _create_new_draft(
        self,
        session,
        project_uuid: str,
        db_project_id: int,
        project_name: str,
        name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        创建新草稿
        
        从项目的镜头素材初始化 clips 数组
        """
        draft_id = _generate_draft_id()
        now = _now_iso()
        draft_name = name or f"{project_name} - 草稿"
        
        # 初始化 clips 从项目素材
        clips = self._init_clips_from_project(session, db_project_id)
        
        # 计算总时长和片段数
        total_duration_us = sum(clip.duration for clip in clips)
        total_duration_ms = _microseconds_to_milliseconds(total_duration_us)
        clip_count = len(clips)
        
        # 创建草稿内容
        content = DraftContent(
            version=DRAFT_FILE_VERSION,
            draftId=draft_id,
            projectId=project_uuid,
            name=draft_name,
            clips=clips,
            createdAt=now,
            updatedAt=now
        )
        
        content_dict = content.model_dump()
        
        # 保存到文件
        if not self._save_file(project_uuid, draft_id, content_dict):
            return {"error": "保存草稿文件失败"}
        
        # 创建数据库索引
        try:
            draft_record = EditorDraft(
                draft_id=draft_id,
                project_id=db_project_id,
                name=draft_name,
                file_path=self._get_relative_path(project_uuid, draft_id),
                version=1,
                duration_ms=total_duration_ms,
                clip_count=clip_count,
            )
            session.add(draft_record)
            session.commit()
        except Exception as e:
            session.rollback()
            # 删除已创建的文件
            self._delete_file(project_uuid, draft_id)
            return {"error": f"创建草稿记录失败: {e}"}
        
        print(f"[OK] 创建新草稿: {draft_name} ({draft_id}), {clip_count} 个片段")
        return content_dict
    
    def _init_clips_from_project(self, session, db_project_id: int) -> List[TimelineClip]:
        """
        从项目镜头素材初始化 clips
        
        读取 project_assets 表，生成初始时间轴片段
        """
        clips: List[TimelineClip] = []
        
        # 查询项目的所有镜头（按场景和镜头号排序）
        shots = session.query(Shot).join(Scene).filter(
            Scene.project_id == db_project_id
        ).order_by(Scene.scene_number, Shot.shot_number).all()
        
        if not shots:
            return clips
        
        # 查询所有当前素材
        shot_ids = [s.id for s in shots]
        assets = session.query(ProjectAsset).filter(
            ProjectAsset.entity_type == 'shot',
            ProjectAsset.entity_id.in_(shot_ids),
            ProjectAsset.is_current == True
        ).all()
        
        # 按镜头分组素材
        shot_assets_map: Dict[int, Dict[str, ProjectAsset]] = {}
        for asset in assets:
            if asset.entity_id not in shot_assets_map:
                shot_assets_map[asset.entity_id] = {}
            # 视频优先于图片
            if asset.asset_type == 'video':
                shot_assets_map[asset.entity_id]['video'] = asset
            elif asset.asset_type == 'image' and 'video' not in shot_assets_map[asset.entity_id]:
                shot_assets_map[asset.entity_id]['image'] = asset
        
        # 生成 clips
        current_start_time = 0
        
        for shot in shots:
            asset_info = shot_assets_map.get(shot.id)
            if not asset_info:
                continue
            
            # 优先使用视频
            asset = asset_info.get('video') or asset_info.get('image')
            if not asset:
                continue
            
            # 确定素材类型和时长
            asset_type = asset.asset_type
            if asset_type == 'video' and asset.duration_seconds:
                duration = _seconds_to_microseconds(asset.duration_seconds)
            elif asset_type == 'video':
                duration = DEFAULT_VIDEO_DURATION_US
            else:
                duration = DEFAULT_IMAGE_DURATION_US
            
            clip = TimelineClip(
                id=f"clip-{uuid.uuid4().hex[:12]}",
                assetId=asset.asset_id,
                assetType=asset_type,
                startTime=current_start_time,
                duration=duration,
                thumbnailUrl=asset.thumbnail_url or asset.file_url or "",
                sourceUrl=asset.file_url or asset.file_path or "",
                shotId=shot.id,
                sceneId=shot.scene_id,
                shotNumber=shot.shot_number,
                outPoint=duration
            )
            clips.append(clip)
            current_start_time += duration
        
        return clips
    
    def save_draft(
        self,
        draft_id: str,
        data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        保存草稿（实时更新）
        
        前端 debounce 后调用此接口
        
        Args:
            draft_id: 草稿 ID
            data: 要更新的草稿内容（部分或完整）
            
        Returns:
            更新结果
        """
        db = get_project_database()
        session = db.get_session()
        
        try:
            # 查找草稿记录
            draft = session.query(EditorDraft).filter(
                EditorDraft.draft_id == draft_id,
                EditorDraft.is_active == True
            ).first()
            
            if not draft:
                return {"success": False, "error": "草稿不存在"}
            
            # 获取项目 UUID
            project = session.query(Project).filter(Project.id == draft.project_id).first()
            if not project:
                return {"success": False, "error": "项目不存在"}
            
            project_uuid = project.project_id
            
            # 加载现有内容
            existing = self._load_file(project_uuid, draft_id)
            if not existing:
                return {"success": False, "error": "草稿文件不存在"}
            
            # 合并更新
            for key, value in data.items():
                if value is not None:
                    existing[key] = value
            
            # 保存文件
            if not self._save_file(project_uuid, draft_id, existing):
                return {"success": False, "error": "保存文件失败"}
            
            # 更新数据库元数据
            if "clips" in data:
                clips = data["clips"]
                draft.clip_count = len(clips)
                # 计算总时长
                total_duration_us = sum(c.get("duration", 0) for c in clips)
                draft.duration_ms = _microseconds_to_milliseconds(total_duration_us)
            
            if "name" in data:
                draft.name = data["name"]
            
            if "canvas" in data:
                canvas = data["canvas"]
                if "aspectRatio" in canvas:
                    draft.aspect_ratio = canvas["aspectRatio"]
                if "width" in canvas:
                    draft.resolution_width = canvas["width"]
                if "height" in canvas:
                    draft.resolution_height = canvas["height"]
                if "frameRate" in canvas:
                    draft.frame_rate = canvas["frameRate"]
            
            draft.version += 1
            session.commit()
            
            return {
                "success": True,
                "message": "草稿已保存",
                "version": draft.version,
                "updatedAt": existing.get("updatedAt")
            }
            
        except Exception as e:
            session.rollback()
            return {"success": False, "error": str(e)}
        finally:
            session.close()
    
    def load_draft(self, draft_id: str) -> Dict[str, Any]:
        """
        读取草稿完整内容
        
        Args:
            draft_id: 草稿 ID
            
        Returns:
            草稿完整内容或错误
        """
        db = get_project_database()
        session = db.get_session()
        
        try:
            draft = session.query(EditorDraft).filter(
                EditorDraft.draft_id == draft_id,
                EditorDraft.is_active == True
            ).first()
            
            if not draft:
                return {"error": "草稿不存在"}
            
            project = session.query(Project).filter(Project.id == draft.project_id).first()
            if not project:
                return {"error": "项目不存在"}
            
            content = self._load_file(project.project_id, draft_id)
            if not content:
                return {"error": "草稿文件不存在或已损坏"}
            
            return content
            
        finally:
            session.close()
    
    def list_project_drafts(self, project_uuid: str) -> List[DraftInfo]:
        """
        列出项目下所有草稿
        
        Args:
            project_uuid: 项目 UUID
            
        Returns:
            草稿信息列表
        """
        db = get_project_database()
        session = db.get_session()
        
        try:
            result = resolve_project_id(project_uuid)
            if not result:
                return []
            
            db_project_id = result[0]
            
            drafts = session.query(EditorDraft).filter(
                EditorDraft.project_id == db_project_id,
                EditorDraft.is_active == True
            ).order_by(EditorDraft.updated_at.desc()).all()
            
            return [
                DraftInfo(
                    draftId=d.draft_id,
                    projectId=project_uuid,
                    name=d.name or "未命名草稿",
                    durationMs=d.duration_ms or 0,
                    clipCount=d.clip_count or 0,
                    aspectRatio=d.aspect_ratio or "16:9",
                    resolutionWidth=d.resolution_width or 1920,
                    resolutionHeight=d.resolution_height or 1080,
                    frameRate=d.frame_rate or 30,
                    createdAt=d.created_at.isoformat() if d.created_at else "",
                    updatedAt=d.updated_at.isoformat() if d.updated_at else ""
                )
                for d in drafts
            ]
            
        finally:
            session.close()
    
    def delete_draft(self, draft_id: str) -> Dict[str, Any]:
        """
        删除草稿
        
        Args:
            draft_id: 草稿 ID
            
        Returns:
            删除结果
        """
        db = get_project_database()
        session = db.get_session()
        
        try:
            draft = session.query(EditorDraft).filter(
                EditorDraft.draft_id == draft_id
            ).first()
            
            if not draft:
                return {"success": False, "error": "草稿不存在"}
            
            project = session.query(Project).filter(Project.id == draft.project_id).first()
            if project:
                # 删除文件
                self._delete_file(project.project_id, draft_id)
            
            # 软删除数据库记录
            draft.is_active = False
            session.commit()
            
            return {"success": True, "message": "草稿已删除"}
            
        except Exception as e:
            session.rollback()
            return {"success": False, "error": str(e)}
        finally:
            session.close()
    
    def duplicate_draft(self, draft_id: str, new_name: Optional[str] = None) -> Dict[str, Any]:
        """
        复制草稿
        
        Args:
            draft_id: 原草稿 ID
            new_name: 新草稿名称
            
        Returns:
            新草稿内容
        """
        db = get_project_database()
        session = db.get_session()
        
        try:
            # 加载原草稿
            original = session.query(EditorDraft).filter(
                EditorDraft.draft_id == draft_id,
                EditorDraft.is_active == True
            ).first()
            
            if not original:
                return {"error": "原草稿不存在"}
            
            project = session.query(Project).filter(Project.id == original.project_id).first()
            if not project:
                return {"error": "项目不存在"}
            
            # 加载原内容
            original_content = self._load_file(project.project_id, draft_id)
            if not original_content:
                return {"error": "原草稿文件不存在"}
            
            # 创建新草稿
            new_draft_id = _generate_draft_id()
            now = _now_iso()
            
            new_content = original_content.copy()
            new_content["draftId"] = new_draft_id
            new_content["name"] = new_name or f"{original.name} (副本)"
            new_content["createdAt"] = now
            new_content["updatedAt"] = now
            new_content["version"] = DRAFT_FILE_VERSION
            
            # 保存新文件
            if not self._save_file(project.project_id, new_draft_id, new_content):
                return {"error": "保存新草稿文件失败"}
            
            # 创建数据库记录
            new_draft = EditorDraft(
                draft_id=new_draft_id,
                project_id=original.project_id,
                name=new_content["name"],
                file_path=self._get_relative_path(project.project_id, new_draft_id),
                version=1,
                duration_ms=original.duration_ms,
                clip_count=original.clip_count,
                aspect_ratio=original.aspect_ratio,
                resolution_width=original.resolution_width,
                resolution_height=original.resolution_height,
                frame_rate=original.frame_rate,
            )
            session.add(new_draft)
            session.commit()
            
            return new_content
            
        except Exception as e:
            session.rollback()
            return {"error": str(e)}
        finally:
            session.close()


# ============================================================================
#                              全局实例
# ============================================================================

_draft_service_instance: Optional[DraftService] = None


def get_draft_service() -> DraftService:
    """获取草稿服务全局实例"""
    global _draft_service_instance
    if _draft_service_instance is None:
        _draft_service_instance = DraftService()
    return _draft_service_instance
