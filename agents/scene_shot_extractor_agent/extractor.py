# -*- coding: utf-8 -*-
"""
🎬 场景与分镜头核心提取器

实现从小说内容中提取场景和分镜头的核心逻辑
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from langsmith import traceable

from agents.scene_shot_extractor_agent.models import (
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    PropInfo,
    ExtractionOptions,
    SceneSegment,
    ExtractedScene,
    ExtractedShot,
    ShotCharacterInfo,
    ShotPropInfo,
    ExtractionState,
    ExtractionMetadata,
    SceneExtractionResult,
    SceneCameraAngle,
)
from agents.scene_shot_extractor_agent.prompts import (
    SYSTEM_PROMPT,
    SCENE_SPLIT_PROMPT,
    SCENE_ANALYSIS_PROMPT,
    SHOT_GENERATION_PROMPT,
    SCENE_PROMPT_GENERATION,
    SHOT_PROMPT_GENERATION,
    BATCH_SCENE_SHOT_EXTRACTION_PROMPT,
    get_style_info,
    DEFAULT_STYLE_INFO,
)


class SceneShotExtractor:
    """
    场景与分镜头提取器
    
    从小说内容中提取场景和分镜头信息
    
    工作流程:
    1. 加载内容和配置
    2. 场景切分（识别场景边界）
    3. 场景分析（提取场景信息）
    4. 分镜生成（为每个场景生成分镜头）
    5. 提示词生成（生成绘画提示词）
    
    支持两种模式:
    - 分步模式: 逐步调用各阶段方法
    - 批量模式: 一次调用完成所有步骤
    """
    
    def __init__(
        self,
        llm,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
        max_content_length: int = 50000,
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
        self.state = ExtractionState()
        
        # 角色名索引（用于快速匹配）
        self._name_to_id_map: Dict[str, int] = {}
        
        # 道具名索引
        self._prop_name_to_id_map: Dict[str, int] = {}
    
    # ========================================================================
    #                              输入处理
    # ========================================================================
    
    def load_content(
        self,
        content: str,
        source_file: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        加载小说内容
        
        Args:
            content: 小说文本内容
            source_file: 源文件路径（可选）
            
        Returns:
            加载结果
        """
        self.state.reset()
        
        # 截断过长内容
        if len(content) > self.max_content_length:
            content = content[:self.max_content_length]
            self.state.warnings.append(
                f"内容过长，已截断至 {self.max_content_length} 字符"
            )
        
        self.state.content = content
        self.state.content_length = len(content)
        self.state.source_file = source_file
        self.state.is_loaded = True
        
        return {
            "success": True,
            "content_length": self.state.content_length,
            "source_file": source_file,
        }
    
    def set_characters(self, characters: List[CharacterInfo]):
        """
        设置角色列表
        
        Args:
            characters: 角色信息列表
        """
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
    
    def set_options(self, options: ExtractionOptions):
        """设置提取选项"""
        self.state.options = options
    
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
        """获取风格上下文（包含详细风格描述）"""
        anchor = self.state.style_anchor
        if anchor:
            context = f"风格名称: {anchor.base_style or '自定义风格'}\n"
            
            # 优先使用详细风格描述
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
        
        # 尝试从风格名称获取预设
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
                "personality": char.personality,
            })
        return json.dumps(chars, ensure_ascii=False, indent=2)
    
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
            # 尝试直接解析
            json_str = response.strip()
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            # 尝试修复常见问题
            try:
                # 移除可能的注释
                json_str = re.sub(r'//.*$', '', json_str, flags=re.MULTILINE)
                # 移除尾随逗号
                json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
                return json.loads(json_str)
            except:
                return None
    
    def _invoke_llm(self, prompt: str) -> str:
        """调用 LLM"""
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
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
    
    def _number_paragraphs(self, content: str) -> Tuple[str, List[str]]:
        """
        给段落添加编号
        
        Returns:
            (numbered_content, paragraphs_list)
        """
        # 按空行分割段落
        paragraphs = re.split(r'\n\s*\n', content)
        paragraphs = [p.strip() for p in paragraphs if p.strip()]
        
        numbered_lines = []
        for i, para in enumerate(paragraphs, 1):
            numbered_lines.append(f"[{i}] {para}")
        
        return "\n\n".join(numbered_lines), paragraphs
    
    def _find_character_id(self, name: str) -> Optional[int]:
        """根据名字查找角色 ID"""
        if not name:
            return None
        return self._name_to_id_map.get(name)
    
    def _find_prop_id(self, name: str) -> Optional[int]:
        """根据名字查找道具 ID"""
        if not name:
            return None
        return self._prop_name_to_id_map.get(name)
    
    # ========================================================================
    #                              Stage 1: 场景切分
    # ========================================================================
    
    @traceable(name="SceneShotExtractor.split_scenes", run_type="chain")
    def split_scenes(self) -> Dict[str, Any]:
        """
        Stage 1: 场景切分
        
        识别场景边界，将内容切分为多个场景片段
        
        Returns:
            切分结果
        """
        if not self.state.is_loaded:
            return {"success": False, "error": "请先加载内容"}
        
        context = self._get_project_context()
        numbered_content, paragraphs = self._number_paragraphs(self.state.content)
        
        prompt = SCENE_SPLIT_PROMPT.format(
            era=context["era"],
            genre=context["genre"],
            tone=context["tone"],
            world_setting=context["world_setting"],
            numbered_content=numbered_content,
        )
        
        try:
            response_text = self._invoke_llm(prompt)
            result = self._parse_json_response(response_text)
            
            if not result:
                self.state.errors.append("无法解析场景切分结果")
                return {
                    "success": False,
                    "error": "无法解析场景切分结果",
                    "raw_response": response_text[:500],
                }
            
            # 解析场景片段
            segments_data = result.get("segments", [])
            self.state.segments = []
            
            for seg_data in segments_data:
                start_para = seg_data.get("start_paragraph", 1) - 1
                end_para = seg_data.get("end_paragraph", len(paragraphs))
                
                # 合并段落文本
                start_para = max(0, min(start_para, len(paragraphs) - 1))
                end_para = max(start_para + 1, min(end_para, len(paragraphs)))
                text_content = "\n\n".join(paragraphs[start_para:end_para])
                
                segment = SceneSegment(
                    segment_index=seg_data.get("segment_index", len(self.state.segments)),
                    start_position=start_para,
                    end_position=end_para,
                    text_content=text_content,
                    transition_type=seg_data.get("transition_type", "scene_start"),
                    transition_hint=seg_data.get("transition_hint", ""),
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
    
    @traceable(name="SceneShotExtractor.analyze_scenes", run_type="chain")
    def analyze_scenes(self) -> Dict[str, Any]:
        """
        Stage 2: 场景分析
        
        为每个场景片段提取结构化信息
        
        Returns:
            分析结果
        """
        if not self.state.is_split:
            # 如果未切分，先执行切分
            split_result = self.split_scenes()
            if not split_result.get("success"):
                return split_result
        
        context = self._get_project_context()
        characters_json = self._get_characters_json()
        
        self.state.scenes = []
        
        for i, segment in enumerate(self.state.segments):
            prompt = SCENE_ANALYSIS_PROMPT.format(
                era=context["era"],
                tone=context["tone"],
                characters_json=characters_json,
                scene_text=segment.text_content,
            )
            
            try:
                response_text = self._invoke_llm(prompt)
                result = self._parse_json_response(response_text)
                
                if not result:
                    self.state.warnings.append(f"场景 {i+1} 分析失败")
                    # 创建默认场景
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
                        location=result.get("location"),
                        time_period=result.get("time_period"),
                        time_of_day=result.get("time_of_day"),
                        weather=result.get("weather"),
                        atmosphere=result.get("atmosphere"),
                        description=result.get("description"),
                        appearing_character_ids=result.get("appearing_character_ids", []),
                        source_text=segment.text_content,
                        source_start_pos=segment.start_position,
                        source_end_pos=segment.end_position,
                    )
                
                self.state.scenes.append(scene)
                
            except Exception as e:
                self.state.errors.append(f"场景 {i+1} 分析异常: {str(e)}")
                # 创建默认场景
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
    #                              Stage 3: 分镜生成
    # ========================================================================
    
    @traceable(name="SceneShotExtractor.generate_shots", run_type="chain")
    def generate_shots(self) -> Dict[str, Any]:
        """
        Stage 3: 分镜生成
        
        为每个场景生成分镜头序列
        
        Returns:
            生成结果
        """
        if not self.state.is_analyzed:
            analyze_result = self.analyze_scenes()
            if not analyze_result.get("success"):
                return analyze_result
        
        characters_json = self._get_characters_json()
        props_json = self._get_props_json()
        style_info = self._get_style_context()
        options = self.state.options or ExtractionOptions()
        
        total_shots = 0
        
        for scene in self.state.scenes:
            scene_info = {
                "name": scene.name,
                "location": scene.location,
                "time_of_day": scene.time_of_day,
                "weather": scene.weather,
                "atmosphere": scene.atmosphere,
            }
            
            prompt = SHOT_GENERATION_PROMPT.format(
                scene_info_json=json.dumps(scene_info, ensure_ascii=False),
                characters_json=characters_json,
                props_json=props_json,
                style_info=style_info,
                scene_text=scene.source_text or "",
            )
            
            try:
                response_text = self._invoke_llm(prompt)
                result = self._parse_json_response(response_text)
                
                if not result or "shots" not in result:
                    self.state.warnings.append(f"场景 {scene.scene_number} 分镜生成失败")
                    continue
                
                shots_data = result.get("shots", [])
                scene.shots = []
                
                for shot_data in shots_data[:options.max_shots_per_scene]:
                    # 处理角色关联
                    appearing_characters = []
                    for char_data in shot_data.get("appearing_characters", []):
                        char_id = char_data.get("character_id")
                        char_name = char_data.get("character_name", "")
                        
                        # 如果没有 ID，尝试通过名字查找
                        if not char_id and char_name:
                            char_id = self._find_character_id(char_name)
                        
                        if char_id:
                            appearing_characters.append(ShotCharacterInfo(
                                character_id=char_id,
                                character_name=char_name,
                                position_hint=char_data.get("position_hint"),
                                action=char_data.get("action"),
                                expression=char_data.get("expression"),
                                is_main_focus=char_data.get("is_main_focus", False),
                            ))
                    
                    # 处理道具关联
                    appearing_props = []
                    for prop_data in shot_data.get("appearing_props", []):
                        prop_id = prop_data.get("prop_id")
                        prop_name = prop_data.get("prop_name", "")
                        
                        if not prop_id and prop_name:
                            prop_id = self._find_prop_id(prop_name)
                        
                        if prop_id:
                            appearing_props.append(ShotPropInfo(
                                prop_id=prop_id,
                                prop_name=prop_name,
                                position_hint=prop_data.get("position_hint"),
                                state=prop_data.get("state"),
                                is_main_focus=prop_data.get("is_main_focus", False),
                            ))
                    
                    # 处理对话说话人
                    dialogue_speaker_id = shot_data.get("dialogue_speaker_id")
                    dialogue_speaker = shot_data.get("dialogue_speaker", "")
                    if not dialogue_speaker_id and dialogue_speaker:
                        dialogue_speaker_id = self._find_character_id(dialogue_speaker)
                    
                    shot = ExtractedShot(
                        shot_number=shot_data.get("shot_number", len(scene.shots) + 1),
                        duration_seconds=shot_data.get("duration_seconds", options.default_shot_duration),
                        shot_type=shot_data.get("shot_type"),
                        camera_angle=shot_data.get("camera_angle"),
                        camera_movement=shot_data.get("camera_movement"),
                        composition=shot_data.get("composition"),
                        action_description=shot_data.get("action_description"),
                        dialogue=shot_data.get("dialogue"),
                        dialogue_speaker=dialogue_speaker,
                        dialogue_speaker_id=dialogue_speaker_id,
                        dialogue_type=shot_data.get("dialogue_type"),
                        sound_effects=shot_data.get("sound_effects") if options.generate_audio_hints else None,
                        bgm_hint=shot_data.get("bgm_hint") if options.generate_audio_hints else None,
                        image_prompt=shot_data.get("image_prompt") if options.generate_prompts else None,
                        appearing_characters=appearing_characters,
                        appearing_props=appearing_props,
                    )
                    scene.shots.append(shot)
                    total_shots += 1
                    
            except Exception as e:
                self.state.errors.append(f"场景 {scene.scene_number} 分镜生成异常: {str(e)}")
        
        self.state.is_shots_generated = True
        
        return {
            "success": True,
            "total_shots": total_shots,
        }
    
    # ========================================================================
    #                              Stage 4: 提示词生成
    # ========================================================================
    
    @traceable(name="SceneShotExtractor.generate_prompts", run_type="chain")
    def generate_prompts(self) -> Dict[str, Any]:
        """
        Stage 4: 提示词生成
        
        为场景和分镜生成绘画提示词
        
        Returns:
            生成结果
        """
        if not self.state.is_shots_generated:
            shots_result = self.generate_shots()
            if not shots_result.get("success"):
                return shots_result
        
        anchor = self.state.style_anchor
        if not anchor:
            self.state.warnings.append("未设置风格锚点，使用默认风格")
            anchor = StyleAnchorInfo(
                base_style="写实电影",
                style_prompt="cinematic, photorealistic, high quality",
            )
        
        prompts_generated = 0
        
        for scene in self.state.scenes:
            # 生成场景提示词
            if not scene.prompt:
                prompt = SCENE_PROMPT_GENERATION.format(
                    scene_name=scene.name,
                    location=scene.location or "未知",
                    time_of_day=scene.time_of_day or "day",
                    weather=scene.weather or "晴朗",
                    atmosphere=scene.atmosphere or "平静",
                    description=scene.description or "",
                    base_style=anchor.base_style or "",
                    style_prompt=anchor.style_prompt or "",
                    lighting_style=anchor.lighting_style or "",
                    negative_prompt=anchor.negative_prompt or "",
                )
                
                try:
                    response_text = self._invoke_llm(prompt)
                    result = self._parse_json_response(response_text)
                    if result and "prompt" in result:
                        scene.prompt = result["prompt"]
                        prompts_generated += 1
                except Exception as e:
                    self.state.warnings.append(f"场景 {scene.scene_number} 提示词生成失败: {str(e)}")
            
            # 生成分镜提示词
            for shot in scene.shots:
                if shot.image_prompt:
                    continue
                
                # 获取主焦点角色的外貌
                characters_appearance = ""
                for char_info in shot.appearing_characters:
                    if char_info.is_main_focus:
                        for char in self.state.characters:
                            if char.id == char_info.character_id:
                                characters_appearance = f"{char.name}: {char.appearance or '未知外貌'}"
                                break
                
                prompt = SHOT_PROMPT_GENERATION.format(
                    shot_type=shot.shot_type or "medium",
                    camera_angle=shot.camera_angle or "eye_level",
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
                        f"场景 {scene.scene_number} 分镜 {shot.shot_number} 提示词生成失败"
                    )
        
        self.state.is_prompts_generated = True
        
        return {
            "success": True,
            "prompts_generated": prompts_generated,
        }
    
    # ========================================================================
    #                              批量提取
    # ========================================================================
    
    @traceable(name="SceneShotExtractor.extract_batch", run_type="chain")
    def extract_batch(self) -> Dict[str, Any]:
        """
        批量提取模式
        
        一次 LLM 调用完成场景识别和分镜生成
        适用于较短的内容，效率更高
        
        Returns:
            提取结果
        """
        if not self.state.is_loaded:
            return {"success": False, "error": "请先加载内容"}
        
        start_time = time.time()
        
        context = self._get_project_context()
        characters_json = self._get_characters_json()
        props_json = self._get_props_json()
        style_info = self._get_style_context()
        
        prompt = BATCH_SCENE_SHOT_EXTRACTION_PROMPT.format(
            era=context["era"],
            genre=context["genre"],
            tone=context["tone"],
            world_setting=context["world_setting"],
            characters_json=characters_json,
            props_json=props_json,
            style_info=style_info,
            content=self.state.content,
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
            
            # 解析场景和分镜
            self.state.scenes = []
            scenes_data = result.get("scenes", [])
            
            for scene_data in scenes_data:
                # 处理分镜
                shots = []
                for shot_data in scene_data.get("shots", []):
                    # 处理角色关联
                    appearing_characters = []
                    for char_data in shot_data.get("appearing_characters", []):
                        char_id = char_data.get("character_id")
                        char_name = char_data.get("character_name", "")
                        if not char_id and char_name:
                            char_id = self._find_character_id(char_name)
                        if char_id:
                            appearing_characters.append(ShotCharacterInfo.from_dict({
                                **char_data,
                                "character_id": char_id,
                            }))
                    
                    # 处理道具关联
                    appearing_props = []
                    for prop_data in shot_data.get("appearing_props", []):
                        prop_id = prop_data.get("prop_id")
                        prop_name = prop_data.get("prop_name", "")
                        if not prop_id and prop_name:
                            prop_id = self._find_prop_id(prop_name)
                        if prop_id:
                            appearing_props.append(ShotPropInfo.from_dict({
                                **prop_data,
                                "prop_id": prop_id,
                            }))
                    
                    shot = ExtractedShot(
                        shot_number=shot_data.get("shot_number", len(shots) + 1),
                        duration_seconds=shot_data.get("duration_seconds", 3.0),
                        shot_type=shot_data.get("shot_type"),
                        camera_angle=shot_data.get("camera_angle"),
                        camera_movement=shot_data.get("camera_movement"),
                        composition=shot_data.get("composition"),
                        action_description=shot_data.get("action_description"),
                        dialogue=shot_data.get("dialogue"),
                        dialogue_speaker=shot_data.get("dialogue_speaker"),
                        dialogue_speaker_id=shot_data.get("dialogue_speaker_id"),
                        dialogue_type=shot_data.get("dialogue_type"),
                        sound_effects=shot_data.get("sound_effects"),
                        bgm_hint=shot_data.get("bgm_hint"),
                        image_prompt=shot_data.get("image_prompt"),
                        appearing_characters=appearing_characters,
                        appearing_props=appearing_props,
                    )
                    shots.append(shot)
                
                # 处理多角度镜头数据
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
                    shots=shots,
                )
                self.state.scenes.append(scene)
            
            self.state.is_split = True
            self.state.is_analyzed = True
            self.state.is_shots_generated = True
            self.state.is_prompts_generated = True
            
            processing_time = int((time.time() - start_time) * 1000)
            
            return {
                "success": True,
                "scenes_count": len(self.state.scenes),
                "total_shots": sum(len(s.shots) for s in self.state.scenes),
                "processing_time_ms": processing_time,
            }
            
        except Exception as e:
            self.state.errors.append(str(e))
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    #                              完整流程
    # ========================================================================
    
    @traceable(name="SceneShotExtractor.extract", run_type="chain")
    def extract(self, batch_mode: bool = False) -> Dict[str, Any]:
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
            
            result = self.generate_shots()
            if not result.get("success"):
                return result
            
            options = self.state.options or ExtractionOptions()
            if options.generate_prompts:
                result = self.generate_prompts()
        
        processing_time = int((time.time() - start_time) * 1000)
        
        return {
            "success": True,
            "scenes_count": len(self.state.scenes),
            "total_shots": sum(len(s.shots) for s in self.state.scenes),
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
        # 计算统计信息
        total_shots = sum(len(s.shots) for s in self.state.scenes)
        total_duration = sum(
            sum(shot.duration_seconds for shot in s.shots)
            for s in self.state.scenes
        )
        
        # 统计角色出场
        char_appearances = {}
        for scene in self.state.scenes:
            for char_id in scene.appearing_character_ids:
                char_appearances[char_id] = char_appearances.get(char_id, 0) + 1
            for shot in scene.shots:
                for char in shot.appearing_characters:
                    char_appearances[char.character_id] = char_appearances.get(char.character_id, 0) + 1
        
        # 统计道具出场
        prop_appearances = {}
        for scene in self.state.scenes:
            for shot in scene.shots:
                for prop in shot.appearing_props:
                    prop_appearances[prop.prop_id] = prop_appearances.get(prop.prop_id, 0) + 1
        
        metadata = ExtractionMetadata(
            total_scenes=len(self.state.scenes),
            total_shots=total_shots,
            total_duration_seconds=total_duration,
            character_appearances=char_appearances,
            prop_appearances=prop_appearances,
            coverage_ratio=1.0,  # TODO: 计算实际覆盖率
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
        lines.append("🎬 场景与分镜头提取结果")
        lines.append("=" * 60)
        
        total_shots = sum(len(s.shots) for s in self.state.scenes)
        lines.append(f"\n📊 统计: {len(self.state.scenes)} 个场景, {total_shots} 个分镜")
        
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
            lines.append(f"   🕐 时间: {scene.time_of_day or '未设置'}")
            lines.append(f"   ✨ 氛围: {scene.atmosphere or '未设置'}")
            lines.append(f"   🎞️ 分镜数: {len(scene.shots)}")
            
            if scene.description:
                desc = scene.description[:60] + "..." if len(scene.description) > 60 else scene.description
                lines.append(f"   📝 {desc}")
            
            # 显示前3个分镜
            for shot in scene.shots[:3]:
                shot_emoji = "🎬"
                if shot.shot_type == "close_up":
                    shot_emoji = "👁️"
                elif shot.shot_type in ("wide", "extreme_wide"):
                    shot_emoji = "🌄"
                
                action = shot.action_description or ""
                action = action[:30] + "..." if len(action) > 30 else action
                lines.append(f"      {shot_emoji} [{shot.shot_number}] {shot.shot_type or 'medium'}: {action}")
            
            if len(scene.shots) > 3:
                lines.append(f"      ... 还有 {len(scene.shots) - 3} 个分镜")
        
        if self.state.warnings:
            lines.append(f"\n⚠️ 警告 ({len(self.state.warnings)} 条):")
            for warning in self.state.warnings[:5]:
                lines.append(f"   - {warning}")
        
        if self.state.errors:
            lines.append(f"\n❌ 错误 ({len(self.state.errors)} 条):")
            for error in self.state.errors[:5]:
                lines.append(f"   - {error}")
        
        return "\n".join(lines)

