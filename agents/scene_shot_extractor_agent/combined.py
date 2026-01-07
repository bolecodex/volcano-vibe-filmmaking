# -*- coding: utf-8 -*-
"""
🎬 场景+分镜组合编排器

串联 SceneExtractor 和 ShotExtractor，提供与原有接口兼容的使用方式。

使用示例:

    from agents.scene_shot_extractor_agent import SceneShotOrchestrator
    
    # 创建编排器
    orchestrator = SceneShotOrchestrator(project_id="your-project-uuid")
    
    # 从剧本一次性提取场景和分镜
    result = orchestrator.extract_from_screenplay(screenplay_content)
    
    # 或从项目提取
    result = orchestrator.extract_from_project("your-project-uuid")
"""

from __future__ import annotations

import json
import time
from typing import Any, Callable, Dict, List, Optional

from core.config import create_llm

from agents.scene_extractor_agent import SceneExtractor
from agents.shot_extractor_agent import ShotExtractor
from agents.shared_models import (
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    PropInfo,
    ExtractedScene,
    ExtractedShot,
    ShotExtractionOptions,
)


class SceneShotOrchestrator:
    """
    场景+分镜组合编排器
    
    串联 SceneExtractor 和 ShotExtractor，一次性完成从剧本到分镜的提取。
    提供与原有 scene_shot_extractor_agent 兼容的接口。
    """
    
    def __init__(
        self,
        project_id: Optional[str] = None,
        llm=None,
        verbose: bool = True,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
    ):
        """
        初始化编排器
        
        Args:
            project_id: 项目 UUID（可选）
            llm: LangChain LLM 实例
            verbose: 是否输出详细日志
            streaming: 是否启用流式输出
            on_token: 流式输出回调函数
        """
        self.project_id = project_id
        self._db_id: Optional[int] = None
        self.verbose = verbose
        
        if llm is None:
            llm = create_llm()
        
        self.llm = llm
        
        # 创建提取器
        self.scene_extractor = SceneExtractor(
            llm=llm,
            streaming=streaming,
            on_token=on_token,
        )
        
        self.shot_extractor = ShotExtractor(
            llm=llm,
            streaming=streaming,
            on_token=on_token,
        )
        
        # 配置
        self.characters: List[CharacterInfo] = []
        self.style_anchor: Optional[StyleAnchorInfo] = None
        self.project_meta: Optional[ProjectMetaInfo] = None
        self.props: List[PropInfo] = []
        self.shot_options: Optional[ShotExtractionOptions] = None
    
    def log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
    
    # ========================================================================
    #                              配置设置
    # ========================================================================
    
    def set_characters(self, characters: List[CharacterInfo]):
        """设置角色列表"""
        self.characters = characters
        self.scene_extractor.set_characters(characters)
        self.shot_extractor.set_characters(characters)
    
    def set_style(self, style_anchor: StyleAnchorInfo):
        """设置风格锚点"""
        self.style_anchor = style_anchor
        self.scene_extractor.set_style(style_anchor)
        self.shot_extractor.set_style(style_anchor)
    
    def set_project_meta(self, project_meta: ProjectMetaInfo):
        """设置项目元数据"""
        self.project_meta = project_meta
        self.scene_extractor.set_project_meta(project_meta)
    
    def set_props(self, props: List[PropInfo]):
        """设置道具列表"""
        self.props = props
        self.scene_extractor.set_props(props)
        self.shot_extractor.set_props(props)
    
    def set_shot_options(self, options: ShotExtractionOptions):
        """设置分镜提取选项"""
        self.shot_options = options
        self.shot_extractor.set_options(options)
    
    def load_project_config(self, project_id: str) -> bool:
        """
        从数据库加载项目配置
        
        Args:
            project_id: 项目 UUID
            
        Returns:
            是否成功加载
        """
        try:
            from backend.db_tools.base_tools import resolve_project_id, set_project_context
            
            result = resolve_project_id(project_id)
            if not result:
                self.log(f"❌ 项目不存在: {project_id}")
                return False
            
            self._db_id = result[0]
            self.project_id = project_id
            set_project_context(project_id)
            
            # 加载角色
            characters = self._load_characters_from_db(self._db_id)
            if characters:
                self.set_characters(characters)
                self.log(f"✅ 加载 {len(characters)} 个角色")
            
            # 加载风格
            style = self._load_style_from_db(self._db_id)
            if style:
                self.set_style(style)
                self.log(f"✅ 加载风格: {style.base_style}")
            
            # 加载项目元数据
            meta = self._load_project_meta_from_db(self._db_id)
            if meta:
                self.set_project_meta(meta)
                self.log("✅ 加载项目元数据")
            
            # 加载道具
            props = self._load_props_from_db(self._db_id)
            if props:
                self.set_props(props)
                self.log(f"✅ 加载 {len(props)} 个道具")
            
            return True
            
        except ImportError as e:
            self.log(f"⚠️ 无法导入数据库模块: {str(e)}")
            return False
    
    # ========================================================================
    #                              核心提取方法
    # ========================================================================
    
    def extract_from_screenplay(
        self,
        screenplay: str,
        batch_mode: bool = True,
        save_to_db: bool = False,
    ) -> Dict[str, Any]:
        """
        从剧本一次性提取场景和分镜
        
        Args:
            screenplay: 剧本内容
            batch_mode: 是否使用批量模式
            save_to_db: 是否保存到数据库
            
        Returns:
            提取结果
        """
        start_time = time.time()
        
        self.log("🎬 开始场景+分镜提取...")
        
        # Step 1: 加载剧本
        self.log("📖 加载剧本...")
        load_result = self.scene_extractor.load_screenplay(screenplay)
        if not load_result.get("success"):
            return {"success": False, "error": f"加载剧本失败: {load_result.get('error')}"}
        
        # Step 2: 提取场景
        self.log("🔍 提取场景...")
        scene_result = self.scene_extractor.extract(batch_mode=batch_mode)
        if not scene_result.get("success"):
            return {"success": False, "error": f"场景提取失败: {scene_result.get('error')}"}
        
        scenes = self.scene_extractor.get_scenes()
        self.log(f"✅ 提取到 {len(scenes)} 个场景")
        
        # Step 3: 提取分镜
        self.log("🎞️ 提取分镜...")
        self.shot_extractor.load_scenes(scenes)
        shot_result = self.shot_extractor.extract(generate_prompts=True)
        if not shot_result.get("success"):
            return {"success": False, "error": f"分镜提取失败: {shot_result.get('error')}"}
        
        total_shots = shot_result.get("total_shots", 0)
        self.log(f"✅ 提取到 {total_shots} 个分镜")
        
        # Step 4: 保存到数据库（可选）
        if save_to_db and self._db_id:
            self.log("💾 保存到数据库...")
            self._save_all_to_db(scenes)
        
        processing_time = int((time.time() - start_time) * 1000)
        
        # 构建完整结果
        result = self._build_combined_result(scenes, processing_time)
        
        self.log(f"🎉 提取完成! {len(scenes)} 场景, {total_shots} 分镜, 耗时 {processing_time}ms")
        
        return result
    
    def extract_from_project(
        self,
        project_id: str,
        batch_mode: bool = True,
        save_to_db: bool = True,
    ) -> Dict[str, Any]:
        """
        从项目提取场景和分镜（自动加载剧本和配置）
        
        Args:
            project_id: 项目 UUID
            batch_mode: 是否使用批量模式
            save_to_db: 是否保存到数据库
            
        Returns:
            提取结果
        """
        # 加载项目配置
        if not self.load_project_config(project_id):
            return {"success": False, "error": f"无法加载项目配置: {project_id}"}
        
        # 加载剧本
        try:
            from backend.models.project_db import Project, get_project_database
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                project = session.query(Project).filter(
                    Project.id == self._db_id
                ).first()
                
                if not project:
                    return {"success": False, "error": f"项目不存在: {project_id}"}
                
                if not project.screenplay:
                    return {"success": False, "error": "项目没有剧本内容，请先运行 ScreenplayAgent"}
                
                screenplay = project.screenplay
                self.log(f"📖 加载项目 [{project.name}] 的剧本")
            finally:
                session.close()
                
        except ImportError as e:
            return {"success": False, "error": f"无法导入数据库模块: {str(e)}"}
        
        return self.extract_from_screenplay(screenplay, batch_mode, save_to_db)
    
    # ========================================================================
    #                              辅助方法
    # ========================================================================
    
    def _build_combined_result(
        self,
        scenes: List[ExtractedScene],
        processing_time_ms: int,
    ) -> Dict[str, Any]:
        """构建组合结果"""
        shots_by_scene = self.shot_extractor.get_shots_by_scene()
        all_shots = self.shot_extractor.get_all_shots()
        
        # 将分镜附加到场景
        scenes_with_shots = []
        for scene in scenes:
            scene_dict = scene.to_dict()
            scene_dict["shots"] = [
                shot.to_dict()
                for shot in shots_by_scene.get(scene.scene_number, [])
            ]
            scenes_with_shots.append(scene_dict)
        
        # 统计信息
        total_shots = len(all_shots)
        total_duration = sum(shot.duration_seconds for shot in all_shots)
        total_camera_angles = sum(len(scene.camera_angles) for scene in scenes)
        
        return {
            "success": True,
            "scenes": scenes_with_shots,
            "metadata": {
                "total_scenes": len(scenes),
                "total_shots": total_shots,
                "total_camera_angles": total_camera_angles,
                "total_duration_seconds": total_duration,
                "processing_time_ms": processing_time_ms,
            },
            "scene_extraction": self.scene_extractor.get_result().to_dict(),
            "shot_extraction": self.shot_extractor.get_result().to_dict(),
        }
    
    def _save_all_to_db(self, scenes: List[ExtractedScene]):
        """保存所有数据到数据库"""
        try:
            from backend.db_tools.scene_tools import create_scene, batch_create_scene_camera_angles
            from backend.db_tools.shot_tools import create_shot
            from backend.models.project_db import ShotCharacter, ShotProp, get_project_database
            import re
            
            shots_by_scene = self.shot_extractor.get_shots_by_scene()
            
            for scene in scenes:
                # 保存场景
                scene_result = create_scene.invoke({
                    "name": scene.name,
                    "scene_number": scene.scene_number,
                    "location": scene.location or "",
                    "time_period": scene.time_period or "",
                    "time_of_day": scene.time_of_day or "",
                    "weather": scene.weather or "",
                    "atmosphere": scene.atmosphere or "",
                    "description": scene.description or "",
                    "prompt": scene.prompt or "",
                })
                
                if "创建成功" in scene_result:
                    id_match = re.search(r'ID:\s*(\d+)', scene_result)
                    if id_match:
                        scene.db_scene_id = int(id_match.group(1))
                        scene.save_status = "saved"
                        
                        # 保存多角度镜头
                        if scene.camera_angles:
                            angles_data = [angle.to_dict() for angle in scene.camera_angles]
                            batch_create_scene_camera_angles.invoke({
                                "scene_id": scene.db_scene_id,
                                "angles_json": json.dumps(angles_data, ensure_ascii=False),
                            })
                        
                        # 保存分镜
                        shots = shots_by_scene.get(scene.scene_number, [])
                        for shot in shots:
                            shot.scene_id = scene.db_scene_id
                            shot_result = create_shot.invoke({
                                "scene_id": scene.db_scene_id,
                                "shot_type": shot.shot_type or "medium",
                                "camera_angle": shot.camera_angle or "eye_level",
                                "camera_movement": shot.camera_movement or "static",
                                "composition": shot.composition or "",
                                "action_description": shot.action_description or "",
                                "dialogue": shot.dialogue or "",
                                "dialogue_speaker": shot.dialogue_speaker or "",
                                "dialogue_type": shot.dialogue_type or "dialogue",
                                "image_prompt": shot.image_prompt or "",
                                "video_prompt": shot.video_prompt or "",
                                "duration_seconds": shot.duration_seconds,
                            })
                            
                            if "创建成功" in shot_result:
                                shot_id_match = re.search(r'ID:\s*(\d+)', shot_result)
                                if shot_id_match:
                                    shot.db_shot_id = int(shot_id_match.group(1))
                                    shot.save_status = "saved"
                                    
                                    # 保存角色关联
                                    self._save_shot_characters(shot)
                                    # 保存道具关联
                                    self._save_shot_props(shot)
                                    
        except Exception as e:
            self.log(f"⚠️ 保存到数据库时发生错误: {str(e)}")
    
    def _save_shot_characters(self, shot: ExtractedShot):
        """保存分镜-角色关联"""
        if not shot.db_shot_id or not shot.appearing_characters:
            return
        
        try:
            from backend.models.project_db import ShotCharacter, get_project_database
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                for char_info in shot.appearing_characters:
                    sc = ShotCharacter(
                        shot_id=shot.db_shot_id,
                        character_id=char_info.character_id,
                        position_hint=char_info.position_hint,
                        action=char_info.action,
                        expression=char_info.expression,
                        is_main_focus=char_info.is_main_focus,
                    )
                    session.add(sc)
                session.commit()
            except Exception:
                session.rollback()
            finally:
                session.close()
        except ImportError:
            pass
    
    def _save_shot_props(self, shot: ExtractedShot):
        """保存分镜-道具关联"""
        if not shot.db_shot_id or not shot.appearing_props:
            return
        
        try:
            from backend.models.project_db import ShotProp, get_project_database
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                for prop_info in shot.appearing_props:
                    sp = ShotProp(
                        shot_id=shot.db_shot_id,
                        prop_id=prop_info.prop_id,
                        position_hint=prop_info.position_hint,
                        state=prop_info.state,
                        is_main_focus=prop_info.is_main_focus,
                    )
                    session.add(sp)
                session.commit()
            except Exception:
                session.rollback()
            finally:
                session.close()
        except ImportError:
            pass
    
    # ========================================================================
    #                              数据库加载辅助
    # ========================================================================
    
    def _load_characters_from_db(self, db_id: int) -> List[CharacterInfo]:
        """从数据库加载角色列表"""
        try:
            from backend.models.project_db import Character, get_project_database
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                characters = session.query(Character).filter(
                    Character.project_id == db_id,
                    Character.is_visible == True
                ).all()
                
                result = []
                for char in characters:
                    aliases = char.name_aliases if char.name_aliases else []
                    result.append(CharacterInfo(
                        id=char.id,
                        name=char.name,
                        name_aliases=aliases,
                        gender=char.gender,
                        age=char.age,
                        role_type=char.role_type,
                        personality=char.personality,
                        appearance=char.appearance,
                        prompt=char.prompt,
                    ))
                return result
            finally:
                session.close()
        except ImportError:
            return []
    
    def _load_style_from_db(self, db_id: int) -> Optional[StyleAnchorInfo]:
        """从数据库加载项目风格设定"""
        try:
            from backend.models.project_db import StyleAnchor, StyleTemplate, get_project_database
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                anchor = session.query(StyleAnchor).filter(
                    StyleAnchor.project_id == db_id
                ).first()
                
                if anchor:
                    style_description = ""
                    
                    if anchor.template_id:
                        template = session.query(StyleTemplate).filter(
                            StyleTemplate.id == anchor.template_id
                        ).first()
                        if template and template.description:
                            style_description = template.description
                    
                    if not style_description:
                        if anchor.art_style:
                            style_description = anchor.art_style
                        elif anchor.base_style:
                            style_description = f"{anchor.base_style}风格"
                    
                    return StyleAnchorInfo(
                        base_style=anchor.base_style or "",
                        style_prompt=anchor.style_prompt or "",
                        style_description=style_description,
                        negative_prompt=anchor.negative_prompt or "",
                        lighting_style=anchor.lighting_style or "",
                    )
            finally:
                session.close()
        except ImportError:
            pass
        
        return None
    
    def _load_project_meta_from_db(self, db_id: int) -> Optional[ProjectMetaInfo]:
        """从数据库加载项目元数据"""
        try:
            from backend.models.project_db import ProjectMeta, get_project_database
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                meta = session.query(ProjectMeta).filter(
                    ProjectMeta.project_id == db_id
                ).first()
                
                if meta:
                    return ProjectMetaInfo(
                        genre=meta.genre,
                        era=meta.era,
                        tone=meta.tone,
                        world_setting=meta.world_setting,
                        synopsis=meta.synopsis,
                        default_aspect_ratio=meta.default_aspect_ratio or "16:9",
                    )
            finally:
                session.close()
        except ImportError:
            pass
        
        return None
    
    def _load_props_from_db(self, db_id: int) -> List[PropInfo]:
        """从数据库加载道具列表"""
        try:
            from backend.models.project_db import Prop, get_project_database
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                props = session.query(Prop).filter(
                    Prop.project_id == db_id,
                    Prop.is_visible == True
                ).all()
                
                result = []
                for prop in props:
                    result.append(PropInfo(
                        id=prop.id,
                        name=prop.name,
                        category=prop.category,
                        significance=prop.significance or "normal",
                        description=prop.description,
                        prompt=prop.prompt,
                    ))
                return result
            finally:
                session.close()
        except ImportError:
            return []


# ============================================================================
#                              便捷函数
# ============================================================================

def extract_scenes_and_shots(
    screenplay: str,
    project_id: Optional[str] = None,
    model: Any = None,
    batch_mode: bool = True,
    verbose: bool = True,
    save_to_db: bool = False,
) -> Dict[str, Any]:
    """
    便捷函数：从剧本一次性提取场景和分镜
    
    Args:
        screenplay: 剧本内容
        project_id: 项目 UUID（用于加载配置和保存结果）
        model: LLM 模型实例
        batch_mode: 是否使用批量模式
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        
    Returns:
        提取结果字典
    """
    orchestrator = SceneShotOrchestrator(
        project_id=project_id,
        llm=model,
        verbose=verbose,
    )
    
    if project_id:
        orchestrator.load_project_config(project_id)
    
    return orchestrator.extract_from_screenplay(screenplay, batch_mode, save_to_db)


def extract_scenes_and_shots_from_project(
    project_id: str,
    model: Any = None,
    batch_mode: bool = True,
    verbose: bool = True,
    save_to_db: bool = True,
) -> Dict[str, Any]:
    """
    便捷函数：从项目一次性提取场景和分镜
    
    Args:
        project_id: 项目 UUID
        model: LLM 模型实例
        batch_mode: 是否使用批量模式
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        
    Returns:
        提取结果字典
    """
    orchestrator = SceneShotOrchestrator(
        project_id=project_id,
        llm=model,
        verbose=verbose,
    )
    
    return orchestrator.extract_from_project(project_id, batch_mode, save_to_db)

