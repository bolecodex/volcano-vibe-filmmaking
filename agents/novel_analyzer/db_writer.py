# -*- coding: utf-8 -*-
"""
[CHART] AnalysisDBWriter - 小说分析结果数据库写入器

将 NovelAnalyzer 的分析结果直接写入 SQLite 数据库，无需先生成 JSON 文件再导入。

功能:
- 阶段性写入：每个分析阶段完成后立即写入数据库
- 事务保护：每个阶段作为独立事务，失败不影响已完成阶段
- 断点恢复：基于数据库状态恢复未完成的分析任务
- 防重复：通过 analysis_id 和 content_hash 防止重复分析

使用示例:
    from agents.novel_analyzer.db_writer import AnalysisDBWriter
    
    writer = AnalysisDBWriter()
    
    # 创建分析记录
    db_id = writer.create_analysis(
        analysis_id="uuid-xxx",
        source_file="novel.txt",
        content="小说内容...",
    )
    
    # Phase 1 完成后写入
    writer.write_phase1_results(db_id, synopsis_data, style_data, highlights)
    
    # Phase 2 完成后写入
    writer.write_phase2_results(db_id, characters, scenes)
    
    # Phase 4 完成后写入
    writer.write_phase4_results(db_id, storyboard_data)
    
    # 标记完成
    writer.mark_completed(db_id)
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session


class AnalysisDBWriter:
    """
    小说分析结果数据库写入器
    
    将分析结果直接写入 SQLite 数据库，支持阶段性写入和断点恢复。
    """
    
    # 分析状态常量
    STATUS_ANALYZING = "analyzing"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"
    
    # 阶段状态常量
    PHASE_PENDING = "pending"
    PHASE_RUNNING = "running"
    PHASE_COMPLETED = "completed"
    PHASE_FAILED = "failed"
    
    def __init__(self, session: Optional[Session] = None):
        """
        初始化写入器
        
        Args:
            session: SQLAlchemy 会话（可选，不传则自动获取）
        """
        self._session = session
        self._own_session = False  # 是否自己创建的 session
    
    @property
    def session(self) -> Session:
        """获取数据库会话"""
        if self._session is None:
            from backend.models.analysis_db import get_database
            db = get_database()
            self._session = db.get_session()
            self._own_session = True
        return self._session
    
    def close(self):
        """关闭会话（仅当自己创建时）"""
        if self._own_session and self._session:
            self._session.close()
            self._session = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
    
    # ========================================================================
    # 工具方法
    # ========================================================================
    
    @staticmethod
    def compute_content_hash(content: str) -> str:
        """计算内容哈希值"""
        return hashlib.sha256(content.encode('utf-8')).hexdigest()[:32]
    
    # ========================================================================
    # 主记录管理
    # ========================================================================
    
    def create_analysis(
        self,
        analysis_id: str,
        source_file: Optional[str] = None,
        content: Optional[str] = None,
        content_hash: Optional[str] = None,
    ) -> int:
        """
        创建分析主记录
        
        如果已存在相同内容哈希的记录，会复用该记录（更新 analysis_id）。
        
        Args:
            analysis_id: 分析任务 UUID
            source_file: 源文件路径
            content: 小说内容
            content_hash: 内容哈希（可选，不传则自动计算）
            
        Returns:
            数据库记录 ID
        """
        from backend.models.analysis_db import NovelAnalysis
        
        # 计算内容哈希
        if content and not content_hash:
            content_hash = self.compute_content_hash(content)
        
        # 检查是否已存在相同内容哈希的记录
        if content_hash:
            existing = self.session.query(NovelAnalysis).filter(
                NovelAnalysis.content_hash == content_hash
            ).first()
            
            if existing:
                # 如果存在相同内容，更新 analysis_id 并重用
                existing.analysis_id = analysis_id
                existing.source_file = source_file or existing.source_file
                existing.import_status = self.STATUS_ANALYZING
                existing.updated_at = datetime.utcnow()
                self.session.commit()
                return existing.id
        
        # 创建新记录
        analysis = NovelAnalysis(
            analysis_id=analysis_id,
            source_file=source_file,
            novel_content=content,
            content_hash=content_hash,
            content_length=len(content) if content else 0,
            import_status=self.STATUS_ANALYZING,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        
        self.session.add(analysis)
        self.session.commit()
        
        return analysis.id
    
    def get_analysis_by_uuid(self, analysis_id: str) -> Optional[int]:
        """
        通过 UUID 获取分析记录 ID
        
        Args:
            analysis_id: 分析任务 UUID
            
        Returns:
            数据库记录 ID，不存在则返回 None
        """
        from backend.models.analysis_db import NovelAnalysis
        
        result = self.session.query(NovelAnalysis.id).filter(
            NovelAnalysis.analysis_id == analysis_id
        ).first()
        
        return result[0] if result else None
    
    def find_incomplete_analysis(
        self,
        source_file: Optional[str] = None,
        content_hash: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        查找未完成的分析任务
        
        Args:
            source_file: 源文件路径
            content_hash: 内容哈希
            
        Returns:
            未完成任务信息，不存在则返回 None
        """
        from backend.models.analysis_db import NovelAnalysis
        
        query = self.session.query(NovelAnalysis).filter(
            NovelAnalysis.import_status == self.STATUS_ANALYZING
        )
        
        if content_hash:
            query = query.filter(NovelAnalysis.content_hash == content_hash)
        elif source_file:
            query = query.filter(NovelAnalysis.source_file == source_file)
        else:
            return None
        
        analysis = query.first()
        
        if not analysis:
            return None
        
        # 检查各阶段完成状态
        completed_phases = []
        if analysis.synopsis:
            completed_phases.append("phase1")
        if analysis.characters:
            completed_phases.append("phase2")
        if analysis.storyboard_scenes:
            completed_phases.append("phase4")
        
        return {
            "db_id": analysis.id,
            "analysis_id": analysis.analysis_id,
            "source_file": analysis.source_file,
            "content_hash": analysis.content_hash,
            "completed_phases": completed_phases,
            "created_at": analysis.created_at.isoformat() if analysis.created_at else None,
        }
    
    def mark_completed(self, db_id: int):
        """
        标记分析任务完成
        
        Args:
            db_id: 数据库记录 ID
        """
        from backend.models.analysis_db import NovelAnalysis
        
        self.session.query(NovelAnalysis).filter(
            NovelAnalysis.id == db_id
        ).update({
            "import_status": self.STATUS_COMPLETED,
            "updated_at": datetime.utcnow(),
        })
        self.session.commit()
    
    def mark_failed(self, db_id: int, error_message: str):
        """
        标记分析任务失败
        
        Args:
            db_id: 数据库记录 ID
            error_message: 错误信息
        """
        from backend.models.analysis_db import NovelAnalysis, ImportLog
        
        # 更新主记录状态
        self.session.query(NovelAnalysis).filter(
            NovelAnalysis.id == db_id
        ).update({
            "import_status": self.STATUS_FAILED,
            "updated_at": datetime.utcnow(),
        })
        
        # 记录错误日志
        log = ImportLog(
            analysis_id=db_id,
            import_time=datetime.utcnow(),
            import_result="failed",
            error_message=error_message,
        )
        self.session.add(log)
        self.session.commit()
    
    # ========================================================================
    # Phase 1 写入：Synopsis + ArtStyle + Highlights
    # ========================================================================
    
    def write_phase1_results(
        self,
        db_id: int,
        synopsis_data: Optional[Dict[str, Any]] = None,
        style_data: Optional[Dict[str, Any]] = None,
        highlights: Optional[List[Dict[str, Any]]] = None,
    ):
        """
        写入 Phase 1 分析结果
        
        Args:
            db_id: 数据库记录 ID
            synopsis_data: 故事梗概数据
            style_data: 美术风格数据
            highlights: 故事亮点列表
        """
        try:
            if synopsis_data:
                self._write_synopsis(db_id, synopsis_data)
            
            if style_data:
                self._write_art_style(db_id, style_data)
            
            if highlights:
                self._write_highlights(db_id, highlights)
            
            self.session.commit()
            
        except Exception as e:
            self.session.rollback()
            raise e
    
    def _write_synopsis(self, db_id: int, data: Dict[str, Any]):
        """写入故事梗概"""
        from backend.models.analysis_db import Synopsis, SynopsisMainCharacter
        
        # 检查是否已存在
        existing = self.session.query(Synopsis).filter(
            Synopsis.analysis_id == db_id
        ).first()
        
        if existing:
            # 更新现有记录
            existing.title = data.get("title", "")
            existing.genre = data.get("genre", "")
            existing.summary = data.get("summary", "")
            existing.core_conflict = data.get("core_conflict", "")
            existing.setting = data.get("setting", "")
            existing.tone = data.get("tone", "")
            existing.target_audience = data.get("target_audience", "")
            synopsis = existing
        else:
            # 创建新记录
            synopsis = Synopsis(
                analysis_id=db_id,
                title=data.get("title", ""),
                genre=data.get("genre", ""),
                summary=data.get("summary", ""),
                core_conflict=data.get("core_conflict", ""),
                setting=data.get("setting", ""),
                tone=data.get("tone", ""),
                target_audience=data.get("target_audience", ""),
            )
            self.session.add(synopsis)
            self.session.flush()  # 获取 ID
        
        # 写入主要角色（themes 字段可能包含角色名）
        themes = data.get("themes", []) or data.get("main_characters", [])
        if themes and isinstance(themes, list):
            # 删除旧的
            self.session.query(SynopsisMainCharacter).filter(
                SynopsisMainCharacter.synopsis_id == synopsis.id
            ).delete()
            
            # 添加新的
            for name in themes:
                if isinstance(name, str) and name.strip():
                    char = SynopsisMainCharacter(
                        synopsis_id=synopsis.id,
                        character_name=name.strip(),
                    )
                    self.session.add(char)
    
    def _write_art_style(self, db_id: int, data: Dict[str, Any]):
        """写入美术风格"""
        from backend.models.analysis_db import ArtStyle, StyleKeyword
        
        # 检查是否已存在
        existing = self.session.query(ArtStyle).filter(
            ArtStyle.analysis_id == db_id
        ).first()
        
        if existing:
            # 更新现有记录
            existing.base_style = data.get("base_style", "")
            existing.genre = data.get("genre", "")
            existing.mood = data.get("mood", "")
            existing.matched_style_name = data.get("matched_style_name", "")
            existing.matched_style_desc = data.get("matched_style_description", "")
            existing.matched_style_image = data.get("matched_style_image", "")
            art_style = existing
        else:
            # 创建新记录
            art_style = ArtStyle(
                analysis_id=db_id,
                base_style=data.get("base_style", ""),
                genre=data.get("genre", ""),
                mood=data.get("mood", ""),
                matched_style_name=data.get("matched_style_name", ""),
                matched_style_desc=data.get("matched_style_description", ""),
                matched_style_image=data.get("matched_style_image", ""),
            )
            self.session.add(art_style)
            self.session.flush()
        
        # 写入风格关键词
        keywords = data.get("style_keywords", [])
        if keywords and isinstance(keywords, list):
            # 删除旧的
            self.session.query(StyleKeyword).filter(
                StyleKeyword.art_style_id == art_style.id
            ).delete()
            
            # 添加新的
            for kw in keywords:
                if isinstance(kw, str) and kw.strip():
                    keyword = StyleKeyword(
                        art_style_id=art_style.id,
                        keyword=kw.strip(),
                    )
                    self.session.add(keyword)
    
    def _write_highlights(self, db_id: int, highlights: List[Dict[str, Any]]):
        """写入故事亮点"""
        from backend.models.analysis_db import Highlight, HighlightKeyElement
        
        # 删除旧的亮点
        old_highlights = self.session.query(Highlight).filter(
            Highlight.analysis_id == db_id
        ).all()
        
        for h in old_highlights:
            self.session.query(HighlightKeyElement).filter(
                HighlightKeyElement.highlight_id == h.id
            ).delete()
        
        self.session.query(Highlight).filter(
            Highlight.analysis_id == db_id
        ).delete()
        
        # 添加新的亮点
        for i, h_data in enumerate(highlights):
            highlight = Highlight(
                analysis_id=db_id,
                index=h_data.get("index", i + 1),
                title=h_data.get("title", ""),
                description=h_data.get("description", ""),
                highlight_type=h_data.get("type", h_data.get("highlight_type", "")),
                scene_description=h_data.get("scene_description", ""),
                emotional_impact=h_data.get("emotional_impact", ""),
            )
            self.session.add(highlight)
            self.session.flush()
            
            # 写入关键元素
            key_elements = h_data.get("key_elements", [])
            if key_elements and isinstance(key_elements, list):
                for elem in key_elements:
                    if isinstance(elem, str) and elem.strip():
                        element = HighlightKeyElement(
                            highlight_id=highlight.id,
                            element=elem.strip(),
                        )
                        self.session.add(element)
    
    # ========================================================================
    # Phase 2 写入：Characters + Scenes
    # ========================================================================
    
    def write_phase2_results(
        self,
        db_id: int,
        characters: Optional[List[Dict[str, Any]]] = None,
        scenes: Optional[List[Dict[str, Any]]] = None,
    ):
        """
        写入 Phase 2 分析结果
        
        Args:
            db_id: 数据库记录 ID
            characters: 角色列表
            scenes: 场景列表
        """
        try:
            if characters:
                self._write_characters(db_id, characters)
            
            if scenes:
                self._write_scenes(db_id, scenes)
            
            self.session.commit()
            
        except Exception as e:
            self.session.rollback()
            raise e
    
    def _write_characters(self, db_id: int, characters: List[Dict[str, Any]]):
        """写入角色列表"""
        from backend.models.analysis_db import Character
        
        # 删除旧的角色
        self.session.query(Character).filter(
            Character.analysis_id == db_id
        ).delete()
        
        # 添加新的角色
        for char_data in characters:
            # 支持两种格式：直接字段 或 elementCtx 包装
            ctx = char_data.get("elementCtx", char_data)
            
            character = Character(
                analysis_id=db_id,
                element_id=char_data.get("elementId", ""),
                trans_id=char_data.get("transId", ""),
                name=ctx.get("name", ""),
                tone=ctx.get("tone", ""),
                style=ctx.get("style", ""),
                gender=ctx.get("gender", ""),
                age_group=ctx.get("ageGroup", ctx.get("age_group", "")),
                character_type=ctx.get("characterType", ctx.get("character_type", "human")),
                prompt=ctx.get("prompt", ""),
                image_status="pending",
            )
            self.session.add(character)
    
    def _write_scenes(self, db_id: int, scenes: List[Dict[str, Any]]):
        """写入场景列表"""
        from backend.models.analysis_db import Scene
        
        # 删除旧的场景
        self.session.query(Scene).filter(
            Scene.analysis_id == db_id
        ).delete()
        
        # 添加新的场景
        for scene_data in scenes:
            # 支持两种格式：直接字段 或 elementCtx 包装
            ctx = scene_data.get("elementCtx", scene_data)
            
            scene = Scene(
                analysis_id=db_id,
                element_id=scene_data.get("elementId", ""),
                trans_id=scene_data.get("transId", ""),
                name=ctx.get("name", ""),
                style=ctx.get("style", ""),
                prompt=ctx.get("prompt", ""),
                image_status="pending",
            )
            self.session.add(scene)
    
    # ========================================================================
    # Phase 4 写入：Storyboard
    # ========================================================================
    
    def write_phase4_results(
        self,
        db_id: int,
        storyboard_data: Optional[Dict[str, Any]] = None,
    ):
        """
        写入 Phase 4 分镜结果
        
        Args:
            db_id: 数据库记录 ID
            storyboard_data: 分镜数据
        """
        if not storyboard_data:
            return
        
        try:
            self._write_storyboard(db_id, storyboard_data)
            self.session.commit()
            
        except Exception as e:
            self.session.rollback()
            raise e
    
    def _write_storyboard(self, db_id: int, data: Dict[str, Any]):
        """写入分镜数据"""
        from backend.models.analysis_db import (
            StoryboardScene, StoryboardShot, ShotCharacter, ShotDialogue
        )
        
        # 获取分镜场景列表
        storyboard = data.get("storyboard", data)
        scenes = storyboard.get("scenes", [])
        
        if not scenes:
            return
        
        # 删除旧的分镜数据（级联删除）
        old_scenes = self.session.query(StoryboardScene).filter(
            StoryboardScene.analysis_id == db_id
        ).all()
        
        for scene in old_scenes:
            self.session.delete(scene)
        
        self.session.flush()
        
        # 添加新的分镜场景
        for scene_idx, scene_data in enumerate(scenes):
            # 处理场景字段（支持 camelCase 和 snake_case 两种格式）
            scene_id = scene_data.get("scene_id") or scene_data.get("sceneId") or (scene_idx + 1)
            scene_name = scene_data.get("scene_name") or scene_data.get("sceneName") or scene_data.get("name", "")
            time_of_day = scene_data.get("time_of_day") or scene_data.get("timeOfDay") or ""
            
            sb_scene = StoryboardScene(
                analysis_id=db_id,
                scene_id=scene_id,
                scene_name=scene_name,
                location=scene_data.get("location", ""),
                time_of_day=time_of_day,
                description=scene_data.get("description", ""),
                atmosphere=scene_data.get("atmosphere", ""),
            )
            self.session.add(sb_scene)
            self.session.flush()
            
            # 添加镜头
            shots = scene_data.get("shots", [])
            for shot_idx, shot_data in enumerate(shots):
                # 处理 camera 字段（可能是 dict 或 string）
                camera_angle = shot_data.get("camera_angle", "")
                camera_movement = shot_data.get("camera_movement", "")
                
                # 如果 camera 是 dict，提取 angle 和 movement
                camera_data = shot_data.get("camera", {})
                if isinstance(camera_data, dict):
                    if not camera_angle:
                        camera_angle = camera_data.get("angle", "")
                    if not camera_movement:
                        camera_movement = camera_data.get("movement", "")
                elif isinstance(camera_data, str) and not camera_angle:
                    camera_angle = camera_data
                
                # 确保 camera_angle 和 camera_movement 是字符串
                if isinstance(camera_angle, dict):
                    camera_angle = camera_angle.get("angle", str(camera_angle))
                if isinstance(camera_movement, dict):
                    camera_movement = camera_movement.get("movement", str(camera_movement))
                
                # 处理 shot_number（支持 shotNumber 格式）
                shot_number = shot_data.get("shot_number") or shot_data.get("shotNumber") or shot_data.get("shot_id") or (shot_idx + 1)
                
                # 处理 shot_type（支持 shotType 格式）
                shot_type = shot_data.get("shot_type") or shot_data.get("shotType") or ""
                
                # 处理 image_prompt 和 video_prompt（支持 prompts.image/video 格式）
                image_prompt = shot_data.get("image_prompt", "")
                video_prompt = shot_data.get("video_prompt", "")
                
                # 从 prompts 字典中提取（StoryboardGenerator 使用此格式）
                prompts_data = shot_data.get("prompts", {})
                if isinstance(prompts_data, dict):
                    if not image_prompt:
                        image_prompt = prompts_data.get("image", "")
                    if not video_prompt:
                        video_prompt = prompts_data.get("video", "")
                
                # 回退到 description 字段
                if not image_prompt:
                    image_prompt = shot_data.get("description", "")
                
                sb_shot = StoryboardShot(
                    storyboard_scene_id=sb_scene.id,
                    shot_number=shot_number,
                    shot_type=str(shot_type or ""),
                    camera_angle=str(camera_angle or ""),
                    camera_movement=str(camera_movement or ""),
                    composition=str(shot_data.get("composition", "") or ""),
                    image_prompt=str(image_prompt or ""),
                    video_prompt=str(video_prompt or ""),
                    image_status="pending",
                    video_status="pending",
                )
                self.session.add(sb_shot)
                self.session.flush()
                
                # 添加镜头中的角色
                characters = shot_data.get("characters", [])
                if characters:
                    if isinstance(characters, list):
                        for char_name in characters:
                            if isinstance(char_name, str) and char_name.strip():
                                shot_char = ShotCharacter(
                                    shot_id=sb_shot.id,
                                    character_name=char_name.strip(),
                                )
                                self.session.add(shot_char)
                
                # 添加镜头中的对白
                # 支持两种格式：
                # 1. 旧格式：dialogue/action 字符串
                # 2. 新格式：dialogues 列表（StoryboardGenerator）
                
                dialogue = shot_data.get("dialogue", "")
                action = shot_data.get("action", "")
                
                if dialogue:
                    shot_dialogue = ShotDialogue(
                        shot_id=sb_shot.id,
                        dialogue_type="dialogue",
                        text=dialogue,
                    )
                    self.session.add(shot_dialogue)
                
                if action:
                    shot_action = ShotDialogue(
                        shot_id=sb_shot.id,
                        dialogue_type="narration",
                        text=action,
                    )
                    self.session.add(shot_action)
                
                # 处理 dialogues 列表（StoryboardGenerator 格式）
                dialogues = shot_data.get("dialogues", [])
                if dialogues and isinstance(dialogues, list):
                    for d_data in dialogues:
                        if isinstance(d_data, dict):
                            d_type = d_data.get("type", "dialogue")
                            d_text = d_data.get("text", "")
                            d_speaker = d_data.get("speaker", "")
                            
                            if d_text:
                                full_text = f"{d_speaker}: {d_text}" if d_speaker else d_text
                                shot_d = ShotDialogue(
                                    shot_id=sb_shot.id,
                                    dialogue_type=d_type,
                                    text=full_text,
                                )
                                self.session.add(shot_d)
                        elif isinstance(d_data, str) and d_data.strip():
                            shot_d = ShotDialogue(
                                shot_id=sb_shot.id,
                                dialogue_type="dialogue",
                                text=d_data.strip(),
                            )
                            self.session.add(shot_d)
    
    # ========================================================================
    # 统计和查询
    # ========================================================================
    
    def get_analysis_summary(self, db_id: int) -> Dict[str, Any]:
        """
        获取分析结果摘要
        
        Args:
            db_id: 数据库记录 ID
            
        Returns:
            分析摘要信息
        """
        from backend.models.analysis_db import (
            NovelAnalysis, Synopsis, ArtStyle, Character, Scene,
            StoryboardScene, StoryboardShot
        )
        
        analysis = self.session.query(NovelAnalysis).filter(
            NovelAnalysis.id == db_id
        ).first()
        
        if not analysis:
            return {"error": "分析记录不存在"}
        
        # 统计各项数量
        character_count = self.session.query(Character).filter(
            Character.analysis_id == db_id
        ).count()
        
        scene_count = self.session.query(Scene).filter(
            Scene.analysis_id == db_id
        ).count()
        
        storyboard_scene_count = self.session.query(StoryboardScene).filter(
            StoryboardScene.analysis_id == db_id
        ).count()
        
        # 统计镜头数量
        shot_count = self.session.query(StoryboardShot).join(
            StoryboardScene
        ).filter(
            StoryboardScene.analysis_id == db_id
        ).count()
        
        return {
            "db_id": db_id,
            "analysis_id": analysis.analysis_id,
            "source_file": analysis.source_file,
            "content_length": analysis.content_length,
            "status": analysis.import_status,
            "has_synopsis": analysis.synopsis is not None,
            "has_art_style": analysis.art_style is not None,
            "character_count": character_count,
            "scene_count": scene_count,
            "storyboard_scene_count": storyboard_scene_count,
            "shot_count": shot_count,
            "created_at": analysis.created_at.isoformat() if analysis.created_at else None,
            "updated_at": analysis.updated_at.isoformat() if analysis.updated_at else None,
        }

