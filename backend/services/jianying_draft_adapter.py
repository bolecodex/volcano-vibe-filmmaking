# -*- coding: utf-8 -*-
"""
剪映草稿适配器

核心职责：
1. 封装 pyJianYingDraft 的操作
2. 剪映格式 ↔ 简化视图 转换
3. 提供 CRUD 操作接口

使用方式：
    adapter = JianyingDraftAdapter(draft_folder="/path/to/drafts")
    
    # 加载或创建草稿
    view = adapter.load_or_create(project_id, project_name, shot_assets)
    
    # 操作片段
    view = adapter.add_clip(draft_id, clip_data)
    view = adapter.remove_clip(draft_id, clip_id)
    view = adapter.reorder_clips(draft_id, clip_ids)
    
    # 导出到剪映
    path = adapter.export_to_jianying(draft_id, jianying_folder)
"""

import os
import json
import shutil
import uuid
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

from backend.models.jianying_draft_models import (
    CanvasConfig,
    SimplifiedClip,
    SimplifiedSubtitle,
    SimplifiedAudio,
    SimplifiedDraftView,
)

from backend.pyJianYingDraft import (
    DraftFolder,
    ScriptFile,
    TrackType,
    VideoMaterial,
    AudioMaterial,
    VideoSegment,
    TextSegment,
    Timerange,
    ClipSettings,
    TextStyle,
)

logger = logging.getLogger(__name__)

# 时间常量
SEC = 1_000_000  # 1秒 = 1,000,000 微秒
DEFAULT_IMAGE_DURATION = 5 * SEC  # 图片默认5秒

# 草稿路径占位符
DRAFT_PATH_PLACEHOLDER = "##_draftpath_placeholder_0E685133-18CE-45ED-8CB8-2904A212EC80_##"


class JianyingDraftAdapter:
    """
    剪映草稿适配器
    
    连接前端与 pyJianYingDraft，提供简化的操作接口。
    """
    
    def __init__(self, draft_folder: str):
        """
        初始化适配器
        
        Args:
            draft_folder: 草稿存储根目录（内部工作目录，非剪映目录）
        """
        self.draft_folder = Path(draft_folder)
        self.draft_folder.mkdir(parents=True, exist_ok=True)
        
        # 草稿缓存 {draft_id: ScriptFile}
        self._draft_cache: Dict[str, ScriptFile] = {}
        
        logger.info(f"📁 剪映草稿适配器初始化，工作目录: {self.draft_folder}")
    
    # ========================================================================
    #                              草稿管理
    # ========================================================================
    
    def load_or_create(
        self,
        project_id: str,
        project_name: str,
        shot_assets: Optional[List[Dict[str, Any]]] = None,
        canvas: Optional[CanvasConfig] = None,
    ) -> SimplifiedDraftView:
        """
        加载已有草稿或从项目创建新草稿
        
        Args:
            project_id: 项目 ID
            project_name: 项目名称
            shot_assets: 镜头素材列表（创建新草稿时使用）
            canvas: 画布配置
            
        Returns:
            简化草稿视图
        """
        draft_id = f"draft_{project_id}"
        draft_path = self.draft_folder / draft_id
        draft_content_path = draft_path / "draft_content.json"
        
        # 检查是否存在
        if draft_content_path.exists():
            logger.info(f"📖 加载已有草稿: {draft_id}")
            return self._load_draft(draft_id)
        
        # 创建新草稿
        logger.info(f"🆕 创建新草稿: {draft_id}")
        return self._create_draft(
            draft_id=draft_id,
            project_id=project_id,
            project_name=project_name,
            shot_assets=shot_assets or [],
            canvas=canvas or CanvasConfig(),
        )
    
    def _create_draft(
        self,
        draft_id: str,
        project_id: str,
        project_name: str,
        shot_assets: List[Dict[str, Any]],
        canvas: CanvasConfig,
    ) -> SimplifiedDraftView:
        """创建新草稿"""
        draft_path = self.draft_folder / draft_id
        draft_path.mkdir(parents=True, exist_ok=True)
        
        # 创建媒体目录
        (draft_path / "media" / "images").mkdir(parents=True, exist_ok=True)
        (draft_path / "media" / "videos").mkdir(parents=True, exist_ok=True)
        
        # 使用 pyJianYingDraft 创建草稿
        folder = DraftFolder(str(self.draft_folder))
        script = folder.create_draft(
            draft_id,
            width=canvas.width,
            height=canvas.height,
            fps=canvas.fps,
            allow_replace=True,
        )
        
        # 添加视频轨道
        script.add_track(TrackType.video, "main_video")
        
        # 添加镜头素材
        clips = []
        current_time = 0
        
        for asset in shot_assets:
            if not asset.get('source_path') and not asset.get('file_path'):
                continue
            
            source_path = asset.get('source_path') or asset.get('file_path')
            if not os.path.exists(source_path):
                logger.warning(f"⚠️ 素材文件不存在: {source_path}")
                continue
            
            # 复制素材到草稿目录
            asset_type = asset.get('type') or asset.get('asset_type', 'image')
            copied_path = self._copy_media_to_draft(draft_id, source_path, asset_type)
            
            # 确定时长
            duration = asset.get('duration')
            if duration:
                duration_us = int(duration * SEC) if duration < 1000 else int(duration)
            else:
                duration_us = DEFAULT_IMAGE_DURATION
            
            # 创建素材和片段
            try:
                material = VideoMaterial(source_path)
                material.path = copied_path
                
                segment = VideoSegment(
                    material,
                    Timerange(current_time, duration_us),
                    clip_settings=ClipSettings(),
                )
                
                script.add_segment(segment, "main_video")
                
                # 记录片段信息
                clips.append(SimplifiedClip(
                    id=segment.segment_id,
                    material_id=material.material_id,
                    type=asset_type,
                    start_time=current_time,
                    duration=duration_us,
                    thumbnail_url=asset.get('thumbnail_url', ''),
                    source_path=source_path,
                    shot_id=asset.get('shot_id'),
                    scene_id=asset.get('scene_id'),
                    shot_number=asset.get('shot_number'),
                ))
                
                current_time += duration_us
                
            except Exception as e:
                logger.error(f"❌ 添加素材失败: {source_path}, 错误: {e}")
                continue
        
        # 保存草稿
        script.save()
        self._draft_cache[draft_id] = script
        
        # 保存元数据（包括 clip 的额外信息）
        clip_metadata = {}
        for clip in clips:
            clip_metadata[clip.id] = {
                'shot_id': clip.shot_id,
                'scene_id': clip.scene_id,
                'shot_number': clip.shot_number,
                'thumbnail_url': clip.thumbnail_url,
                'source_path': clip.source_path,
            }
        
        self._save_draft_metadata(draft_id, {
            'project_id': project_id,
            'project_name': project_name,
            'created_at': datetime.now().isoformat(),
            'updated_at': datetime.now().isoformat(),
            'clips': clip_metadata,
        })
        
        return SimplifiedDraftView(
            draft_id=draft_id,
            draft_name=project_name,
            draft_path=str(draft_path),
            canvas=canvas,
            clips=clips,
            subtitles=[],
            audios=[],
            total_duration=current_time,
            clip_count=len(clips),
            created_at=datetime.now().isoformat(),
            updated_at=datetime.now().isoformat(),
            project_id=project_id,
        )
    
    def _load_draft(self, draft_id: str) -> SimplifiedDraftView:
        """从文件加载草稿"""
        draft_path = self.draft_folder / draft_id
        content_path = draft_path / "draft_content.json"
        metadata_path = draft_path / "draft_metadata.json"
        
        # 加载草稿内容
        with open(content_path, 'r', encoding='utf-8') as f:
            content = json.load(f)
        
        # 加载元数据
        metadata = {}
        if metadata_path.exists():
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
        
        # 转换为简化视图
        return self._content_to_view(draft_id, content, metadata)
    
    def _content_to_view(
        self,
        draft_id: str,
        content: Dict[str, Any],
        metadata: Dict[str, Any],
    ) -> SimplifiedDraftView:
        """将剪映原生格式转换为简化视图"""
        draft_path = self.draft_folder / draft_id
        
        # 解析画布配置
        canvas_config = content.get('canvas_config', {})
        canvas = CanvasConfig(
            width=canvas_config.get('width', 1920),
            height=canvas_config.get('height', 1080),
            fps=content.get('fps', 30),
            aspect_ratio=canvas_config.get('ratio', '16:9'),
        )
        
        # 解析素材映射
        materials = content.get('materials', {})
        video_materials = {v['id']: v for v in materials.get('videos', [])}
        
        # 解析片段
        clips = []
        total_duration = 0
        
        for track in content.get('tracks', []):
            track_type = track.get('type', '')
            if track_type != 'video':
                continue
            
            for seg in track.get('segments', []):
                material_id = seg.get('material_id', '')
                material = video_materials.get(material_id, {})
                
                target_range = seg.get('target_timerange', {})
                start_time = target_range.get('start', 0)
                duration = target_range.get('duration', 0)
                
                # 判断类型
                material_type = material.get('material_type', 'video')
                clip_type = 'image' if material_type == 'photo' else 'video'
                
                # 解析路径
                source_path = material.get('path', '')
                if source_path.startswith(DRAFT_PATH_PLACEHOLDER):
                    source_path = source_path.replace(
                        DRAFT_PATH_PLACEHOLDER,
                        str(draft_path)
                    )
                
                # 从元数据中恢复 clip 额外信息
                seg_id = seg.get('id', str(uuid.uuid4()))
                clip_meta = metadata.get('clips', {}).get(seg_id, {})
                
                clips.append(SimplifiedClip(
                    id=seg_id,
                    material_id=material_id,
                    type=clip_type,
                    start_time=start_time,
                    duration=duration,
                    thumbnail_url=clip_meta.get('thumbnail_url', metadata.get('thumbnails', {}).get(material_id, '')),
                    source_path=clip_meta.get('source_path', source_path),
                    shot_id=clip_meta.get('shot_id'),
                    scene_id=clip_meta.get('scene_id'),
                    shot_number=clip_meta.get('shot_number'),
                    speed=1.0,
                    volume=material.get('volume', 1.0),
                ))
                
                total_duration = max(total_duration, start_time + duration)
        
        # 按 start_time 排序
        clips.sort(key=lambda c: c.start_time)
        
        return SimplifiedDraftView(
            draft_id=draft_id,
            draft_name=metadata.get('project_name', draft_id),
            draft_path=str(draft_path),
            canvas=canvas,
            clips=clips,
            subtitles=[],
            audios=[],
            total_duration=total_duration,
            clip_count=len(clips),
            created_at=metadata.get('created_at', ''),
            updated_at=metadata.get('updated_at', ''),
            project_id=metadata.get('project_id'),
        )
    
    # ========================================================================
    #                              片段操作
    # ========================================================================
    
    def add_clip(
        self,
        draft_id: str,
        source_path: str,
        clip_type: str,
        duration: Optional[int] = None,
        insert_index: int = -1,
        shot_id: Optional[int] = None,
        scene_id: Optional[int] = None,
        shot_number: Optional[int] = None,
        thumbnail_url: Optional[str] = None,
    ) -> SimplifiedDraftView:
        """
        添加片段
        
        Args:
            draft_id: 草稿 ID
            source_path: 源文件路径
            clip_type: 类型 ('image' 或 'video')
            duration: 持续时间（微秒），图片必填
            insert_index: 插入位置，-1 表示末尾
            shot_id: 关联的镜头 ID
            scene_id: 关联的场景 ID
            shot_number: 镜头序号
            thumbnail_url: 缩略图 URL
            
        Returns:
            更新后的简化视图
        """
        # 加载当前草稿内容
        draft_path = self.draft_folder / draft_id
        content_path = draft_path / "draft_content.json"
        
        with open(content_path, 'r', encoding='utf-8') as f:
            content = json.load(f)
        
        # 复制素材到草稿目录
        copied_path = self._copy_media_to_draft(draft_id, source_path, clip_type)
        
        # 确定时长
        if duration is None:
            if clip_type == 'image':
                duration = DEFAULT_IMAGE_DURATION
            else:
                # 尝试获取视频时长
                duration = self._get_video_duration(source_path) or DEFAULT_IMAGE_DURATION
        
        # 创建新素材
        material_id = str(uuid.uuid4())
        new_material = {
            'id': material_id,
            'path': copied_path,
            'duration': duration,
            'width': 1920,
            'height': 1080,
            'material_type': 'photo' if clip_type == 'image' else 'video',
            'material_name': os.path.basename(source_path),
        }
        
        # 添加素材
        if 'videos' not in content['materials']:
            content['materials']['videos'] = []
        content['materials']['videos'].append(new_material)
        
        # 找到视频轨道
        video_track = None
        for track in content['tracks']:
            if track.get('type') == 'video':
                video_track = track
                break
        
        if not video_track:
            raise ValueError(f"草稿 {draft_id} 没有视频轨道")
        
        # 计算插入位置和时间
        segments = video_track.get('segments', [])
        segments.sort(key=lambda s: s.get('target_timerange', {}).get('start', 0))
        
        if insert_index < 0 or insert_index >= len(segments):
            # 插入末尾
            if segments:
                last_seg = segments[-1]
                last_range = last_seg.get('target_timerange', {})
                start_time = last_range.get('start', 0) + last_range.get('duration', 0)
            else:
                start_time = 0
            insert_index = len(segments)
        else:
            # 插入指定位置
            start_time = segments[insert_index].get('target_timerange', {}).get('start', 0)
            # 后续片段需要后移
            shift_amount = duration
            for i in range(insert_index, len(segments)):
                old_range = segments[i].get('target_timerange', {})
                segments[i]['target_timerange'] = {
                    'start': old_range.get('start', 0) + shift_amount,
                    'duration': old_range.get('duration', 0),
                }
        
        # 创建新片段
        segment_id = str(uuid.uuid4())
        new_segment = {
            'id': segment_id,
            'material_id': material_id,
            'target_timerange': {
                'start': start_time,
                'duration': duration,
            },
            'source_timerange': {
                'start': 0,
                'duration': duration,
            },
            'extra_material_refs': [],
        }
        
        # 插入片段
        segments.insert(insert_index, new_segment)
        video_track['segments'] = segments
        
        # 更新总时长
        total_duration = 0
        for seg in segments:
            seg_range = seg.get('target_timerange', {})
            end = seg_range.get('start', 0) + seg_range.get('duration', 0)
            total_duration = max(total_duration, end)
        content['duration'] = total_duration
        
        # 保存
        with open(content_path, 'w', encoding='utf-8') as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        
        self._update_metadata_timestamp(draft_id)
        
        # 保存缩略图映射
        if thumbnail_url:
            self._save_thumbnail_mapping(draft_id, material_id, thumbnail_url)
        
        return self._load_draft(draft_id)
    
    def remove_clip(self, draft_id: str, clip_id: str) -> SimplifiedDraftView:
        """
        删除片段
        
        Args:
            draft_id: 草稿 ID
            clip_id: 片段 ID
            
        Returns:
            更新后的简化视图
        """
        draft_path = self.draft_folder / draft_id
        content_path = draft_path / "draft_content.json"
        
        with open(content_path, 'r', encoding='utf-8') as f:
            content = json.load(f)
        
        # 找到并删除片段
        removed_duration = 0
        removed_start = 0
        
        for track in content['tracks']:
            if track.get('type') != 'video':
                continue
            
            segments = track.get('segments', [])
            new_segments = []
            
            for seg in segments:
                if seg.get('id') == clip_id:
                    removed_duration = seg.get('target_timerange', {}).get('duration', 0)
                    removed_start = seg.get('target_timerange', {}).get('start', 0)
                else:
                    new_segments.append(seg)
            
            track['segments'] = new_segments
        
        # 重新计算后续片段的时间
        if removed_duration > 0:
            for track in content['tracks']:
                if track.get('type') != 'video':
                    continue
                
                for seg in track.get('segments', []):
                    seg_range = seg.get('target_timerange', {})
                    if seg_range.get('start', 0) > removed_start:
                        seg['target_timerange']['start'] = seg_range['start'] - removed_duration
        
        # 更新总时长
        total_duration = 0
        for track in content['tracks']:
            for seg in track.get('segments', []):
                seg_range = seg.get('target_timerange', {})
                end = seg_range.get('start', 0) + seg_range.get('duration', 0)
                total_duration = max(total_duration, end)
        content['duration'] = total_duration
        
        # 保存
        with open(content_path, 'w', encoding='utf-8') as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        
        self._update_metadata_timestamp(draft_id)
        
        return self._load_draft(draft_id)
    
    def update_clip(
        self,
        draft_id: str,
        clip_id: str,
        duration: Optional[int] = None,
        speed: Optional[float] = None,
        volume: Optional[float] = None,
    ) -> SimplifiedDraftView:
        """
        更新片段属性
        
        Args:
            draft_id: 草稿 ID
            clip_id: 片段 ID
            duration: 新时长（微秒）
            speed: 新速度
            volume: 新音量
            
        Returns:
            更新后的简化视图
        """
        draft_path = self.draft_folder / draft_id
        content_path = draft_path / "draft_content.json"
        
        with open(content_path, 'r', encoding='utf-8') as f:
            content = json.load(f)
        
        old_duration = 0
        new_duration = 0
        clip_start = 0
        
        # 找到并更新片段
        for track in content['tracks']:
            if track.get('type') != 'video':
                continue
            
            for seg in track.get('segments', []):
                if seg.get('id') == clip_id:
                    seg_range = seg.get('target_timerange', {})
                    old_duration = seg_range.get('duration', 0)
                    clip_start = seg_range.get('start', 0)
                    
                    if duration is not None:
                        seg['target_timerange']['duration'] = duration
                        new_duration = duration
                    else:
                        new_duration = old_duration
                    
                    # TODO: 处理 speed 和 volume
                    break
        
        # 如果时长改变，调整后续片段
        if duration is not None and old_duration != new_duration:
            duration_diff = new_duration - old_duration
            
            for track in content['tracks']:
                if track.get('type') != 'video':
                    continue
                
                for seg in track.get('segments', []):
                    seg_range = seg.get('target_timerange', {})
                    if seg_range.get('start', 0) > clip_start:
                        seg['target_timerange']['start'] = seg_range['start'] + duration_diff
        
        # 更新总时长
        total_duration = 0
        for track in content['tracks']:
            for seg in track.get('segments', []):
                seg_range = seg.get('target_timerange', {})
                end = seg_range.get('start', 0) + seg_range.get('duration', 0)
                total_duration = max(total_duration, end)
        content['duration'] = total_duration
        
        # 保存
        with open(content_path, 'w', encoding='utf-8') as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        
        self._update_metadata_timestamp(draft_id)
        
        return self._load_draft(draft_id)
    
    def reorder_clips(
        self,
        draft_id: str,
        clip_ids: List[str],
    ) -> SimplifiedDraftView:
        """
        重新排列片段顺序
        
        Args:
            draft_id: 草稿 ID
            clip_ids: 按新顺序排列的片段 ID 列表
            
        Returns:
            更新后的简化视图
        """
        draft_path = self.draft_folder / draft_id
        content_path = draft_path / "draft_content.json"
        
        with open(content_path, 'r', encoding='utf-8') as f:
            content = json.load(f)
        
        # 找到视频轨道
        for track in content['tracks']:
            if track.get('type') != 'video':
                continue
            
            segments = track.get('segments', [])
            seg_map = {seg['id']: seg for seg in segments}
            
            # 按新顺序重排
            new_segments = []
            current_time = 0
            
            for clip_id in clip_ids:
                if clip_id in seg_map:
                    seg = seg_map[clip_id]
                    duration = seg.get('target_timerange', {}).get('duration', 0)
                    seg['target_timerange']['start'] = current_time
                    new_segments.append(seg)
                    current_time += duration
            
            # 添加未在列表中的片段（保持原有顺序放在最后）
            for seg in segments:
                if seg['id'] not in clip_ids:
                    duration = seg.get('target_timerange', {}).get('duration', 0)
                    seg['target_timerange']['start'] = current_time
                    new_segments.append(seg)
                    current_time += duration
            
            track['segments'] = new_segments
        
        # 更新总时长
        content['duration'] = current_time
        
        # 保存
        with open(content_path, 'w', encoding='utf-8') as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        
        self._update_metadata_timestamp(draft_id)
        
        return self._load_draft(draft_id)
    
    # ========================================================================
    #                              导出
    # ========================================================================
    
    def export_to_jianying(
        self,
        draft_id: str,
        jianying_folder: str,
    ) -> Tuple[bool, str, str]:
        """
        导出草稿到剪映目录
        
        Args:
            draft_id: 草稿 ID
            jianying_folder: 剪映草稿目录
            
        Returns:
            (success, path, message)
        """
        draft_path = self.draft_folder / draft_id
        if not draft_path.exists():
            return False, "", f"草稿不存在: {draft_id}"
        
        # 生成导出名称
        metadata = self._load_metadata(draft_id)
        project_name = metadata.get('project_name', draft_id)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        export_name = f"{project_name}_{timestamp}"
        
        # 目标路径
        target_path = Path(jianying_folder) / export_name
        
        try:
            # 复制整个草稿目录
            shutil.copytree(draft_path, target_path, dirs_exist_ok=True)
            
            # 处理路径占位符
            content_path = target_path / "draft_content.json"
            if content_path.exists():
                with open(content_path, 'r', encoding='utf-8') as f:
                    content = json.load(f)
                
                # 替换占位符为实际路径
                content_str = json.dumps(content, ensure_ascii=False)
                content_str = content_str.replace(
                    DRAFT_PATH_PLACEHOLDER,
                    str(target_path)
                )
                content = json.loads(content_str)
                
                with open(content_path, 'w', encoding='utf-8') as f:
                    json.dump(content, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ 草稿导出成功: {target_path}")
            return True, str(target_path), "导出成功"
            
        except Exception as e:
            logger.error(f"❌ 草稿导出失败: {e}")
            return False, "", str(e)
    
    def get_draft_path(self, draft_id: str) -> str:
        """获取草稿文件夹路径"""
        return str(self.draft_folder / draft_id)
    
    # ========================================================================
    #                              辅助方法
    # ========================================================================
    
    def _copy_media_to_draft(
        self,
        draft_id: str,
        source_path: str,
        media_type: str,
    ) -> str:
        """复制媒体文件到草稿目录，返回占位符路径"""
        draft_path = self.draft_folder / draft_id
        
        # 确定子目录
        if media_type == 'image':
            subdir = 'images'
        elif media_type == 'audio':
            subdir = 'audios'
        else:
            subdir = 'videos'
        
        media_dir = draft_path / "media" / subdir
        media_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成唯一文件名
        original_name = os.path.basename(source_path)
        name, ext = os.path.splitext(original_name)
        unique_name = f"{uuid.uuid4().hex[:8]}_{name}{ext}"
        
        # 复制文件
        target_path = media_dir / unique_name
        if not target_path.exists():
            shutil.copy2(source_path, target_path)
        
        # 返回占位符路径
        return f"{DRAFT_PATH_PLACEHOLDER}/media/{subdir}/{unique_name}"
    
    def _save_draft_metadata(self, draft_id: str, metadata: Dict[str, Any]):
        """保存草稿元数据"""
        metadata_path = self.draft_folder / draft_id / "draft_metadata.json"
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    def _load_metadata(self, draft_id: str) -> Dict[str, Any]:
        """加载草稿元数据"""
        metadata_path = self.draft_folder / draft_id / "draft_metadata.json"
        if metadata_path.exists():
            with open(metadata_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def _update_metadata_timestamp(self, draft_id: str):
        """更新元数据时间戳"""
        metadata = self._load_metadata(draft_id)
        metadata['updated_at'] = datetime.now().isoformat()
        self._save_draft_metadata(draft_id, metadata)
    
    def _save_thumbnail_mapping(self, draft_id: str, material_id: str, thumbnail_url: str):
        """保存缩略图映射"""
        metadata = self._load_metadata(draft_id)
        if 'thumbnails' not in metadata:
            metadata['thumbnails'] = {}
        metadata['thumbnails'][material_id] = thumbnail_url
        self._save_draft_metadata(draft_id, metadata)
    
    def _get_video_duration(self, video_path: str) -> Optional[int]:
        """获取视频时长（微秒）"""
        try:
            import subprocess
            result = subprocess.run(
                [
                    'ffprobe', '-v', 'error',
                    '-show_entries', 'format=duration',
                    '-of', 'default=noprint_wrappers=1:nokey=1',
                    video_path
                ],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0 and result.stdout.strip():
                duration_sec = float(result.stdout.strip())
                return int(duration_sec * SEC)
        except Exception as e:
            logger.warning(f"获取视频时长失败: {e}")
        return None


# ============================================================================
#                              全局实例
# ============================================================================

_adapter_instance: Optional[JianyingDraftAdapter] = None


def get_jianying_draft_adapter() -> JianyingDraftAdapter:
    """获取剪映草稿适配器全局实例"""
    global _adapter_instance
    
    if _adapter_instance is None:
        # 使用默认路径
        from backend.services.settings_service import get_setting
        
        draft_folder = get_setting('jianying_working_dir')
        if not draft_folder:
            # 使用项目根目录下的 drafts 文件夹
            import os
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            draft_folder = os.path.join(project_root, 'drafts')
        
        _adapter_instance = JianyingDraftAdapter(draft_folder)
    
    return _adapter_instance


def set_jianying_draft_adapter(adapter: JianyingDraftAdapter):
    """设置剪映草稿适配器全局实例"""
    global _adapter_instance
    _adapter_instance = adapter


__all__ = [
    'JianyingDraftAdapter',
    'get_jianying_draft_adapter',
    'set_jianying_draft_adapter',
]
