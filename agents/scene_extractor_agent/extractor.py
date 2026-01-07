# -*- coding: utf-8 -*-
"""
🎬 场景核心提取器

从剧本内容中提取场景信息的核心逻辑
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from langsmith import traceable

from agents.shared_models import (
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    PropInfo,
    SceneSegment,
    SceneCameraAngle,
    ExtractedScene,
    SceneExtractorState,
    SceneExtractionMetadata,
    SceneExtractionResult,
)
from agents.scene_extractor_agent.prompts import (
    SCENE_SYSTEM_PROMPT,
    SCREENPLAY_SCENE_SPLIT_PROMPT,
    SCENE_ANALYSIS_PROMPT,
    SCENE_PROMPT_GENERATION,
    CAMERA_ANGLES_GENERATION,
    BATCH_SCENE_EXTRACTION_PROMPT,
    get_style_info,
    DEFAULT_STYLE_INFO,
)


class SceneExtractor:
    """
    场景提取器
    
    从剧本内容中提取场景信息
    
    工作流程:
    1. 加载剧本内容
    2. 识别场景边界
    3. 分析场景信息
    4. 生成场景 Prompt
    5. 生成多角度镜头
    
    支持两种模式:
    - 分步模式: 逐步调用各阶段方法
    - 批量模式: 一次调用完成所有步骤
    """
    
    def __init__(
        self,
        llm,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
        max_content_length: int = 60000,
    ):
        """
        初始化提取器
        
        Args:
            llm: LangChain LLM 实例
            streaming: 是否启用流式输出
            on_token: Token 回调函数
            max_content_length: 最大内容长度
        """
        self.llm = llm
        self.streaming = streaming
        self.on_token = on_token
        self.max_content_length = max_content_length
        
        # 状态
        self.state = SceneExtractorState()
        
        # 角色名索引
        self._name_to_id_map: Dict[str, int] = {}
        
        # 道具名索引
        self._prop_name_to_id_map: Dict[str, int] = {}
    
    # ========================================================================
    #                              输入处理
    # ========================================================================
    
    def load_screenplay(
        self,
        screenplay: str,
        source_file: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        加载剧本内容
        
        Args:
            screenplay: 剧本文本内容（Markdown 格式）
            source_file: 源文件路径（可选）
            
        Returns:
            加载结果
        """
        self.state.reset()
        
        # 截断过长内容
        if len(screenplay) > self.max_content_length:
            screenplay = screenplay[:self.max_content_length]
            self.state.warnings.append(
                f"内容过长，已截断至 {self.max_content_length} 字符"
            )
        
        self.state.screenplay = screenplay
        self.state.screenplay_length = len(screenplay)
        self.state.source_file = source_file
        self.state.is_loaded = True
        
        return {
            "success": True,
            "screenplay_length": self.state.screenplay_length,
            "source_file": source_file,
        }
    
    def set_characters(self, characters: List[CharacterInfo]):
        """设置角色列表"""
        self.state.characters = characters
        
        # 构建名字索引
        self._name_to_id_map = {}
        for char in characters:
            for name in char.get_all_names():
                if name:
                    self._name_to_id_map[name] = char.id
    
    def set_style(self, style_anchor: StyleAnchorInfo):
        """设置风格锚点"""
        self.state.style_anchor = style_anchor
    
    def set_project_meta(self, project_meta: ProjectMetaInfo):
        """设置项目元数据"""
        self.state.project_meta = project_meta
    
    def set_props(self, props: List[PropInfo]):
        """设置道具列表"""
        self.state.props = props
        
        # 构建道具名索引
        self._prop_name_to_id_map = {}
        for prop in props:
            if prop.name:
                self._prop_name_to_id_map[prop.name] = prop.id
    
    # ========================================================================
    #                              辅助方法
    # ========================================================================
    
    def _get_project_context(self) -> Dict[str, str]:
        """获取项目上下文信息"""
        meta = self.state.project_meta
        return {
            "era": meta.era if meta else "未指定",
            "genre": meta.genre if meta else "未指定",
            "tone": meta.tone if meta else "未指定",
            "world_setting": f"世界观: {meta.world_setting}" if meta and meta.world_setting else "",
        }
    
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
        
        if anchor and anchor.base_style:
            return get_style_info(anchor.base_style)
        
        return DEFAULT_STYLE_INFO
    
    def _get_characters_json(self) -> str:
        """获取角色列表 JSON"""
        chars = []
        for char in self.state.characters:
            chars.append({
                "id": char.id,
                "name": char.name,
                "aliases": char.name_aliases,
                "gender": char.gender,
                "role_type": char.role_type,
                "appearance": char.appearance,
            })
        return json.dumps(chars, ensure_ascii=False, indent=2) if chars else "[]"
    
    def _get_props_json(self) -> str:
        """获取道具列表 JSON"""
        if not self.state.props:
            return "[]"
        
        props = []
        for prop in self.state.props:
            props.append({
                "id": prop.id,
                "name": prop.name,
                "category": prop.category,
                "description": prop.description,
            })
        return json.dumps(props, ensure_ascii=False, indent=2)
    
    def _parse_json_response(self, response: str) -> Optional[Dict]:
        """解析 LLM 返回的 JSON"""
        # 尝试提取 JSON 块
        json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            json_str = response.strip()
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            try:
                json_str = re.sub(r'//.*$', '', json_str, flags=re.MULTILINE)
                json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
                return json.loads(json_str)
            except:
                return None
    
    def _invoke_llm(self, prompt: str) -> str:
        """调用 LLM"""
        messages = [
            SystemMessage(content=SCENE_SYSTEM_PROMPT),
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
        """根据名字查找角色 ID"""
        if not name:
            return None
        return self._name_to_id_map.get(name)
    
    # ========================================================================
    #                              Stage 1: 场景识别
    # ========================================================================
    
    @traceable(name="SceneExtractor.split_scenes", run_type="chain")
    def split_scenes(self) -> Dict[str, Any]:
        """
        Stage 1: 从剧本识别场景边界
        
        Returns:
            识别结果
        """
        if not self.state.is_loaded:
            return {"success": False, "error": "请先加载剧本内容"}
        
        context = self._get_project_context()
        
        prompt = SCREENPLAY_SCENE_SPLIT_PROMPT.format(
            era=context["era"],
            genre=context["genre"],
            tone=context["tone"],
            world_setting=context["world_setting"],
            screenplay_content=self.state.screenplay,
        )
        
        try:
            response_text = self._invoke_llm(prompt)
            result = self._parse_json_response(response_text)
            
            if not result:
                self.state.errors.append("无法解析场景识别结果")
                return {
                    "success": False,
                    "error": "无法解析场景识别结果",
                    "raw_response": response_text[:500],
                }
            
            scenes_data = result.get("scenes", [])
            self.state.segments = []
            
            for scene_data in scenes_data:
                segment = SceneSegment(
                    segment_index=scene_data.get("scene_index", len(self.state.segments)),
                    start_position=scene_data.get("start_line", 0),
                    end_position=scene_data.get("end_line", 0),
                    text_content=scene_data.get("text_content", ""),
                    transition_type="scene_start",
                    transition_hint=scene_data.get("scene_marker", ""),
                )
                self.state.segments.append(segment)
            
            self.state.is_split = True
            
            return {
                "success": True,
                "segments_count": len(self.state.segments),
            }
            
        except Exception as e:
            self.state.errors.append(str(e))
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    #                              Stage 2: 场景分析
    # ========================================================================
    
    @traceable(name="SceneExtractor.analyze_scenes", run_type="chain")
    def analyze_scenes(self) -> Dict[str, Any]:
        """
        Stage 2: 分析每个场景的详细信息
        
        Returns:
            分析结果
        """
        if not self.state.is_split:
            split_result = self.split_scenes()
            if not split_result.get("success"):
                return split_result
        
        context = self._get_project_context()
        characters_json = self._get_characters_json()
        props_json = self._get_props_json()
        
        self.state.scenes = []
        
        for i, segment in enumerate(self.state.segments):
            prompt = SCENE_ANALYSIS_PROMPT.format(
                era=context["era"],
                tone=context["tone"],
                characters_json=characters_json,
                props_json=props_json,
                scene_text=segment.text_content,
            )
            
            try:
                response_text = self._invoke_llm(prompt)
                result = self._parse_json_response(response_text)
                
                if not result:
                    self.state.warnings.append(f"场景 {i+1} 分析失败")
                    scene = ExtractedScene(
                        scene_number=i + 1,
                        name=f"场景 {i + 1}",
                        source_text=segment.text_content,
                        source_start_pos=segment.start_position,
                        source_end_pos=segment.end_position,
                    )
                else:
                    scene = ExtractedScene(
                        scene_number=i + 1,
                        name=result.get("name", f"场景 {i + 1}"),
                        scene_type=result.get("scene_type"),
                        location=result.get("location"),
                        time_period=result.get("time_period"),
                        time_of_day=result.get("time_of_day"),
                        weather=result.get("weather"),
                        atmosphere=result.get("atmosphere"),
                        environment_elements=result.get("environment_elements"),
                        spatial_structure=result.get("spatial_structure"),
                        lighting_description=result.get("lighting_description"),
                        texture_quality=result.get("texture_quality"),
                        matched_props=result.get("matched_props", []),
                        description=result.get("description"),
                        appearing_character_ids=result.get("appearing_character_ids", []),
                        source_text=segment.text_content,
                        source_start_pos=segment.start_position,
                        source_end_pos=segment.end_position,
                    )
                
                self.state.scenes.append(scene)
                
            except Exception as e:
                self.state.errors.append(f"场景 {i+1} 分析异常: {str(e)}")
                scene = ExtractedScene(
                    scene_number=i + 1,
                    name=f"场景 {i + 1}",
                    source_text=segment.text_content,
                )
                self.state.scenes.append(scene)
        
        self.state.is_analyzed = True
        
        return {
            "success": True,
            "scenes_count": len(self.state.scenes),
        }
    
    # ========================================================================
    #                              Stage 3: Prompt 生成
    # ========================================================================
    
    @traceable(name="SceneExtractor.generate_prompts", run_type="chain")
    def generate_prompts(self) -> Dict[str, Any]:
        """
        Stage 3: 为每个场景生成 Prompt
        
        Returns:
            生成结果
        """
        if not self.state.is_analyzed:
            analyze_result = self.analyze_scenes()
            if not analyze_result.get("success"):
                return analyze_result
        
        style_info = self._get_style_context()
        prompts_generated = 0
        
        for scene in self.state.scenes:
            if scene.prompt:
                continue
            
            prompt = SCENE_PROMPT_GENERATION.format(
                scene_name=scene.name,
                scene_type=scene.scene_type or "室内",
                location=scene.location or "未知",
                time_of_day=scene.time_of_day or "day",
                weather=scene.weather or "晴朗",
                atmosphere=scene.atmosphere or "平静",
                environment_elements=scene.environment_elements or "",
                spatial_structure=scene.spatial_structure or "",
                lighting_description=scene.lighting_description or "",
                texture_quality=scene.texture_quality or "",
                matched_props=", ".join(scene.matched_props) if scene.matched_props else "无",
                style_info=style_info,
            )
            
            try:
                response_text = self._invoke_llm(prompt)
                result = self._parse_json_response(response_text)
                if result and "prompt" in result:
                    scene.prompt = result["prompt"]
                    prompts_generated += 1
            except Exception as e:
                self.state.warnings.append(f"场景 {scene.scene_number} Prompt 生成失败: {str(e)}")
        
        self.state.is_prompts_generated = True
        
        return {
            "success": True,
            "prompts_generated": prompts_generated,
        }
    
    # ========================================================================
    #                              Stage 4: 多角度镜头生成
    # ========================================================================
    
    @traceable(name="SceneExtractor.generate_camera_angles", run_type="chain")
    def generate_camera_angles(self) -> Dict[str, Any]:
        """
        Stage 4: 为每个场景生成多角度镜头
        
        Returns:
            生成结果
        """
        if not self.state.is_prompts_generated:
            prompts_result = self.generate_prompts()
            if not prompts_result.get("success"):
                return prompts_result
        
        style_info = self._get_style_context()
        angles_generated = 0
        
        for scene in self.state.scenes:
            if scene.camera_angles:
                continue
            
            prompt = CAMERA_ANGLES_GENERATION.format(
                scene_name=scene.name,
                scene_type=scene.scene_type or "室内",
                location=scene.location or "未知",
                environment_elements=scene.environment_elements or "",
                spatial_structure=scene.spatial_structure or "",
                lighting_description=scene.lighting_description or "",
                style_info=style_info,
            )
            
            try:
                response_text = self._invoke_llm(prompt)
                result = self._parse_json_response(response_text)
                
                if result and "camera_angles" in result:
                    for angle_data in result["camera_angles"]:
                        angle = SceneCameraAngle(
                            angle_index=angle_data.get("angle_index", len(scene.camera_angles)),
                            angle_name=angle_data.get("angle_name", ""),
                            shot_type=angle_data.get("shot_type", "wide"),
                            camera_position=angle_data.get("camera_position"),
                            camera_height=angle_data.get("camera_height"),
                            focal_length=angle_data.get("focal_length"),
                            shooting_distance=angle_data.get("shooting_distance"),
                            depth_of_field=angle_data.get("depth_of_field"),
                            focus_point=angle_data.get("focus_point"),
                            camera_angle_sentence=angle_data.get("camera_angle_sentence"),
                            composition_description=angle_data.get("composition_description"),
                            prompt=angle_data.get("prompt"),
                        )
                        scene.camera_angles.append(angle)
                        angles_generated += 1
            except Exception as e:
                self.state.warnings.append(f"场景 {scene.scene_number} 多角度镜头生成失败: {str(e)}")
        
        self.state.is_camera_angles_generated = True
        
        return {
            "success": True,
            "angles_generated": angles_generated,
        }
    
    # ========================================================================
    #                              批量提取
    # ========================================================================
    
    @traceable(name="SceneExtractor.extract_batch", run_type="chain")
    def extract_batch(self) -> Dict[str, Any]:
        """
        批量提取模式：一次 LLM 调用完成所有场景提取
        
        Returns:
            提取结果
        """
        if not self.state.is_loaded:
            return {"success": False, "error": "请先加载剧本内容"}
        
        start_time = time.time()
        
        context = self._get_project_context()
        characters_json = self._get_characters_json()
        props_json = self._get_props_json()
        style_info = self._get_style_context()
        
        prompt = BATCH_SCENE_EXTRACTION_PROMPT.format(
            era=context["era"],
            genre=context["genre"],
            tone=context["tone"],
            world_setting=context["world_setting"],
            characters_json=characters_json,
            props_json=props_json,
            style_info=style_info,
            screenplay_content=self.state.screenplay,
        )
        
        try:
            response_text = self._invoke_llm(prompt)
            result = self._parse_json_response(response_text)
            
            if not result or "scenes" not in result:
                self.state.errors.append("无法解析批量提取结果")
                return {
                    "success": False,
                    "error": "无法解析批量提取结果",
                    "raw_response": response_text[:500],
                }
            
            self.state.scenes = []
            scenes_data = result.get("scenes", [])
            
            for scene_data in scenes_data:
                # 处理多角度镜头
                camera_angles = []
                for angle_data in scene_data.get("camera_angles", []):
                    camera_angles.append(SceneCameraAngle(
                        angle_index=angle_data.get("angle_index", len(camera_angles)),
                        angle_name=angle_data.get("angle_name", ""),
                        shot_type=angle_data.get("shot_type", "wide"),
                        camera_position=angle_data.get("camera_position"),
                        camera_height=angle_data.get("camera_height"),
                        focal_length=angle_data.get("focal_length"),
                        shooting_distance=angle_data.get("shooting_distance"),
                        depth_of_field=angle_data.get("depth_of_field"),
                        focus_point=angle_data.get("focus_point"),
                        camera_angle_sentence=angle_data.get("camera_angle_sentence"),
                        composition_description=angle_data.get("composition_description"),
                        prompt=angle_data.get("prompt"),
                    ))
                
                scene = ExtractedScene(
                    scene_number=scene_data.get("scene_number", len(self.state.scenes) + 1),
                    name=scene_data.get("name", f"场景 {len(self.state.scenes) + 1}"),
                    scene_type=scene_data.get("scene_type"),
                    location=scene_data.get("location"),
                    time_period=scene_data.get("time_period"),
                    time_of_day=scene_data.get("time_of_day"),
                    weather=scene_data.get("weather"),
                    atmosphere=scene_data.get("atmosphere"),
                    environment_elements=scene_data.get("environment_elements"),
                    spatial_structure=scene_data.get("spatial_structure"),
                    lighting_description=scene_data.get("lighting_description"),
                    texture_quality=scene_data.get("texture_quality"),
                    matched_props=scene_data.get("matched_props", []),
                    description=scene_data.get("description"),
                    prompt=scene_data.get("prompt"),
                    camera_angles=camera_angles,
                    appearing_character_ids=scene_data.get("appearing_character_ids", []),
                    source_text=scene_data.get("source_text"),
                )
                self.state.scenes.append(scene)
            
            self.state.is_split = True
            self.state.is_analyzed = True
            self.state.is_prompts_generated = True
            self.state.is_camera_angles_generated = True
            
            processing_time = int((time.time() - start_time) * 1000)
            
            return {
                "success": True,
                "scenes_count": len(self.state.scenes),
                "total_camera_angles": sum(len(s.camera_angles) for s in self.state.scenes),
                "processing_time_ms": processing_time,
            }
            
        except Exception as e:
            self.state.errors.append(str(e))
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    #                              完整流程
    # ========================================================================
    
    @traceable(name="SceneExtractor.extract", run_type="chain")
    def extract(self, batch_mode: bool = True) -> Dict[str, Any]:
        """
        执行完整提取流程
        
        Args:
            batch_mode: 是否使用批量模式
            
        Returns:
            提取结果
        """
        start_time = time.time()
        
        if batch_mode:
            result = self.extract_batch()
        else:
            # 分步模式
            result = self.split_scenes()
            if not result.get("success"):
                return result
            
            result = self.analyze_scenes()
            if not result.get("success"):
                return result
            
            result = self.generate_prompts()
            if not result.get("success"):
                return result
            
            result = self.generate_camera_angles()
        
        processing_time = int((time.time() - start_time) * 1000)
        
        return {
            "success": True,
            "scenes_count": len(self.state.scenes),
            "total_camera_angles": sum(len(s.camera_angles) for s in self.state.scenes),
            "processing_time_ms": processing_time,
        }
    
    # ========================================================================
    #                              结果获取
    # ========================================================================
    
    def get_scenes(self) -> List[ExtractedScene]:
        """获取提取的场景列表"""
        return self.state.scenes
    
    def get_result(self) -> SceneExtractionResult:
        """获取完整的提取结果"""
        total_angles = sum(len(s.camera_angles) for s in self.state.scenes)
        
        # 统计角色出场
        char_appearances = {}
        for scene in self.state.scenes:
            for char_id in scene.appearing_character_ids:
                char_appearances[char_id] = char_appearances.get(char_id, 0) + 1
        
        # 统计道具匹配
        prop_matches = {}
        for scene in self.state.scenes:
            for prop_name in scene.matched_props:
                prop_matches[prop_name] = prop_matches.get(prop_name, 0) + 1
        
        metadata = SceneExtractionMetadata(
            total_scenes=len(self.state.scenes),
            total_camera_angles=total_angles,
            character_appearances=char_appearances,
            prop_matches=prop_matches,
            coverage_ratio=1.0,
        )
        
        return SceneExtractionResult(
            success=True,
            scenes=self.state.scenes,
            metadata=metadata,
            warnings=self.state.warnings,
            errors=self.state.errors,
            formatted_output=self.format_output(),
        )
    
    def format_output(self) -> str:
        """格式化输出结果"""
        lines = []
        lines.append("=" * 60)
        lines.append("🎬 场景提取结果")
        lines.append("=" * 60)
        
        total_angles = sum(len(s.camera_angles) for s in self.state.scenes)
        lines.append(f"\n📊 统计: {len(self.state.scenes)} 个场景, {total_angles} 个镜头角度")
        
        time_emoji = {
            "dawn": "🌅",
            "morning": "🌄",
            "noon": "☀️",
            "afternoon": "🌤️",
            "dusk": "🌆",
            "night": "🌙",
        }
        
        for scene in self.state.scenes:
            emoji = time_emoji.get(scene.time_of_day, "🎬")
            lines.append(f"\n{emoji} 场景 {scene.scene_number}: **{scene.name}**")
            lines.append("-" * 40)
            lines.append(f"   📍 地点: {scene.location or '未设置'}")
            lines.append(f"   🏠 类型: {scene.scene_type or '未设置'}")
            lines.append(f"   🕐 时间: {scene.time_of_day or '未设置'}")
            lines.append(f"   ✨ 氛围: {scene.atmosphere or '未设置'}")
            lines.append(f"   📷 镜头角度: {len(scene.camera_angles)}")
            
            if scene.description:
                desc = scene.description[:60] + "..." if len(scene.description) > 60 else scene.description
                lines.append(f"   📝 {desc}")
            
            # 显示镜头角度
            for angle in scene.camera_angles[:3]:
                lines.append(f"      📐 [{angle.angle_name}] {angle.shot_type}")
            
            if len(scene.camera_angles) > 3:
                lines.append(f"      ... 还有 {len(scene.camera_angles) - 3} 个角度")
        
        if self.state.warnings:
            lines.append(f"\n⚠️ 警告 ({len(self.state.warnings)} 条):")
            for warning in self.state.warnings[:5]:
                lines.append(f"   - {warning}")
        
        if self.state.errors:
            lines.append(f"\n❌ 错误 ({len(self.state.errors)} 条):")
            for error in self.state.errors[:5]:
                lines.append(f"   - {error}")
        
        return "\n".join(lines)

