"""
🎬 StoryboardGeneratorAgent 主类

从小说内容直接生成分镜数据的 Agent 实现:
- Step 1: LLM 场景识别
- Step 2: LLM 镜头设计
- Step 3: LLM 提示词生成
- Step 4: 验证与输出
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from langsmith import traceable

from core.config import LLMConfig, create_llm, get_llm_config

from .models import (
    CameraInfo,
    DialogueInfo,
    PromptInfo,
    SceneAnalysisResult,
    StoryboardData,
    StoryboardGeneratorState,
    StoryboardMeta,
    StoryboardScene,
    StoryboardShot,
)
from .prompts import (
    SYSTEM_PROMPT,
    SCENE_ANALYSIS_PROMPT,
    SHOT_DESIGN_PROMPT,
    BATCH_PROMPT_GENERATION,
    CHARACTERS_CONTEXT_TEMPLATE,
    STYLE_CONTEXT_TEMPLATE,
    UNIFIED_STORYBOARD_PROMPT,
)


class StoryboardGeneratorAgent:
    """
    分镜生成 Agent
    
    从小说内容直接生成分镜数据。
    
    核心功能:
    - 场景识别: LLM 直接识别场景边界和元信息
    - 镜头设计: 为每个场景设计镜头序列
    - 提示词生成: 生成 AI 绘图提示词 (image/video)
    
    使用示例:
        # 基础用法
        agent = StoryboardGeneratorAgent()
        result = agent.generate(novel_content)
        
        # 带上下文
        result = agent.generate(
            novel_content,
            art_style="淡水彩治愈风",
            characters=[{"name": "小诺", "description": "..."}]
        )
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        output_dir: Optional[str] = None,
        auto_save: bool = True,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
        unified_mode: bool = True,
    ):
        """
        初始化分镜生成 Agent
        
        Args:
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            verbose: 是否输出详细日志
            output_dir: 输出目录（可选，默认 ./output/storyboard）
            auto_save: 是否自动保存结果
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
            unified_mode: 是否使用单次推理模式（默认True，更快更完整）
        """
        self.verbose = verbose
        self.output_dir = output_dir or "./output/storyboard"
        self.auto_save = auto_save
        self.streaming = streaming
        self.on_token = on_token
        self.unified_mode = unified_mode
        
        # 创建 LLM
        if llm_config:
            if model:
                llm_config.model = model
            if streaming:
                llm_config.streaming = True
            self.llm = llm_config.create_llm()
            self._llm_config = llm_config
        elif model:
            config = get_llm_config()
            config.model = model
            if streaming:
                config.streaming = True
            self.llm = config.create_llm()
            self._llm_config = config
        else:
            config = get_llm_config()
            if streaming:
                config.streaming = True
            self.llm = config.create_llm()
            self._llm_config = config
        
        # 状态
        self.state = StoryboardGeneratorState()
        
        # 消息日志
        self.messages: List[str] = []
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
        self.state.add_message(message)
    
    def _call_llm(self, messages: List[Any]) -> str:
        """
        调用 LLM，支持流式和非流式模式
        
        Args:
            messages: 消息列表
            
        Returns:
            LLM 响应文本
        """
        if self.streaming and self.on_token:
            # 流式输出模式
            response_chunks = []
            for chunk in self.llm.stream(messages):
                if hasattr(chunk, 'content') and chunk.content:
                    response_chunks.append(chunk.content)
                    self.on_token(chunk.content)
            return "".join(response_chunks)
        else:
            # 普通模式
            response = self.llm.invoke(messages)
            return response.content
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="StoryboardGeneratorAgent.generate", run_type="chain")
    def generate(
        self,
        content: str,
        art_style: Optional[str] = None,
        art_style_prompt: Optional[str] = None,
        characters: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        从小说内容生成分镜数据
        
        Args:
            content: 小说文本内容
            art_style: 画风名称（可选）
            art_style_prompt: 画风详细提示词（可选）
            characters: 角色列表（可选）
            
        Returns:
            生成结果
        """
        self._log("\n" + "=" * 60)
        self._log("🎬 分镜生成 Agent 启动")
        self._log("=" * 60)
        
        # 重置状态
        self.state.reset()
        self.messages = []
        
        # 保存输入
        self.state.content = content
        self.state.content_length = len(content)
        self.state.art_style = art_style
        self.state.art_style_prompt = art_style_prompt
        self.state.characters = characters or []
        
        self._log(f"\n📖 加载内容: {len(content)} 字符")
        if art_style:
            self._log(f"🎨 画风: {art_style}")
        if characters:
            self._log(f"👥 角色数: {len(characters)}")
        
        # 执行生成流程
        return self._process()
    
    @traceable(name="StoryboardGeneratorAgent.generate_from_analysis", run_type="chain")
    def generate_from_analysis(
        self,
        content: str,
        synopsis: Optional[Dict[str, Any]] = None,
        art_style: Optional[Dict[str, Any]] = None,
        entities: Optional[Dict[str, Any]] = None,
        highlights: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        从小说分析结果生成分镜数据
        
        Args:
            content: 小说文本内容
            synopsis: 梗概结果（来自 HighlightAgent）
            art_style: 画风结果（来自 StylePromptAgent）
            entities: 实体结果（来自 EntityAgent）
            highlights: 亮点列表（来自 HighlightAgent）
            
        Returns:
            生成结果
        """
        # 解析画风
        style_name = None
        style_prompt = None
        if art_style:
            style_name = art_style.get("base_style", "")
            style_prompt = art_style.get("detailed_prompt", "")
        
        # 解析角色
        characters = []
        if entities:
            chars = entities.get("characters", [])
            for char in chars:
                ctx = char.get("elementCtx", {})
                characters.append({
                    "name": ctx.get("name", ""),
                    "description": ctx.get("prompt", ""),
                    "gender": ctx.get("gender", ""),
                    "ageGroup": ctx.get("ageGroup", ""),
                })
        
        return self.generate(
            content=content,
            art_style=style_name,
            art_style_prompt=style_prompt,
            characters=characters,
        )
    
    # ========================================================================
    # 核心处理流程
    # ========================================================================
    
    @traceable(name="StoryboardGeneratorAgent._process", run_type="chain")
    def _process(self) -> Dict[str, Any]:
        """执行分镜生成流程"""
        # 根据模式选择处理方式
        if self.unified_mode:
            return self._process_unified()
        else:
            return self._process_step_by_step()
    
    @traceable(name="StoryboardGeneratorAgent._process_unified", run_type="chain")
    def _process_unified(self) -> Dict[str, Any]:
        """
        🚀 单次推理模式：一次 LLM 调用完成所有生成
        
        优点：
        - 速度快（只需1次LLM调用）
        - 上下文完整（不丢失信息）
        - 场景/镜头/提示词关联性更好
        """
        try:
            self._log("\n" + "-" * 40)
            self._log("🚀 单次推理模式：一次性生成完整分镜")
            self._log("-" * 40)
            
            # 构建角色上下文
            characters_context = ""
            if self.state.characters:
                chars_list = "\n".join([
                    f"- {c.get('name', '')}: {c.get('description', '')[:100]}..."
                    for c in self.state.characters
                ])
                characters_context = CHARACTERS_CONTEXT_TEMPLATE.format(
                    characters_list=chars_list
                )
            
            # 构建画风上下文
            style_context = ""
            style_suffix = "写实风格"
            if self.state.art_style_prompt:
                style_context = STYLE_CONTEXT_TEMPLATE.format(
                    style_description=self.state.art_style_prompt
                )
                style_suffix = self.state.art_style_prompt[:50]
            elif self.state.art_style:
                style_context = STYLE_CONTEXT_TEMPLATE.format(
                    style_description=f"画风: {self.state.art_style}"
                )
                style_suffix = self.state.art_style
            
            # 构建提示词
            prompt = UNIFIED_STORYBOARD_PROMPT.format(
                content=self.state.content,
                characters_context=characters_context,
                style_context=style_context,
                style_suffix=style_suffix,
            )
            
            # 单次 LLM 调用
            from langchain_core.messages import SystemMessage, HumanMessage
            
            messages = [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
            
            self._log("   📤 正在调用 LLM 生成完整分镜...")
            response_text = self._call_llm(messages)
            self._log("   📥 LLM 响应完成，解析数据...")
            
            # 解析 JSON
            storyboard_json = self._extract_json(response_text)
            
            if not storyboard_json:
                return {
                    "success": False,
                    "error": "无法解析 LLM 输出的 JSON 数据",
                }
            
            # 直接从 JSON 构建 StoryboardData
            storyboard_data = self._parse_unified_response(storyboard_json)
            
            if not storyboard_data or not storyboard_data.scenes:
                return {
                    "success": False,
                    "error": "解析后未获得有效场景数据",
                }
            
            # 更新状态
            self.state.storyboard_data = storyboard_data
            self.state.total_scenes = len(storyboard_data.scenes)
            self.state.total_shots = sum(len(s.shots) for s in storyboard_data.scenes)
            
            self._log(f"   ✅ 总场景数: {self.state.total_scenes}")
            self._log(f"   ✅ 总镜头数: {self.state.total_shots}")
            
            # 自动保存
            saved_files = {}
            if self.auto_save:
                saved_files = self._save_results()
            
            self._log("\n" + "=" * 60)
            self._log("✅ 分镜生成完成! (单次推理模式)")
            self._log("=" * 60)
            
            return {
                "success": True,
                "storyboard": storyboard_data.to_output_dict(),
                "summary": self.state.get_summary(),
                "saved_files": saved_files,
                "mode": "unified",
            }
            
        except Exception as e:
            self.state.add_error(str(e))
            self._log(f"\n❌ 生成失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e),
                "state": self.state.to_dict(),
            }
    
    def _parse_unified_response(self, data: Dict[str, Any]) -> Optional[StoryboardData]:
        """解析单次推理的 JSON 响应"""
        try:
            # 获取 storyboard 数据
            storyboard = data.get("storyboard", data)
            scenes_data = storyboard.get("scenes", [])
            
            scenes = []
            for scene_dict in scenes_data:
                shots = []
                for shot_dict in scene_dict.get("shots", []):
                    # 解析 prompts
                    prompts_dict = shot_dict.get("prompts", {})
                    prompts = PromptInfo(
                        image=prompts_dict.get("image", ""),
                        video=prompts_dict.get("video", ""),
                    )
                    
                    # 解析 dialogues
                    dialogues = [
                        DialogueInfo.from_dict(d)
                        for d in shot_dict.get("dialogues", [])
                    ]
                    
                    shot = StoryboardShot(
                        shotNumber=shot_dict.get("shotNumber", len(shots) + 1),
                        shotType=shot_dict.get("shotType", "中景镜头"),
                        camera=CameraInfo.from_dict(shot_dict.get("camera", {})),
                        characters=shot_dict.get("characters", []),
                        composition=shot_dict.get("composition", ""),
                        dialogues=dialogues,
                        prompts=prompts,
                    )
                    shots.append(shot)
                
                scene = StoryboardScene(
                    sceneId=scene_dict.get("sceneId", len(scenes) + 1),
                    sceneName=scene_dict.get("sceneName", ""),
                    location=scene_dict.get("location", ""),
                    timeOfDay=scene_dict.get("timeOfDay", "傍晚"),
                    description=scene_dict.get("description", ""),
                    atmosphere=scene_dict.get("atmosphere", ""),
                    shots=shots,
                )
                scenes.append(scene)
            
            return StoryboardData(
                meta=StoryboardMeta(
                    generated_at=datetime.now().isoformat(),
                    source="小说分析（单次推理）",
                    art_style=self.state.art_style or "",
                    total_scenes=len(scenes),
                    total_shots=sum(len(s.shots) for s in scenes),
                ),
                scenes=scenes,
            )
            
        except Exception as e:
            self._log(f"   ⚠️ 解析响应失败: {str(e)}")
            return None
    
    @traceable(name="StoryboardGeneratorAgent._process_step_by_step", run_type="chain")
    def _process_step_by_step(self) -> Dict[str, Any]:
        """
        分步处理模式：多次 LLM 调用（适合超长内容）
        
        适用场景：
        - 小说内容超长，单次输出可能超限
        - 需要更精细的单场景控制
        """
        try:
            # Step 1: 场景识别
            self._log("\n" + "-" * 40)
            self._log("📍 Step 1: LLM 场景识别")
            self._log("-" * 40)
            
            scene_analyses = self._analyze_scenes()
            self.state.scene_analyses = scene_analyses
            self.state.total_scenes = len(scene_analyses)
            
            self._log(f"   ✅ 识别到 {len(scene_analyses)} 个场景")
            
            if not scene_analyses:
                return {
                    "success": False,
                    "error": "未能识别到任何场景",
                }
            
            # Step 2: 镜头设计
            self._log("\n" + "-" * 40)
            self._log("🎬 Step 2: LLM 镜头设计")
            self._log("-" * 40)
            
            scenes_with_shots = self._design_all_shots(scene_analyses)
            
            # Step 3: 提示词生成
            self._log("\n" + "-" * 40)
            self._log("✨ Step 3: LLM 提示词生成")
            self._log("-" * 40)
            
            final_scenes = self._generate_all_prompts(scenes_with_shots)
            
            # Step 4: 构建输出
            self._log("\n" + "-" * 40)
            self._log("📦 Step 4: 构建输出")
            self._log("-" * 40)
            
            # 统计镜头数
            total_shots = sum(len(s.shots) for s in final_scenes)
            self.state.total_shots = total_shots
            
            # 构建最终数据
            storyboard_data = StoryboardData(
                meta=StoryboardMeta(
                    generated_at=datetime.now().isoformat(),
                    source="小说分析",
                    art_style=self.state.art_style or "",
                    total_scenes=len(final_scenes),
                    total_shots=total_shots,
                ),
                scenes=final_scenes,
            )
            self.state.storyboard_data = storyboard_data
            
            self._log(f"   ✅ 总场景数: {len(final_scenes)}")
            self._log(f"   ✅ 总镜头数: {total_shots}")
            
            # 自动保存
            saved_files = {}
            if self.auto_save:
                saved_files = self._save_results()
            
            self._log("\n" + "=" * 60)
            self._log("✅ 分镜生成完成! (分步模式)")
            self._log("=" * 60)
            
            return {
                "success": True,
                "storyboard": storyboard_data.to_output_dict(),
                "summary": self.state.get_summary(),
                "saved_files": saved_files,
                "mode": "step_by_step",
            }
            
        except Exception as e:
            self.state.add_error(str(e))
            self._log(f"\n❌ 生成失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e),
                "state": self.state.to_dict(),
            }
    
    # ========================================================================
    # Step 1: 场景识别
    # ========================================================================
    
    def _analyze_scenes(self) -> List[SceneAnalysisResult]:
        """使用 LLM 分析场景"""
        # 构建角色上下文
        characters_context = ""
        if self.state.characters:
            chars_list = "\n".join([
                f"- {c.get('name', '')}: {c.get('description', '')[:50]}..."
                for c in self.state.characters
            ])
            characters_context = CHARACTERS_CONTEXT_TEMPLATE.format(
                characters_list=chars_list
            )
        
        # 构建提示词
        prompt = SCENE_ANALYSIS_PROMPT.format(
            content=self.state.content,
            characters_context=characters_context,
        )
        
        # 调用 LLM
        from langchain_core.messages import SystemMessage, HumanMessage
        
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        
        response_text = self._call_llm(messages)
        
        # 解析 JSON
        scenes_data = self._extract_json(response_text)
        
        if not scenes_data or "scenes" not in scenes_data:
            self._log("   ⚠️ 场景解析失败，尝试重新解析...")
            return []
        
        # 转换为数据对象
        results = []
        for scene_dict in scenes_data.get("scenes", []):
            results.append(SceneAnalysisResult.from_dict(scene_dict))
        
        return results
    
    # ========================================================================
    # Step 2: 镜头设计
    # ========================================================================
    
    def _design_all_shots(
        self,
        scene_analyses: List[SceneAnalysisResult]
    ) -> List[StoryboardScene]:
        """为所有场景设计镜头"""
        scenes = []
        
        for i, analysis in enumerate(scene_analyses):
            self._log(f"   🎥 设计场景 {analysis.sceneId}: {analysis.sceneName}")
            
            scene = self._design_scene_shots(analysis)
            scenes.append(scene)
            
            self.state.processed_scenes = i + 1
        
        self._log(f"   ✅ 完成 {len(scenes)} 个场景的镜头设计")
        return scenes
    
    def _design_scene_shots(
        self,
        analysis: SceneAnalysisResult
    ) -> StoryboardScene:
        """为单个场景设计镜头"""
        # 构建画风上下文
        style_context = ""
        if self.state.art_style_prompt:
            style_context = STYLE_CONTEXT_TEMPLATE.format(
                style_description=self.state.art_style_prompt
            )
        elif self.state.art_style:
            style_context = STYLE_CONTEXT_TEMPLATE.format(
                style_description=f"画风: {self.state.art_style}"
            )
        
        # 构建角色列表
        characters_str = "\n".join([
            f"- {c}" for c in analysis.characters
        ]) if analysis.characters else "无"
        
        # 构建对白列表
        dialogues_str = "\n".join([
            f"- {d}" for d in analysis.dialogues
        ]) if analysis.dialogues else "无"
        
        # 构建动作列表
        actions_str = "\n".join([
            f"- {a}" for a in analysis.keyActions
        ]) if analysis.keyActions else "无"
        
        # 构建提示词
        prompt = SHOT_DESIGN_PROMPT.format(
            scene_id=analysis.sceneId,
            scene_name=analysis.sceneName,
            location=analysis.location,
            time_of_day=analysis.timeOfDay,
            description=analysis.description,
            atmosphere=analysis.atmosphere,
            characters=characters_str,
            dialogues=dialogues_str,
            key_actions=actions_str,
            content=analysis.content or analysis.description,
            style_context=style_context,
        )
        
        # 调用 LLM
        from langchain_core.messages import SystemMessage, HumanMessage
        
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        
        response_text = self._call_llm(messages)
        
        # 解析 JSON
        shots_data = self._extract_json(response_text)
        
        # 构建场景对象
        shots = []
        if shots_data and "shots" in shots_data:
            for shot_dict in shots_data.get("shots", []):
                shot = StoryboardShot(
                    shotNumber=shot_dict.get("shotNumber", len(shots) + 1),
                    shotType=shot_dict.get("shotType", "中景镜头"),
                    camera=CameraInfo.from_dict(shot_dict.get("camera", {})),
                    characters=shot_dict.get("characters", []),
                    composition=shot_dict.get("composition", ""),
                    dialogues=[
                        DialogueInfo.from_dict(d)
                        for d in shot_dict.get("dialogues", [])
                    ],
                )
                shots.append(shot)
        
        return StoryboardScene(
            sceneId=analysis.sceneId,
            sceneName=analysis.sceneName,
            location=analysis.location,
            timeOfDay=analysis.timeOfDay,
            description=analysis.description,
            atmosphere=analysis.atmosphere,
            shots=shots,
        )
    
    # ========================================================================
    # Step 3: 提示词生成
    # ========================================================================
    
    def _generate_all_prompts(
        self,
        scenes: List[StoryboardScene]
    ) -> List[StoryboardScene]:
        """为所有场景的镜头生成提示词"""
        for scene in scenes:
            self._log(f"   ✨ 生成场景 {scene.sceneId} 的提示词")
            self._generate_scene_prompts(scene)
        
        self._log(f"   ✅ 完成所有提示词生成")
        return scenes
    
    def _generate_scene_prompts(self, scene: StoryboardScene):
        """为单个场景的所有镜头生成提示词"""
        if not scene.shots:
            return
        
        # 构建镜头列表 JSON
        shots_json = json.dumps([
            {
                "shotNumber": s.shotNumber,
                "shotType": s.shotType,
                "camera": s.camera.to_dict(),
                "characters": s.characters,
                "composition": s.composition,
                "dialogues": [d.to_dict() for d in s.dialogues],
            }
            for s in scene.shots
        ], ensure_ascii=False, indent=2)
        
        # 画风提示词
        style_prompt = self.state.art_style_prompt or self.state.art_style or "写实风格"
        
        # 构建提示词
        prompt = BATCH_PROMPT_GENERATION.format(
            scene_name=scene.sceneName,
            location=scene.location,
            time_of_day=scene.timeOfDay,
            atmosphere=scene.atmosphere,
            shots_json=shots_json,
            style_prompt=style_prompt,
        )
        
        # 调用 LLM
        from langchain_core.messages import SystemMessage, HumanMessage
        
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        
        response_text = self._call_llm(messages)
        
        # 解析 JSON
        prompts_data = self._extract_json(response_text)
        
        if prompts_data and "shots_prompts" in prompts_data:
            # 按 shotNumber 匹配
            prompts_map = {
                p["shotNumber"]: p.get("prompts", {})
                for p in prompts_data.get("shots_prompts", [])
            }
            
            for shot in scene.shots:
                if shot.shotNumber in prompts_map:
                    shot.prompts = PromptInfo.from_dict(prompts_map[shot.shotNumber])
    
    # ========================================================================
    # 工具方法
    # ========================================================================
    
    def _extract_json(self, text: str) -> Optional[Dict[str, Any]]:
        """从 LLM 响应中提取 JSON"""
        # 尝试匹配 ```json ... ``` 块
        json_match = re.search(r'```json\s*([\s\S]*?)\s*```', text)
        if json_match:
            json_str = json_match.group(1)
        else:
            # 尝试匹配 { ... } 块
            json_match = re.search(r'\{[\s\S]*\}', text)
            if json_match:
                json_str = json_match.group(0)
            else:
                return None
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            self._log(f"   ⚠️ JSON 解析错误: {str(e)}")
            return None
    
    def _save_results(self) -> Dict[str, str]:
        """保存结果到文件"""
        if not self.state.storyboard_data:
            return {}
        
        output_path = Path(self.output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        saved_files = {}
        
        # 保存 storyboard.json
        storyboard_file = output_path / "storyboard.json"
        with open(storyboard_file, 'w', encoding='utf-8') as f:
            json.dump(
                self.state.storyboard_data.to_output_dict(),
                f,
                ensure_ascii=False,
                indent=2
            )
        saved_files["storyboard"] = str(storyboard_file)
        self._log(f"   💾 已保存: {storyboard_file}")
        
        return saved_files
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_storyboard(self) -> Optional[Dict[str, Any]]:
        """获取分镜数据"""
        if self.state.storyboard_data:
            return self.state.storyboard_data.to_output_dict()
        return None
    
    def get_scenes(self) -> List[StoryboardScene]:
        """获取所有场景"""
        if self.state.storyboard_data:
            return self.state.storyboard_data.scenes
        return []
    
    def get_summary(self) -> Dict[str, Any]:
        """获取处理摘要"""
        return self.state.get_summary()


# ============================================================================
# 便捷函数
# ============================================================================

def generate_storyboard(
    content: str,
    art_style: Optional[str] = None,
    art_style_prompt: Optional[str] = None,
    characters: Optional[List[Dict[str, Any]]] = None,
    model: Optional[str] = None,
    verbose: bool = True,
    output_dir: Optional[str] = None,
    auto_save: bool = True,
    unified_mode: bool = True,
) -> Dict[str, Any]:
    """
    生成分镜的便捷函数
    
    Args:
        content: 小说文本内容
        art_style: 画风名称
        art_style_prompt: 画风详细提示词
        characters: 角色列表
        model: 模型名称
        verbose: 是否输出日志
        output_dir: 输出目录
        auto_save: 是否自动保存
        unified_mode: 是否使用单次推理模式（默认True，更快更完整）
        
    Returns:
        生成结果
        
    使用示例:
        # 默认使用单次推理模式（推荐）
        result = generate_storyboard(novel_content)
        
        # 对于超长内容，可以使用分步模式
        result = generate_storyboard(novel_content, unified_mode=False)
    """
    agent = StoryboardGeneratorAgent(
        model=model,
        verbose=verbose,
        output_dir=output_dir,
        auto_save=auto_save,
        unified_mode=unified_mode,
    )
    
    return agent.generate(
        content=content,
        art_style=art_style,
        art_style_prompt=art_style_prompt,
        characters=characters,
    )

