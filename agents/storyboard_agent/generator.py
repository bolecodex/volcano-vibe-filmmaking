"""
🎬 StoryboardGenerator 分镜生成器

核心生成逻辑：
- 加载剧本和参考数据
- 解析场景结构
- 生成分镜脚本
- 保存输出文件
"""

import json
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime

from langsmith import traceable

from core.state import OutputManager, ArtifactType, OutputPhase
from core.domain import (
    StoryboardFrame,
    SceneStoryboard,
    EpisodeStoryboard,
    StoryboardState,
    StoryboardConfig,
)
from .prompts import (
    SCENE_STORYBOARD_PROMPT,
    STYLE_CONTEXT_TEMPLATE,
    CHARACTER_CONTEXT_TEMPLATE,
    MARKDOWN_TEMPLATE,
    EPISODE_MARKDOWN_TEMPLATE,
    SCENE_MARKDOWN_TEMPLATE,
    FRAME_TABLE_ROW,
)


class StoryboardGenerator:
    """分镜脚本生成器"""
    
    def __init__(
        self, 
        output_manager: Optional[OutputManager] = None,
        progress_callback: Optional[callable] = None
    ):
        """
        初始化生成器
        
        Args:
            output_manager: 输出管理器
            progress_callback: 进度回调函数 (progress: int, message: str) -> None
        """
        self.output_manager = output_manager
        self.progress_callback = progress_callback
        self.llm = None
        self.state = StoryboardState()
        self.config = StoryboardConfig()
    
    def set_llm(self, llm):
        """设置 LLM"""
        self.llm = llm
    
    def set_config(self, config: StoryboardConfig):
        """设置配置"""
        self.config = config
        self.state.config = config
    
    def set_progress_callback(self, callback: callable):
        """设置进度回调"""
        self.progress_callback = callback
    
    def _report_progress(self, progress: int, message: str):
        """报告进度"""
        if self.progress_callback:
            try:
                self.progress_callback(progress, message)
            except Exception:
                pass  # 忽略回调错误
    
    # ========================================================================
    # 数据加载
    # ========================================================================
    
    @traceable(name="StoryboardGenerator.load_inputs")
    def load_inputs(self) -> Dict[str, Any]:
        """
        加载输入文件
        
        Returns:
            加载结果
        """
        self.state.add_message("开始加载输入文件...")
        
        if not self.output_manager:
            return {"error": "未设置输出管理器"}
        
        # 1. 加载剧本数据 - 优先读取分集文件
        episodes_dir = self.output_manager.root_dir / "phase2_screenplay" / "episodes"
        screenplay_path = self.output_manager.root_dir / "phase2_screenplay" / "screenplay.json"
        
        if episodes_dir.exists():
            # 加载所有分集文件
            episode_files = sorted(episodes_dir.glob("episode_*.json"))
            if episode_files:
                self.state.episodes_data = []
                for ep_file in episode_files:
                    with open(ep_file, 'r', encoding='utf-8') as f:
                        ep_data = json.load(f)
                        self.state.episodes_data.append(ep_data)
                self.state.screenplay_path = str(episodes_dir)
                self.state.add_message(f"已加载 {len(self.state.episodes_data)} 个分集剧本")
        
        if not self.state.episodes_data and screenplay_path.exists():
            # 备选：从完整剧本加载
            with open(screenplay_path, 'r', encoding='utf-8') as f:
                self.state.screenplay_data = json.load(f)
            self.state.screenplay_path = str(screenplay_path)
            
            # 解析 episodes
            if "episodes" in self.state.screenplay_data:
                self.state.episodes_data = self.state.screenplay_data["episodes"]
            self.state.add_message(f"已从 screenplay.json 加载 {len(self.state.episodes_data)} 集")
        
        if not self.state.episodes_data:
            return {"error": "未找到剧本文件"}
        
        # 2. 加载角色数据（可选）
        characters_result = self.output_manager.load_artifact(ArtifactType.CHARACTERS)
        if characters_result:
            self.state.characters_data = characters_result.get("data")
            self.state.characters_path = characters_result.get("filepath")
            self.state.add_message("已加载角色信息")
        
        # 3. 加载风格锚点（可选）
        style_result = self.output_manager.load_artifact(ArtifactType.STYLE_ANCHOR)
        if style_result:
            self.state.style_anchor_data = style_result.get("data")
            self.state.style_anchor_path = style_result.get("filepath")
            self.state.add_message("已加载风格锚点")
        
        # 统计
        self.state.total_episodes = len(self.state.episodes_data)
        self.state.total_scenes = sum(
            len(ep.get("scenes", [])) for ep in self.state.episodes_data
        )
        
        return {
            "episodes_count": self.state.total_episodes,
            "scenes_count": self.state.total_scenes,
            "has_characters": self.state.characters_data is not None,
            "has_style_anchor": self.state.style_anchor_data is not None,
        }
    
    # ========================================================================
    # 场景解析
    # ========================================================================
    
    def _parse_scene(self, scene_data: Dict, episode_number: int) -> Dict[str, Any]:
        """
        解析单个场景数据
        
        Args:
            scene_data: 场景数据
            episode_number: 集数
            
        Returns:
            解析后的场景信息
        """
        heading = scene_data.get("heading", {})
        scene_heading = f"{heading.get('int_ext', 'INT')}. {heading.get('location', '未知地点')}"
        if heading.get('sub_location'):
            scene_heading += f"·{heading['sub_location']}"
        scene_heading += f" - {heading.get('time', '日')}"
        
        # 格式化对白
        dialogues = []
        for d in scene_data.get("dialogues", []):
            dialogue_text = f"【{d.get('character', '未知')}】"
            if d.get('parenthetical'):
                dialogue_text += f"（{d['parenthetical']}）"
            dialogue_text += f"：{d.get('line', '')}"
            if d.get('emotion_tag'):
                dialogue_text += f" [{d['emotion_tag']}]"
            dialogues.append(dialogue_text)
        
        return {
            "scene_number": scene_data.get("scene_number", 0),
            "global_scene_number": scene_data.get("global_scene_number", 0),
            "episode_number": episode_number,
            "scene_heading": scene_heading,
            "scene_description": scene_data.get("description", ""),
            "characters_present": scene_data.get("characters_present", []),
            "action_lines": scene_data.get("action_lines", []),
            "dialogues": scene_data.get("dialogues", []),
            "dialogues_formatted": dialogues,
            "technical_notes": scene_data.get("technical_notes"),
            "pacing": scene_data.get("pacing", "medium"),
            "importance": scene_data.get("importance", "supporting"),
        }
    
    # ========================================================================
    # 分镜生成
    # ========================================================================
    
    def _build_style_context(self) -> str:
        """构建风格上下文"""
        if not self.state.style_anchor_data:
            return ""
        
        style = self.state.style_anchor_data
        return STYLE_CONTEXT_TEMPLATE.format(
            style_description=style.get("style_description", ""),
            overall_style=style.get("overall_style", "现代动漫风格"),
            common_shots=style.get("common_shots", "MS, MCU"),
            movement_preference=style.get("movement_preference", "静止为主，适度运动"),
            color_mood=style.get("color_mood", "根据场景氛围调整"),
        )
    
    def _build_character_context(self, characters: List[str]) -> str:
        """构建角色上下文"""
        if not self.state.characters_data or not characters:
            return ""
        
        # 从角色数据中提取相关角色信息
        char_list = self.state.characters_data.get("characters", [])
        if not char_list:
            return ""
        
        descriptions = []
        for char in char_list:
            if char.get("name") in characters:
                desc = f"- {char['name']}: {char.get('description', '无描述')}"
                if char.get("appearance"):
                    desc += f"\n  外貌: {char['appearance']}"
                descriptions.append(desc)
        
        if not descriptions:
            return ""
        
        return CHARACTER_CONTEXT_TEMPLATE.format(
            character_descriptions="\n".join(descriptions)
        )
    
    @traceable(name="StoryboardGenerator.generate_scene_storyboard")
    async def generate_scene_storyboard(
        self,
        scene_info: Dict[str, Any]
    ) -> SceneStoryboard:
        """
        生成单个场景的分镜脚本
        
        Args:
            scene_info: 场景信息
            
        Returns:
            场景分镜
        """
        scene_number = scene_info["scene_number"]
        episode_number = scene_info["episode_number"]
        scene_id = f"S{scene_number:02d}"
        
        # 构建提示词
        prompt = SCENE_STORYBOARD_PROMPT.format(
            scene_number=scene_number,
            episode_number=episode_number,
            scene_heading=scene_info["scene_heading"],
            scene_description=scene_info["scene_description"],
            characters_present="\n".join(f"- {c}" for c in scene_info["characters_present"]),
            action_lines="\n".join(f"- {a}" for a in scene_info["action_lines"]),
            dialogues="\n".join(scene_info["dialogues_formatted"]),
            style_context=self._build_style_context(),
            character_context=self._build_character_context(scene_info["characters_present"]),
        )
        
        # 调用 LLM 生成分镜
        response = await self.llm.ainvoke(prompt)
        response_text = response.content if hasattr(response, 'content') else str(response)
        
        # 解析响应
        frames_data = self._parse_llm_response(response_text)
        
        # 构建 StoryboardFrame 列表
        frames = []
        for i, frame_data in enumerate(frames_data.get("frames", []), 1):
            frame = StoryboardFrame(
                frame_id=f"{scene_id}-{i:03d}",
                frame_number=i,
                scene_number=scene_number,
                episode_number=episode_number,
                shot_type=frame_data.get("shot_type", "MS"),
                camera_movement=frame_data.get("camera_movement", "固定"),
                movement_direction=frame_data.get("movement_direction", ""),
                movement_motivation=frame_data.get("movement_motivation", ""),
                camera_angle=frame_data.get("camera_angle", "平视"),
                camera_position=frame_data.get("camera_position", "正面机位"),
                composition=frame_data.get("composition", ""),
                composition_notes=frame_data.get("composition_notes", ""),
                visual_description=frame_data.get("visual_description", ""),
                characters_in_frame=frame_data.get("characters_in_frame", []),
                character_positions=frame_data.get("character_positions", {}),
                action_description=frame_data.get("action_description", ""),
                background_description=frame_data.get("background_description", ""),
                lighting=frame_data.get("lighting", ""),
                mood=frame_data.get("mood", ""),
                voice_type=frame_data.get("voice_type", "角色"),
                dialogue=frame_data.get("dialogue"),
                dialogue_character=frame_data.get("dialogue_character"),
                sound_effects=frame_data.get("sound_effects", []),
                music_note=frame_data.get("music_note"),
                duration=frame_data.get("duration", self.config.default_frame_duration),
                timing_note=frame_data.get("timing_note", ""),
                frame_type=frame_data.get("frame_type", "对话"),
                notes=frame_data.get("notes"),
            )
            # 处理子帧 (如果有)
            if "sub_frames" in frame_data:
                 from core.domain.storyboard import SubFrame
                 frame.sub_frames = [SubFrame(**sf) for sf in frame_data["sub_frames"]]
            
            frames.append(frame)
        
        # 创建场景分镜
        scene_storyboard = SceneStoryboard(
            scene_id=scene_id,
            scene_number=scene_number,
            episode_number=episode_number,
            scene_heading=scene_info["scene_heading"],
            scene_description=scene_info["scene_description"],
            frames=frames,
            total_frames=len(frames),
            total_duration=sum(f.duration for f in frames),
            characters=scene_info["characters_present"],
            key_emotions=frames_data.get("key_emotions", []),
            transition_out=frames_data.get("transition_out", "CUT TO"),
        )
        
        self.state.processed_scenes += 1
        self.state.total_frames += len(frames)
        
        return scene_storyboard
    
    def _parse_llm_response(self, response_text: str) -> Dict[str, Any]:
        """解析 LLM 响应"""
        # 尝试提取 JSON
        try:
            # 查找 JSON 块
            import re
            json_match = re.search(r'\{[\s\S]*\}', response_text)
            if json_match:
                return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass
        
        # 如果解析失败，返回默认结构
        self.state.add_warning(f"LLM 响应解析失败，使用默认分镜")
        return {
            "frames": [{
                "frame_id": "S01-F01",
                "frame_type": "建立镜头",
                "visual_description": "场景默认画面",
                "composition": "中景，平视，正面",
                "camera_movement": "固定",
                "duration": 2.0,
            }],
            "key_emotions": [],
            "transition_out": "CUT TO",
        }
    
    @traceable(name="StoryboardGenerator.generate_episode_storyboard")
    async def generate_episode_storyboard(
        self,
        episode_data: Dict[str, Any]
    ) -> EpisodeStoryboard:
        """
        生成单集的分镜脚本（带场景级进度）
        
        Args:
            episode_data: 集数据
            
        Returns:
            集分镜
        """
        episode_number = episode_data.get("episode_number", 0)
        self.state.current_episode = episode_number
        self.state.add_message(f"开始处理第 {episode_number} 集...")
        
        scenes = episode_data.get("scenes", [])
        total_scenes = len(scenes)
        scene_storyboards = []
        completed_scenes = 0
        
        # 并发生成场景分镜（带进度跟踪）
        async def process_scene_with_tracking(scene_data, scene_idx):
            nonlocal completed_scenes
            scene_info = self._parse_scene(scene_data, episode_number)
            scene_number = scene_info.get("scene_number", scene_idx + 1)
            
            try:
                result = await self.generate_scene_storyboard(scene_info)
                completed_scenes += 1
                # 在每个场景完成时记录消息
                self.state.add_message(
                    f"  第{episode_number}集 场景{scene_number}/{total_scenes} 完成: {len(result.frames)} 帧"
                )
                return result
            except Exception as e:
                completed_scenes += 1
                self.state.add_warning(f"  第{episode_number}集 场景{scene_number} 失败: {str(e)}")
                return e
        
        tasks = [
            process_scene_with_tracking(scene_data, idx) 
            for idx, scene_data in enumerate(scenes)
        ]
        
        # 并发执行
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            # 过滤异常
            scene_storyboards = [
                s for s in results 
                if isinstance(s, SceneStoryboard)
            ]
        
        # 创建集分镜
        episode_storyboard = EpisodeStoryboard(
            episode_number=episode_number,
            title=episode_data.get("title", f"第{episode_number}集"),
            scenes=scene_storyboards,
            total_frames=sum(len(s.frames) for s in scene_storyboards),
            total_duration=sum(s.total_duration for s in scene_storyboards),
        )
        
        self.state.processed_episodes += 1
        self.state.add_message(
            f"第 {episode_number} 集完成: {len(scene_storyboards)} 场景, "
            f"{episode_storyboard.total_frames} 帧"
        )
        
        return episode_storyboard
    
    @traceable(name="StoryboardGenerator.generate_all_storyboards")
    async def generate_all_storyboards(self) -> List[EpisodeStoryboard]:
        """
        并发生成所有集的分镜脚本（带细粒度进度更新）
        
        Returns:
            所有集分镜列表
        """
        self.state.add_message("开始并发生成所有分镜...")
        total_episodes = len(self.state.episodes_data)
        
        # 进度范围: 35% - 70%（共35%）
        progress_start = 35
        progress_range = 35
        
        self._report_progress(progress_start, f"开始生成 {total_episodes} 集分镜...")
        
        # 用于跟踪完成的集数
        completed_episodes = 0
        episode_results = []
        
        # 并发执行（限制并发数）
        semaphore = asyncio.Semaphore(self.config.max_concurrent_episodes)
        
        async def process_episode_with_progress(episode_data, episode_idx):
            nonlocal completed_episodes
            
            async with semaphore:
                episode_number = episode_data.get("episode_number", episode_idx + 1)
                scenes_count = len(episode_data.get("scenes", []))
                
                self._report_progress(
                    progress_start + int((episode_idx / total_episodes) * progress_range * 0.5),
                    f"正在生成第 {episode_number}/{total_episodes} 集 ({scenes_count} 场景)..."
                )
                
                try:
                    result = await self.generate_episode_storyboard(episode_data)
                    completed_episodes += 1
                    
                    # 每完成一集更新一次进度
                    current_progress = progress_start + int((completed_episodes / total_episodes) * progress_range)
                    self._report_progress(
                        current_progress,
                        f"已完成 {completed_episodes}/{total_episodes} 集 (第{episode_number}集: {result.total_frames} 帧)"
                    )
                    
                    return result
                except Exception as e:
                    completed_episodes += 1
                    self._report_progress(
                        progress_start + int((completed_episodes / total_episodes) * progress_range),
                        f"第 {episode_number} 集生成失败: {str(e)}"
                    )
                    return e
        
        # 创建所有任务
        tasks = [
            process_episode_with_progress(episode_data, idx) 
            for idx, episode_data in enumerate(self.state.episodes_data)
        ]
        
        # 并发执行
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 过滤异常
        self.state.episode_storyboards = [
            r for r in results 
            if isinstance(r, EpisodeStoryboard)
        ]
        
        # 记录错误
        for i, r in enumerate(results):
            if isinstance(r, Exception):
                self.state.add_error(f"第 {i+1} 集生成失败: {str(r)}")
        
        self._report_progress(
            progress_start + progress_range,
            f"分镜生成完成: {len(self.state.episode_storyboards)} 集, {self.state.total_frames} 帧"
        )
        
        self.state.add_message(
            f"分镜生成完成: {len(self.state.episode_storyboards)} 集, "
            f"{self.state.total_frames} 帧"
        )
        
        return self.state.episode_storyboards
    
    # ========================================================================
    # 保存输出
    # ========================================================================
    
    @traceable(name="StoryboardGenerator.save_storyboard")
    def save_storyboard(self) -> Dict[str, Any]:
        """
        保存分镜脚本
        
        Returns:
            保存结果
        """
        if not self.output_manager:
            return {"error": "未设置输出管理器"}
        
        if not self.state.episode_storyboards:
            return {"error": "没有可保存的分镜数据"}
        
        self.state.add_message("开始保存分镜脚本...")
        
        saved_files = []
        
        # 1. 保存分集文件到 storyboards 目录
        for ep in self.state.episode_storyboards:
            filename = f"episode_{ep.episode_number:02d}.json"
            filepath = self.output_manager.save_file(
                artifact_type=ArtifactType.STORYBOARDS,
                filename=filename,
                content=json.dumps(ep.to_dict(), ensure_ascii=False, indent=2),
                agent_name="storyboard_agent",
                metadata={"episode_number": ep.episode_number}
            )
            saved_files.append(filepath)
        
        # 2. 构建并保存完整分镜 JSON
        full_data = {
            "project_name": self.output_manager._load_manifest().get("project_name", "未命名"),
            "generated_at": datetime.now().isoformat(),
            "total_episodes": len(self.state.episode_storyboards),
            "total_frames": self.state.total_frames,
            "total_duration": sum(ep.total_duration for ep in self.state.episode_storyboards),
            "episodes": [ep.to_dict() for ep in self.state.episode_storyboards],
        }
        
        # 保存完整分镜文件
        storyboard_filepath = self.output_manager.save_file(
            artifact_type=ArtifactType.STORYBOARDS,
            filename="storyboard.json",
            content=json.dumps(full_data, ensure_ascii=False, indent=2),
            agent_name="storyboard_agent",
            metadata={
                "total_episodes": len(self.state.episode_storyboards),
                "total_frames": self.state.total_frames
            }
        )
        saved_files.append(storyboard_filepath)
        
        # 3. 保存 Markdown 文档
        if self.config.output_markdown:
            md_content = self._generate_markdown()
            md_filepath = self.output_manager.save_file(
                artifact_type=ArtifactType.STORYBOARDS,
                filename="分镜脚本.md",
                content=md_content,
                agent_name="storyboard_agent"
            )
            saved_files.append(md_filepath)
        
        self.state.output_files = saved_files
        self.state.add_message(f"已保存 {len(saved_files)} 个文件")
        
        return {
            "success": True,
            "files": saved_files,
            "total_episodes": len(self.state.episode_storyboards),
            "total_frames": self.state.total_frames,
        }
    
    def _generate_markdown(self) -> str:
        """生成 Markdown 文档"""
        episodes_content = []
        
        for ep in self.state.episode_storyboards:
            scenes_content = []
            
            for scene in ep.scenes:
                # 生成帧表格
                frames_rows = []
                for frame in scene.frames:
                    # 1. 构图与运镜信息
                    camera_mov = frame.camera_movement
                    if hasattr(camera_mov, 'value'): # Handle enum if applicable
                        camera_mov = camera_mov.value
                        
                    comp_cam_info = f"**构图**: {frame.composition}<br>**运镜**: {camera_mov}"
                    if frame.movement_motivation:
                        comp_cam_info += f"<br>*{frame.movement_motivation}*"
                    
                    # 2. 声音信息
                    audio_info = "-"
                    if frame.dialogue:
                        v_type = frame.voice_type if isinstance(frame.voice_type, str) else frame.voice_type.value
                        audio_info = f"**{v_type}**: {frame.dialogue}"
                    elif frame.voice_type == "旁白" or (hasattr(frame.voice_type, 'value') and frame.voice_type.value == "旁白"):
                         audio_info = "**[旁白]** (无对白)"
                    elif frame.sound_effects:
                        audio_info = f"SE: {', '.join(frame.sound_effects[:2])}"
                    elif frame.music_note:
                        audio_info = f"BGM: {frame.music_note}"
                        
                    # 3. 画面描述 (含子帧)
                    visual_desc = frame.visual_description
                    if frame.sub_frames:
                        sub_info = "<br>".join([f"[{sf.time_range}] {sf.action}" for sf in frame.sub_frames])
                        visual_desc += f"<br><br>**分段动作**:<br>{sub_info}"
                    
                    row = FRAME_TABLE_ROW.format(
                        frame_id=frame.frame_id,
                        visual_description=visual_desc,
                        comp_cam_info=comp_cam_info,
                        audio_info=audio_info,
                        duration=frame.duration
                    )
                    frames_rows.append(row)
                
                scene_md = SCENE_MARKDOWN_TEMPLATE.format(
                    scene_id=scene.scene_id,
                    scene_heading=scene.scene_heading,
                    scene_description=scene.scene_description[:100] + "..." if len(scene.scene_description) > 100 else scene.scene_description,
                    characters=", ".join(scene.characters),
                    key_emotions=", ".join(scene.key_emotions) if scene.key_emotions else "无",
                    frames_table="\n".join(frames_rows),
                    total_duration=scene.total_duration,
                    transition_out=scene.transition_out,
                )
                scenes_content.append(scene_md)
            
            ep_md = EPISODE_MARKDOWN_TEMPLATE.format(
                episode_number=ep.episode_number,
                episode_title=ep.title,
                scene_count=len(ep.scenes),
                frame_count=ep.total_frames,
                duration=ep.total_duration,
                scenes_content="\n".join(scenes_content),
            )
            episodes_content.append(ep_md)
        
        total_duration = sum(ep.total_duration for ep in self.state.episode_storyboards)
        
        return MARKDOWN_TEMPLATE.format(
            project_name=self.output_manager._load_manifest().get("project_name", "未命名") if self.output_manager else "未命名",
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            total_episodes=len(self.state.episode_storyboards),
            total_frames=self.state.total_frames,
            total_duration=total_duration,
            total_minutes=total_duration / 60,
            episodes_content="\n".join(episodes_content),
        )
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    @traceable(name="StoryboardGenerator.process_all")
    async def process_all(self) -> Dict[str, Any]:
        """
        执行完整的分镜生成流程
        
        Returns:
            处理结果
        """
        try:
            # 1. 加载输入
            load_result = self.load_inputs()
            if "error" in load_result:
                return {"success": False, "error": load_result["error"]}
            
            # 2. 生成分镜
            await self.generate_all_storyboards()
            
            # 3. 保存输出
            save_result = self.save_storyboard()
            if "error" in save_result:
                return {"success": False, "error": save_result["error"]}
            
            return {
                "success": True,
                "summary": self.state.get_summary(),
                "files": self.state.output_files,
            }
            
        except Exception as e:
            self.state.add_error(f"处理失败: {str(e)}")
            return {"success": False, "error": str(e)}

