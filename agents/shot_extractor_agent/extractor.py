# -*- coding: utf-8 -*-
"""
🎞️ 分镜核心提取器

从场景数据中提取分镜信息的核心逻辑
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Callable, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langsmith import traceable

from agents.json_utils import parse_json_safely, parse_llm_json

from agents.shared_models import (
    CharacterInfo,
    StyleAnchorInfo,
    PropInfo,
    ExtractedScene,
    ExtractedShot,
    ShotCharacterInfo,
    ShotPropInfo,
    ShotExtractionOptions,
    ShotExtractorState,
    ShotExtractionMetadata,
    ShotExtractionResult,
)
from agents.shot_extractor_agent.prompts import (
    SHOT_SYSTEM_PROMPT,
    SHOT_GENERATION_PROMPT,
    SHOT_PROMPT_GENERATION,
    BATCH_SHOT_EXTRACTION_PROMPT,
    get_style_info,
    DEFAULT_STYLE_INFO,
)


class ShotExtractor:
    """
    分镜提取器
    
    从场景数据中提取分镜信息
    
    工作流程:
    1. 加载场景数据
    2. 为每个场景生成分镜序列
    3. 关联角色和道具
    4. 生成分镜 Prompt
    """
    
    def __init__(
        self,
        llm,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
    ):
        """
        初始化提取器
        
        Args:
            llm: LangChain LLM 实例
            streaming: 是否启用流式输出
            on_token: Token 回调函数
        """
        self.llm = llm
        self.streaming = streaming
        self.on_token = on_token
        
        # 状态
        self.state = ShotExtractorState()
        
        # 角色名索引
        self._name_to_id_map: Dict[str, int] = {}
        
        # 道具名索引
        self._prop_name_to_id_map: Dict[str, int] = {}
    
    # ========================================================================
    #                              输入处理
    # ========================================================================
    
    def load_scenes(self, scenes: List[ExtractedScene]) -> Dict[str, Any]:
        """
        加载场景数据
        
        Args:
            scenes: 场景列表（来自 SceneExtractor）
            
        Returns:
            加载结果
        """
        self.state.reset()
        self.state.scenes = scenes
        self.state.is_loaded = True
        
        return {
            "success": True,
            "scenes_count": len(scenes),
        }
    
    def load_scenes_from_dict(self, scenes_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        从字典列表加载场景数据
        
        Args:
            scenes_data: 场景数据列表
            
        Returns:
            加载结果
        """
        scenes = [ExtractedScene.from_dict(s) for s in scenes_data]
        return self.load_scenes(scenes)
    
    def set_screenplay(self, screenplay: str):
        """设置原始剧本（可选，用于对照）"""
        self.state.screenplay = screenplay
    
    def set_characters(self, characters: List[CharacterInfo]):
        """设置角色列表"""
        self.state.characters = characters
        
        # 构建名字索引（包含主名称和所有别名）
        self._name_to_id_map = {}
        self._id_to_name_map = {}  # 用于将 ID 转换为主名称
        for char in characters:
            # 存储 ID 到主名称的映射
            self._id_to_name_map[char.id] = char.name
            # 存储所有名字变体到 ID 的映射
            for name in char.get_all_names():
                if name:
                    # 存储原始名字
                    self._name_to_id_map[name] = char.id
                    # 存储去空格版本
                    self._name_to_id_map[name.strip()] = char.id
                    # 存储小写版本（用于大小写不敏感匹配）
                    self._name_to_id_map[name.lower()] = char.id
    
    def set_style(self, style_anchor: StyleAnchorInfo):
        """设置风格锚点"""
        self.state.style_anchor = style_anchor
    
    def set_props(self, props: List[PropInfo]):
        """设置道具列表"""
        self.state.props = props
        
        # 构建道具名索引（包含主名称和所有别名）
        self._prop_name_to_id_map = {}
        self._prop_id_to_name_map = {}  # 用于将 ID 转换为主名称
        for prop in props:
            # 存储 ID 到主名称的映射
            self._prop_id_to_name_map[prop.id] = prop.name
            # 存储所有名字变体到 ID 的映射（主名称 + 别名）
            for name in prop.get_all_names():
                if name:
                    # 存储原始名字
                    self._prop_name_to_id_map[name] = prop.id
                    # 存储去空格版本
                    self._prop_name_to_id_map[name.strip()] = prop.id
                    # 存储小写版本（用于大小写不敏感匹配）
                    self._prop_name_to_id_map[name.lower()] = prop.id
    
    def set_options(self, options: ShotExtractionOptions):
        """设置提取选项"""
        self.state.options = options
    
    # ========================================================================
    #                              辅助方法
    # ========================================================================
    
    def _get_style_context(self) -> str:
        """获取风格上下文"""
        anchor = self.state.style_anchor
        if anchor:
            context = f"风格名称: {anchor.base_style or '自定义风格'}\n"
            
            if anchor.style_description:
                context += f"style_description: {anchor.style_description}\n"
            elif anchor.style_prompt:
                context += f"style_description: {anchor.style_prompt}\n"
            
            if anchor.style_prompt:
                context += f"提示词: {anchor.style_prompt}\n"
            if anchor.negative_prompt:
                context += f"负向提示词: {anchor.negative_prompt}\n"
            if anchor.lighting_style:
                context += f"光影风格: {anchor.lighting_style}\n"
            
            return context
        
        return DEFAULT_STYLE_INFO
    
    def _get_characters_json(self) -> str:
        """获取角色列表 JSON（包含参考图信息）"""
        chars = []
        for char in self.state.characters:
            char_dict = {
                "id": char.id,
                "name": char.name,
                "aliases": char.name_aliases,
                "gender": char.gender,
                "role_type": char.role_type,
                "appearance": char.appearance,
                "personality": char.personality,
            }
            # 添加参考图信息（如果有）
            if hasattr(char, 'image_url') and char.image_url:
                char_dict["image_url"] = char.image_url
                char_dict["has_reference_image"] = True
            else:
                char_dict["has_reference_image"] = False
            chars.append(char_dict)
        return json.dumps(chars, ensure_ascii=False, indent=2) if chars else "[]"
    
    def _get_props_json(self) -> str:
        """获取道具列表 JSON（包含别名和参考图信息）"""
        if not self.state.props:
            return "[]"
        
        props = []
        for prop in self.state.props:
            prop_dict = {
                "id": prop.id,
                "name": prop.name,
                "aliases": prop.name_aliases if hasattr(prop, 'name_aliases') and prop.name_aliases else [],
                "category": prop.category,
                "description": prop.description,
            }
            # 添加参考图信息（如果有）
            if hasattr(prop, 'image_url') and prop.image_url:
                prop_dict["image_url"] = prop.image_url
                prop_dict["has_reference_image"] = True
            else:
                prop_dict["has_reference_image"] = False
            props.append(prop_dict)
        return json.dumps(props, ensure_ascii=False, indent=2)
    
    def _get_scene_angles_json(self, scene: ExtractedScene) -> str:
        """获取场景多角度信息 JSON（包含 id 用于分镜匹配）"""
        if not hasattr(scene, 'camera_angles') or not scene.camera_angles:
            return "[]"
        
        angles = []
        for angle in scene.camera_angles:
            # 获取 angle_id：优先使用 id 字段，其次使用 angle_index
            if isinstance(angle, dict):
                angle_id = angle.get("id") or angle.get("angle_id") or angle.get("angle_index")
            else:
                angle_id = getattr(angle, 'id', None) or getattr(angle, 'angle_index', None)
            
            angle_dict = {
                "angle_id": angle_id,
                "angle_index": angle.get("angle_index") if isinstance(angle, dict) else getattr(angle, 'angle_index', None),
                "angle_name": angle.get("angle_name") if isinstance(angle, dict) else getattr(angle, 'angle_name', None),
                "shot_type": angle.get("shot_type") if isinstance(angle, dict) else getattr(angle, 'shot_type', None),
                "camera_position": angle.get("camera_position") if isinstance(angle, dict) else getattr(angle, 'camera_position', None),
                "camera_height": angle.get("camera_height") if isinstance(angle, dict) else getattr(angle, 'camera_height', None),
                "focal_length": angle.get("focal_length") if isinstance(angle, dict) else getattr(angle, 'focal_length', None),
                "depth_of_field": angle.get("depth_of_field") if isinstance(angle, dict) else getattr(angle, 'depth_of_field', None),
                "composition_description": angle.get("composition_description") if isinstance(angle, dict) else getattr(angle, 'composition_description', None),
            }
            # 添加参考图信息
            image_url = angle.get("image_url") if isinstance(angle, dict) else getattr(angle, 'image_url', None)
            if image_url:
                angle_dict["image_url"] = image_url
                angle_dict["has_reference_image"] = True
            else:
                angle_dict["has_reference_image"] = False
            angles.append(angle_dict)
        return json.dumps(angles, ensure_ascii=False, indent=2)
    
    def _parse_json_response(self, response: str) -> Optional[Dict]:
        """
        解析 LLM 返回的 JSON
        
        使用 json_utils 中的健壮解析器来处理 LLM 生成的常见 JSON 错误，
        包括缺少逗号、尾部逗号、注释等问题。
        """
        result, error = parse_json_safely(response, default=None, repair=True)
        if error and self.streaming:
            # 在流式模式下记录错误以便调试
            pass
        return result
    
    def _invoke_llm(self, prompt: str) -> str:
        """调用 LLM"""
        messages = [
            SystemMessage(content=SHOT_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        
        if self.streaming and self.on_token:
            response_text = ""
            for chunk in self.llm.stream(messages):
                if hasattr(chunk, 'content'):
                    response_text += chunk.content
                    self.on_token(chunk.content)
            return response_text
        else:
            response = self.llm.invoke(messages)
            return response.content
    
    def _find_character_id(self, name: str) -> Optional[int]:
        """
        根据名字查找角色 ID
        
        支持多种匹配方式：
        1. 精确匹配
        2. 去空格匹配
        3. 大小写不敏感匹配
        4. 部分匹配（如果名字包含已知角色名）
        """
        if not name:
            return None
        
        name = name.strip()
        
        # 1. 精确匹配
        if name in self._name_to_id_map:
            return self._name_to_id_map[name]
        
        # 2. 大小写不敏感匹配
        if name.lower() in self._name_to_id_map:
            return self._name_to_id_map[name.lower()]
        
        # 3. 部分匹配：检查名字是否包含已知角色名
        for known_name, char_id in self._name_to_id_map.items():
            if known_name in name or name in known_name:
                return char_id
        
        return None
    
    def _find_prop_id(self, name: str) -> Optional[int]:
        """
        根据名字查找道具 ID
        
        支持多种匹配方式：
        1. 精确匹配
        2. 去空格匹配
        3. 大小写不敏感匹配
        4. 部分匹配
        """
        if not name:
            return None
        
        name = name.strip()
        
        # 1. 精确匹配
        if name in self._prop_name_to_id_map:
            return self._prop_name_to_id_map[name]
        
        # 2. 大小写不敏感匹配
        if name.lower() in self._prop_name_to_id_map:
            return self._prop_name_to_id_map[name.lower()]
        
        # 3. 部分匹配
        for known_name, prop_id in self._prop_name_to_id_map.items():
            if known_name in name or name in known_name:
                return prop_id
        
        return None
    
    def _get_character_main_name(self, char_id: int) -> str:
        """根据角色 ID 获取主名称"""
        return self._id_to_name_map.get(char_id, "")
    
    def _get_prop_main_name(self, prop_id: int) -> str:
        """根据道具 ID 获取主名称"""
        return self._prop_id_to_name_map.get(prop_id, "")
    
    def _process_shot_data(self, shot_data: Dict[str, Any], scene_id: Optional[int] = None) -> ExtractedShot:
        """处理分镜数据，关联角色和道具，构建参考图映射"""
        options = self.state.options or ShotExtractionOptions()
        
        # 处理角色关联 - 增强匹配逻辑
        appearing_characters = []
        seen_char_ids = set()  # 防止重复添加同一角色
        
        for char_data in shot_data.get("appearing_characters", []):
            char_id = char_data.get("character_id")
            char_name = char_data.get("character_name", "")
            final_char_id = None
            final_char_name = ""
            
            # 尝试多种方式匹配角色
            if char_id is not None:
                # 1. 先验证 LLM 返回的 ID 是否有效
                for char in self.state.characters:
                    if char.id == char_id:
                        final_char_id = char_id
                        final_char_name = char.name  # 始终使用主名称
                        break
                
                # 如果 ID 无效，尝试用名字匹配
                if final_char_id is None and char_name:
                    matched_id = self._find_character_id(char_name)
                    if matched_id is not None:
                        final_char_id = matched_id
                        final_char_name = self._get_character_main_name(matched_id)
            
            elif char_name:
                # 没有 ID，直接用名字匹配
                matched_id = self._find_character_id(char_name)
                if matched_id is not None:
                    final_char_id = matched_id
                    final_char_name = self._get_character_main_name(matched_id)
            
            # 只有成功匹配且未重复时才添加
            if final_char_id is not None and final_char_id not in seen_char_ids:
                seen_char_ids.add(final_char_id)
                appearing_characters.append(ShotCharacterInfo(
                    character_id=final_char_id,
                    character_name=final_char_name,
                    position_hint=char_data.get("position_hint"),
                    action=char_data.get("action"),
                    expression=char_data.get("expression"),
                    is_main_focus=char_data.get("is_main_focus", False),
                ))
        
        # 处理道具关联 - 增强匹配逻辑
        appearing_props = []
        seen_prop_ids = set()  # 防止重复添加同一道具
        
        for prop_data in shot_data.get("appearing_props", []):
            prop_id = prop_data.get("prop_id")
            prop_name = prop_data.get("prop_name", "")
            final_prop_id = None
            final_prop_name = ""
            
            # 尝试多种方式匹配道具
            if prop_id is not None:
                # 1. 先验证 LLM 返回的 ID 是否有效
                for prop in self.state.props:
                    if prop.id == prop_id:
                        final_prop_id = prop_id
                        final_prop_name = prop.name  # 始终使用主名称
                        break
                
                # 如果 ID 无效，尝试用名字匹配
                if final_prop_id is None and prop_name:
                    matched_id = self._find_prop_id(prop_name)
                    if matched_id is not None:
                        final_prop_id = matched_id
                        final_prop_name = self._get_prop_main_name(matched_id)
            
            elif prop_name:
                # 没有 ID，直接用名字匹配
                matched_id = self._find_prop_id(prop_name)
                if matched_id is not None:
                    final_prop_id = matched_id
                    final_prop_name = self._get_prop_main_name(matched_id)
            
            # 只有成功匹配且未重复时才添加
            if final_prop_id is not None and final_prop_id not in seen_prop_ids:
                seen_prop_ids.add(final_prop_id)
                appearing_props.append(ShotPropInfo(
                    prop_id=final_prop_id,
                    prop_name=final_prop_name,
                    position_hint=prop_data.get("position_hint"),
                    state=prop_data.get("state"),
                    is_main_focus=prop_data.get("is_main_focus", False),
                ))
        
        # 处理对话说话人
        dialogue_speaker_id = shot_data.get("dialogue_speaker_id")
        dialogue_speaker = shot_data.get("dialogue_speaker", "")
        if not dialogue_speaker_id and dialogue_speaker:
            dialogue_speaker_id = self._find_character_id(dialogue_speaker)
        
        # 处理参考图映射 (reference_images)
        reference_images = shot_data.get("reference_images", [])
        
        # 处理匹配的场景角度
        matched_scene_angle_id = shot_data.get("matched_scene_angle_id")
        
        shot = ExtractedShot(
            shot_number=shot_data.get("shot_number", 1),
            scene_id=scene_id,
            duration_seconds=shot_data.get("duration_seconds", options.default_shot_duration),
            shot_type=shot_data.get("shot_type"),
            camera_angle=shot_data.get("camera_angle"),
            camera_movement=shot_data.get("camera_movement"),
            composition=shot_data.get("composition"),
            focal_length=shot_data.get("focal_length"),
            camera_position=shot_data.get("camera_position"),
            depth_of_field=shot_data.get("depth_of_field"),
            focus_point=shot_data.get("focus_point"),
            action_description=shot_data.get("action_description"),
            dialogue=shot_data.get("dialogue"),
            dialogue_speaker=dialogue_speaker,
            dialogue_speaker_id=dialogue_speaker_id,
            dialogue_type=shot_data.get("dialogue_type"),
            sound_effects=shot_data.get("sound_effects") if options.generate_audio_hints else None,
            bgm_hint=shot_data.get("bgm_hint") if options.generate_audio_hints else None,
            image_prompt=shot_data.get("image_prompt") if options.generate_prompts else None,
            video_prompt=shot_data.get("video_prompt") if options.generate_prompts else None,
            appearing_characters=appearing_characters,
            appearing_props=appearing_props,
        )
        
        # 添加扩展字段到 extra_data
        if reference_images or matched_scene_angle_id:
            shot.extra_data = {
                "reference_images": reference_images,
                "matched_scene_angle_id": matched_scene_angle_id,
            }
        
        return shot
    
    # ========================================================================
    #                              分镜生成
    # ========================================================================
    
    @traceable(name="ShotExtractor.extract_shots_for_scene", run_type="chain")
    def extract_shots_for_scene(self, scene: ExtractedScene) -> List[ExtractedShot]:
        """
        为单个场景提取分镜
        
        Args:
            scene: 场景对象
            
        Returns:
            分镜列表
        """
        options = self.state.options or ShotExtractionOptions()
        characters_json = self._get_characters_json()
        props_json = self._get_props_json()
        scene_angles_json = self._get_scene_angles_json(scene)
        style_info = self._get_style_context()
        
        scene_info = {
            "scene_number": scene.scene_number,
            "name": scene.name,
            "scene_type": scene.scene_type,
            "location": scene.location,
            "time_of_day": scene.time_of_day,
            "weather": scene.weather,
            "atmosphere": scene.atmosphere,
            "description": scene.description,
        }
        
        prompt = BATCH_SHOT_EXTRACTION_PROMPT.format(
            scene_info_json=json.dumps(scene_info, ensure_ascii=False, indent=2),
            characters_json=characters_json,
            props_json=props_json,
            scene_angles_json=scene_angles_json,
            style_info=style_info,
            dialogue_strategy=options.dialogue_shot_strategy,
            scene_number=scene.scene_number,
            scene_text=scene.source_text or scene.description or "",
        )
        
        try:
            response_text = self._invoke_llm(prompt)
            result = self._parse_json_response(response_text)
            
            if not result or "shots" not in result:
                self.state.warnings.append(f"场景 {scene.scene_number} 分镜生成失败")
                return []
            
            shots = []
            shots_data = result.get("shots", [])
            
            for shot_data in shots_data[:options.max_shots_per_scene]:
                shot = self._process_shot_data(shot_data, scene.db_scene_id)
                shots.append(shot)
            
            return shots
            
        except Exception as e:
            self.state.errors.append(f"场景 {scene.scene_number} 分镜生成异常: {str(e)}")
            return []
    
    @traceable(name="ShotExtractor.extract_all_shots", run_type="chain")
    def extract_all_shots(self) -> Dict[str, Any]:
        """
        为所有场景提取分镜
        
        Returns:
            提取结果
        """
        if not self.state.is_loaded:
            return {"success": False, "error": "请先加载场景数据"}
        
        start_time = time.time()
        total_shots = 0
        
        self.state.shots_by_scene = {}
        
        for scene in self.state.scenes:
            shots = self.extract_shots_for_scene(scene)
            self.state.shots_by_scene[scene.scene_number] = shots
            total_shots += len(shots)
        
        self.state.is_shots_generated = True
        
        processing_time = int((time.time() - start_time) * 1000)
        
        return {
            "success": True,
            "scenes_count": len(self.state.scenes),
            "total_shots": total_shots,
            "processing_time_ms": processing_time,
        }
    
    # ========================================================================
    #                              Prompt 生成
    # ========================================================================
    
    @traceable(name="ShotExtractor.generate_prompts", run_type="chain")
    def generate_prompts(self) -> Dict[str, Any]:
        """
        为分镜生成 Prompt
        
        Returns:
            生成结果
        """
        if not self.state.is_shots_generated:
            extract_result = self.extract_all_shots()
            if not extract_result.get("success"):
                return extract_result
        
        anchor = self.state.style_anchor
        if not anchor:
            anchor = StyleAnchorInfo(
                base_style="写实电影",
                style_prompt="cinematic, photorealistic, high quality",
            )
        
        prompts_generated = 0
        
        for scene in self.state.scenes:
            shots = self.state.shots_by_scene.get(scene.scene_number, [])
            
            for shot in shots:
                if shot.image_prompt:
                    continue
                
                # 获取主焦点角色的外貌
                characters_appearance = ""
                for char_info in shot.appearing_characters:
                    if char_info.is_main_focus:
                        for char in self.state.characters:
                            if char.id == char_info.character_id:
                                characters_appearance = f"{char.name}: {char.appearance or '未知外貌'}"
                                if char_info.action:
                                    characters_appearance += f", 动作: {char_info.action}"
                                if char_info.expression:
                                    characters_appearance += f", 表情: {char_info.expression}"
                                break
                
                prompt = SHOT_PROMPT_GENERATION.format(
                    shot_type=shot.shot_type or "medium",
                    camera_angle=shot.camera_angle or "eye_level",
                    camera_movement=shot.camera_movement or "static",
                    action_description=shot.action_description or "",
                    composition=shot.composition or "",
                    characters_appearance=characters_appearance or "无特定角色",
                    base_style=anchor.base_style or "",
                    style_prompt=anchor.style_prompt or "",
                    lighting_style=anchor.lighting_style or "",
                    negative_prompt=anchor.negative_prompt or "",
                    location=scene.location or "未知",
                    time_of_day=scene.time_of_day or "day",
                    weather=scene.weather or "",
                    atmosphere=scene.atmosphere or "",
                )
                
                try:
                    response_text = self._invoke_llm(prompt)
                    result = self._parse_json_response(response_text)
                    if result:
                        shot.image_prompt = result.get("image_prompt", "")
                        shot.video_prompt = result.get("video_prompt", "")
                        prompts_generated += 1
                except Exception as e:
                    self.state.warnings.append(
                        f"场景 {scene.scene_number} 分镜 {shot.shot_number} Prompt 生成失败"
                    )
        
        self.state.is_prompts_generated = True
        
        return {
            "success": True,
            "prompts_generated": prompts_generated,
        }
    
    # ========================================================================
    #                              完整流程
    # ========================================================================
    
    @traceable(name="ShotExtractor.extract", run_type="chain")
    def extract(self, generate_prompts: bool = True) -> Dict[str, Any]:
        """
        执行完整提取流程
        
        Args:
            generate_prompts: 是否生成 Prompt
            
        Returns:
            提取结果
        """
        start_time = time.time()
        
        # 提取分镜
        result = self.extract_all_shots()
        if not result.get("success"):
            return result
        
        # 生成 Prompt
        options = self.state.options or ShotExtractionOptions()
        if generate_prompts and options.generate_prompts:
            self.generate_prompts()
        
        processing_time = int((time.time() - start_time) * 1000)
        
        total_shots = sum(len(shots) for shots in self.state.shots_by_scene.values())
        
        return {
            "success": True,
            "scenes_count": len(self.state.scenes),
            "total_shots": total_shots,
            "processing_time_ms": processing_time,
        }
    
    # ========================================================================
    #                              结果获取
    # ========================================================================
    
    def get_all_shots(self) -> List[ExtractedShot]:
        """获取所有分镜（平铺列表）"""
        all_shots = []
        for scene_number in sorted(self.state.shots_by_scene.keys()):
            all_shots.extend(self.state.shots_by_scene[scene_number])
        return all_shots
    
    def get_shots_by_scene(self) -> Dict[int, List[ExtractedShot]]:
        """获取按场景分组的分镜"""
        return self.state.shots_by_scene
    
    def get_result(self) -> ShotExtractionResult:
        """获取完整的提取结果"""
        all_shots = self.get_all_shots()
        
        # 计算统计信息
        total_duration = sum(shot.duration_seconds for shot in all_shots)
        
        # 统计角色出场
        char_appearances = {}
        for shot in all_shots:
            for char in shot.appearing_characters:
                char_appearances[char.character_id] = char_appearances.get(char.character_id, 0) + 1
        
        # 统计道具出场
        prop_appearances = {}
        for shot in all_shots:
            for prop in shot.appearing_props:
                prop_appearances[prop.prop_id] = prop_appearances.get(prop.prop_id, 0) + 1
        
        # 统计每个场景的分镜数
        shots_per_scene = {
            scene_num: len(shots) 
            for scene_num, shots in self.state.shots_by_scene.items()
        }
        
        metadata = ShotExtractionMetadata(
            total_scenes=len(self.state.scenes),
            total_shots=len(all_shots),
            total_duration_seconds=total_duration,
            character_appearances=char_appearances,
            prop_appearances=prop_appearances,
            shots_per_scene=shots_per_scene,
        )
        
        # 构建包含 shots 的场景数据
        scenes_with_shots = []
        for scene in self.state.scenes:
            scene_dict = scene.to_dict()
            scene_dict["shots"] = [
                shot.to_dict() 
                for shot in self.state.shots_by_scene.get(scene.scene_number, [])
            ]
            scenes_with_shots.append(scene_dict)
        
        return ShotExtractionResult(
            success=True,
            scenes_with_shots=scenes_with_shots,
            all_shots=all_shots,
            metadata=metadata,
            warnings=self.state.warnings,
            errors=self.state.errors,
            formatted_output=self.format_output(),
        )
    
    def format_output(self) -> str:
        """格式化输出结果"""
        lines = []
        lines.append("=" * 60)
        lines.append("🎞️ 分镜提取结果")
        lines.append("=" * 60)
        
        total_shots = sum(len(shots) for shots in self.state.shots_by_scene.values())
        lines.append(f"\n[CHART] 统计: {len(self.state.scenes)} 个场景, {total_shots} 个分镜")
        
        for scene in self.state.scenes:
            shots = self.state.shots_by_scene.get(scene.scene_number, [])
            lines.append(f"\n🎬 场景 {scene.scene_number}: **{scene.name}**")
            lines.append("-" * 40)
            lines.append(f"   📍 地点: {scene.location or '未设置'}")
            lines.append(f"   🎞️ 分镜数: {len(shots)}")
            
            # 显示前5个分镜
            for shot in shots[:5]:
                shot_emoji = "🎬"
                if shot.shot_type == "close_up":
                    shot_emoji = "👁️"
                elif shot.shot_type in ("wide", "extreme_wide"):
                    shot_emoji = "🌄"
                elif shot.shot_type == "pov":
                    shot_emoji = "👤"
                
                action = shot.action_description or ""
                action = action[:35] + "..." if len(action) > 35 else action
                
                char_count = len(shot.appearing_characters)
                char_info = f" [{char_count}人]" if char_count > 0 else ""
                
                lines.append(f"      {shot_emoji} [{shot.shot_number}] {shot.shot_type or 'medium'}{char_info}: {action}")
            
            if len(shots) > 5:
                lines.append(f"      ... 还有 {len(shots) - 5} 个分镜")
        
        if self.state.warnings:
            lines.append(f"\n[WARN]️ 警告 ({len(self.state.warnings)} 条):")
            for warning in self.state.warnings[:5]:
                lines.append(f"   - {warning}")
        
        if self.state.errors:
            lines.append(f"\n❌ 错误 ({len(self.state.errors)} 条):")
            for error in self.state.errors[:5]:
                lines.append(f"   - {error}")
        
        return "\n".join(lines)

