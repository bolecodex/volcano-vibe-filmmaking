"""
🤖 NovelAnalyzerOrchestrator - 小说分析编排 Agent

协调 HighlightAgent、StylePromptAgent、EntityAgent 完成小说综合分析。

输出:
- 故事梗概
- 美术风格
- 主体列表（角色 + 场景）
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from langsmith import traceable

from core.config import LLMConfig, create_llm, get_llm_config

from agents.highlight_agent import HighlightAgent
from agents.style_prompt_agent import StylePromptAgent
from agents.entity_agent import EntityAgent

from .models import (
    AnalysisPhase,
    ArtStyleResult,
    EntityResult,
    HighlightItem,
    NovelAnalysisResult,
    OrchestratorState,
    SynopsisResult,
)
from .prompts import (
    ORCHESTRATOR_SYSTEM_PROMPT,
    ANALYSIS_TASK_TEMPLATE,
    OUTPUT_FORMAT_TEMPLATE,
)
from .tools import create_orchestrator_tools


class NovelAnalyzerOrchestrator:
    """
    小说分析编排 Agent
    
    协调 HighlightAgent、StylePromptAgent、EntityAgent 完成综合分析。
    
    工作流程:
    1. Phase 1 (并行): HighlightAgent + StylePromptAgent
    2. Phase 2 (串行): EntityAgent (使用 Phase 1 的画风)
    3. Phase 3 (聚合): 汇总结果并格式化输出
    
    使用示例:
        # 从文件分析
        orchestrator = NovelAnalyzerOrchestrator()
        result = orchestrator.analyze_file("novel.md")
        
        # 从文本分析
        result = orchestrator.analyze_content(novel_text)
        
        # 获取格式化输出
        print(result["formatted_output"])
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
        enable_storyboard: bool = True,
        on_progress: Optional[Callable[[str, str, int], None]] = None,
        on_log: Optional[Callable[[str], None]] = None,
    ):
        """
        初始化编排器
        
        Args:
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            verbose: 是否输出详细日志
            output_dir: 输出目录（可选，默认 ./output/novel_analysis）
            auto_save: 是否自动保存 JSON 结果（默认 True）
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
            enable_storyboard: 是否启用分镜生成（Phase 4，默认 True）
            on_progress: 进度回调函数 (phase: str, message: str, progress: int) -> None
            on_log: 日志回调函数 (message: str) -> None，用于将日志发送到 SSE 流
        """
        self.verbose = verbose
        self.output_dir = output_dir or "./output/novel_analysis"
        self.auto_save = auto_save
        self.streaming = streaming
        self.on_token = on_token
        self.enable_storyboard = enable_storyboard
        self.on_progress = on_progress
        self.on_log = on_log
        
        # 创建 LLM（启用流式输出时设置 streaming=True）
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
        
        # 子 Agents (延迟初始化)
        self._highlight_agent: Optional[HighlightAgent] = None
        self._style_agent: Optional[StylePromptAgent] = None
        self._entity_agent: Optional[EntityAgent] = None
        self._storyboard_agent = None  # StoryboardGeneratorAgent (可选)
        
        # 状态
        self.state = OrchestratorState()
        
        # 消息日志
        self.messages: List[str] = []
        
        # DeepAgent (可选)
        self._agent = None
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
        self.state.messages.append(message)
        # 同时发送到 SSE 日志流
        if self.on_log:
            self.on_log(message)
    
    def _emit_progress(self, phase: str, message: str, progress: int):
        """
        发送进度事件
        
        Args:
            phase: 当前阶段 (phase1, phase2, phase3, phase4, save, completed)
            message: 进度消息
            progress: 进度百分比 (0-100)
        """
        if self.on_progress:
            self.on_progress(phase, message, progress)
    
    # ========================================================================
    # 子Agent 懒加载
    # ========================================================================
    
    @property
    def highlight_agent(self) -> HighlightAgent:
        """获取 HighlightAgent (延迟初始化)"""
        if self._highlight_agent is None:
            self._highlight_agent = HighlightAgent(
                llm_config=self._llm_config,
                verbose=self.verbose,
                streaming=self.streaming,
                on_token=self.on_token
            )
        return self._highlight_agent
    
    @property
    def style_agent(self) -> StylePromptAgent:
        """获取 StylePromptAgent (延迟初始化)"""
        if self._style_agent is None:
            self._style_agent = StylePromptAgent(
                llm_config=self._llm_config,
                verbose=self.verbose,
                streaming=self.streaming,
                on_token=self.on_token
            )
        return self._style_agent
    
    @property
    def entity_agent(self) -> EntityAgent:
        """获取 EntityAgent (延迟初始化)"""
        if self._entity_agent is None:
            self._entity_agent = EntityAgent(
                llm_config=self._llm_config,
                verbose=self.verbose,
                streaming=self.streaming,
                on_token=self.on_token
            )
        return self._entity_agent
    
    @property
    def storyboard_agent(self):
        """获取 StoryboardGeneratorAgent (延迟初始化)"""
        if self._storyboard_agent is None:
            from agents.storyboard_generator import StoryboardGeneratorAgent
            self._storyboard_agent = StoryboardGeneratorAgent(
                llm_config=self._llm_config,
                verbose=self.verbose,
                output_dir=self.output_dir,
                auto_save=False,  # 由 orchestrator 统一保存
                streaming=self.streaming,
                on_token=self.on_token
            )
        return self._storyboard_agent
    
    # ========================================================================
    # DeepAgent 创建
    # ========================================================================
    
    def _create_agent(self):
        """创建 DeepAgent (可选)"""
        try:
            from deepagents import create_deep_agent
            
            tools = create_orchestrator_tools(self)
            
            self._agent = create_deep_agent(
                model=self.llm,
                tools=tools,
                system_prompt=ORCHESTRATOR_SYSTEM_PROMPT,
            )
            self._log("✅ DeepAgent 创建成功")
        except ImportError:
            self._agent = None
            self._log("⚠️ deepagents 未安装，将使用直接执行模式")
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="NovelAnalyzerOrchestrator.analyze_content", run_type="chain")
    def analyze_content(self, content: str) -> Dict[str, Any]:
        """
        分析小说内容
        
        Args:
            content: 小说文本内容
            
        Returns:
            分析结果
        """
        self._log("\n" + "=" * 60)
        self._log("📚 小说分析编排 Agent 启动")
        self._log("=" * 60)
        
        # 重置状态
        self.state.reset()
        self.messages = []
        
        # 加载内容
        self.state.content = content
        self.state.content_length = len(content)
        self._log(f"\n📖 加载内容: {len(content)} 字符")
        
        # 执行分析流程
        return self._process_direct()
    
    @traceable(name="NovelAnalyzerOrchestrator.analyze_file", run_type="chain")
    def analyze_file(self, file_path: str) -> Dict[str, Any]:
        """
        分析小说文件
        
        Args:
            file_path: 小说文件路径
            
        Returns:
            分析结果
        """
        path = Path(file_path)
        if not path.exists():
            return {
                "success": False,
                "error": f"文件不存在: {file_path}"
            }
        
        try:
            content = path.read_text(encoding="utf-8")
            self.state.source_file = str(path)
            return self.analyze_content(content)
        except Exception as e:
            return {
                "success": False,
                "error": f"读取文件失败: {str(e)}"
            }
    
    # ========================================================================
    # 直接执行模式 (无 DeepAgent)
    # ========================================================================
    
    @traceable(name="NovelAnalyzerOrchestrator._process_direct", run_type="chain")
    def _process_direct(self) -> Dict[str, Any]:
        """
        直接执行模式
        
        按照混合并行+串行策略执行分析。
        """
        try:
            # ============================================================
            # Phase 1: 并行执行 HighlightAgent + StylePromptAgent
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE1_PARALLEL
            self._log("\n" + "-" * 40)
            self._log("🚀 Phase 1: 并行分析 (梗概 + 风格)")
            self._log("-" * 40)
            self._emit_progress("phase1", "开始并行分析 (梗概 + 风格)", 5)
            
            # 使用线程池并行执行
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                # 提交任务
                highlight_future = executor.submit(self._run_highlight_agent)
                style_future = executor.submit(self._run_style_agent)
                
                self._emit_progress("phase1", "正在分析梗概和风格...", 15)
                
                # 等待完成
                highlight_result = highlight_future.result()
                style_result = style_future.result()
            
            # 保存结果
            self.state.highlight_result = highlight_result
            self.state.style_result = style_result
            
            # 解析结果
            self._parse_highlight_result(highlight_result)
            self._parse_style_result(style_result)
            
            self.state.phase_status["phase1"] = "completed"
            self._log("✅ Phase 1 完成")
            self._emit_progress("phase1", "并行分析完成", 30)
            
            # ============================================================
            # Phase 2: 串行执行 EntityAgent
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE2_ENTITY
            self._log("\n" + "-" * 40)
            self._log("🔍 Phase 2: 实体提取")
            self._log("-" * 40)
            self._emit_progress("phase2", "开始实体提取", 35)
            
            # 使用 Phase 1 分析出的画风
            style = self.state.derived_style or "写实"
            self._log(f"   使用画风: {style}")
            
            entity_result = self._run_entity_agent(style=style)
            self.state.entity_result = entity_result
            self._parse_entity_result(entity_result)
            
            self.state.phase_status["phase2"] = "completed"
            self._log("✅ Phase 2 完成")
            self._emit_progress("phase2", "实体提取完成", 60)
            
            # ============================================================
            # Phase 3: 聚合结果
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE3_AGGREGATE
            self._log("\n" + "-" * 40)
            self._log("📦 Phase 3: 结果聚合")
            self._log("-" * 40)
            self._emit_progress("phase3", "聚合分析结果", 65)
            
            final_result = self._aggregate_all_results()
            
            self.state.phase_status["phase3"] = "completed"
            self._log("✅ Phase 3 完成")
            self._emit_progress("phase3", "结果聚合完成", 70)
            
            # ============================================================
            # Phase 4: 分镜生成
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE4_STORYBOARD
            self._log("\n" + "-" * 40)
            self._log("🎬 Phase 4: 分镜生成")
            self._log("-" * 40)
            self._emit_progress("phase4", "开始生成分镜", 75)
            
            storyboard_result = self._run_storyboard_agent()
            self.state.storyboard_result = storyboard_result
            
            if storyboard_result.get("success"):
                final_result["storyboard"] = storyboard_result.get("storyboard")
                self._log("✅ Phase 4 完成")
                self._emit_progress("phase4", "分镜生成完成", 95)
            else:
                self._log(f"⚠️ Phase 4 失败: {storyboard_result.get('error', '未知错误')}")
                self._emit_progress("phase4", f"分镜生成失败: {storyboard_result.get('error', '未知错误')}", 95)
            
            self.state.phase_status["phase4"] = "completed"
            
            self.state.current_phase = AnalysisPhase.COMPLETED
            
            # ============================================================
            # 自动保存 JSON 结果
            # ============================================================
            if self.auto_save:
                self._emit_progress("save", "保存结果", 98)
                save_result = self._save_json_results()
                final_result["saved_files"] = save_result.get("files", {})
            
            self._log("\n" + "=" * 60)
            self._log("✅ 分析完成!")
            self._log("=" * 60)
            self._emit_progress("completed", "分析完成", 100)
            
            return final_result
            
        except Exception as e:
            self.state.current_phase = AnalysisPhase.FAILED
            self.state.errors.append(str(e))
            self._log(f"\n❌ 分析失败: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "state": self.state.to_dict()
            }
    
    # ========================================================================
    # 子Agent 执行
    # ========================================================================
    
    def _run_highlight_agent(self) -> Dict[str, Any]:
        """执行 HighlightAgent"""
        self._log("   🌟 HighlightAgent 开始分析...")
        try:
            result = self.highlight_agent.analyze_content(self.state.content)
            self._log(f"   🌟 HighlightAgent 完成: success={result.get('success')}")
            return result
        except Exception as e:
            self._log(f"   ❌ HighlightAgent 失败: {str(e)}")
            self.state.errors.append(f"HighlightAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _run_style_agent(self) -> Dict[str, Any]:
        """执行 StylePromptAgent"""
        self._log("   🎨 StylePromptAgent 开始分析...")
        try:
            result = self.style_agent.process(self.state.content)
            self._log(f"   🎨 StylePromptAgent 完成: success={result.get('success')}")
            return result
        except Exception as e:
            self._log(f"   ❌ StylePromptAgent 失败: {str(e)}")
            self.state.errors.append(f"StylePromptAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _run_entity_agent(self, style: str = "写实") -> Dict[str, Any]:
        """执行 EntityAgent"""
        self._log(f"   👥 EntityAgent 开始提取 (画风: {style})...")
        try:
            result = self.entity_agent.extract_from_content(
                self.state.content,
                style=style
            )
            self._log(f"   👥 EntityAgent 完成: success={result.get('success')}")
            
            # 获取 JSON 格式的结果
            if result.get("success"):
                result["characters_json"] = self.entity_agent.get_characters_json()
                result["scenes_json"] = self.entity_agent.get_scenes_json()
            
            return result
        except Exception as e:
            self._log(f"   ❌ EntityAgent 失败: {str(e)}")
            self.state.errors.append(f"EntityAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _run_storyboard_agent(self) -> Dict[str, Any]:
        """执行 StoryboardGeneratorAgent"""
        self._log("   🎬 StoryboardGeneratorAgent 开始生成分镜...")
        try:
            result = self.storyboard_agent.generate_from_analysis(
                content=self.state.content,
                synopsis=self.state.synopsis.to_dict() if self.state.synopsis else None,
                art_style=self.state.art_style.to_dict() if self.state.art_style else None,
                entities=self.state.entities.to_dict() if self.state.entities else None,
                highlights=[h.to_dict() for h in self.state.highlights],
            )
            self._log(f"   🎬 StoryboardGeneratorAgent 完成: success={result.get('success')}")
            return result
        except Exception as e:
            self._log(f"   ❌ StoryboardGeneratorAgent 失败: {str(e)}")
            self.state.errors.append(f"StoryboardGeneratorAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # 结果解析
    # ========================================================================
    
    def _parse_highlight_result(self, result: Dict[str, Any]):
        """解析 HighlightAgent 结果"""
        if not result.get("success"):
            self._log(f"   ⚠️ HighlightAgent 未成功: {result.get('error', '未知错误')}")
            return
        
        analysis = result.get("analysis", {})
        if not analysis:
            self._log("   ⚠️ HighlightAgent 返回空 analysis")
            return
        
        # 解析 synopsis
        synopsis_data = analysis.get("synopsis", {})
        if synopsis_data:
            self.state.synopsis = SynopsisResult(
                title=synopsis_data.get("title", ""),
                genre=synopsis_data.get("genre", ""),
                summary=synopsis_data.get("summary", ""),
                core_conflict=synopsis_data.get("core_conflict", ""),
                themes=synopsis_data.get("themes", []) or synopsis_data.get("main_characters", []),
            )
            self._log(f"   📋 梗概: {self.state.synopsis.title}")
        else:
            self._log("   ⚠️ 未获取到梗概数据")
        
        # 解析 highlights
        highlights_data = analysis.get("highlights", [])
        self.state.highlights = [
            HighlightItem(
                index=h.get("index", i + 1),
                title=h.get("title", ""),
                description=h.get("description", ""),
                # 兼容 highlight_type 和 type 两种字段名
                highlight_type=h.get("highlight_type", h.get("type", "")),
            )
            for i, h in enumerate(highlights_data)
        ]
        
        self._log(f"   ✨ 亮点数: {len(self.state.highlights)}")
    
    def _parse_style_result(self, result: Dict[str, Any]):
        """解析 StylePromptAgent 结果"""
        if not result.get("success"):
            self._log(f"   ⚠️ StylePromptAgent 未成功: {result.get('error', '未知错误')}")
            return
        
        style_prompt = result.get("style_prompt", {})
        analysis = result.get("analysis", {})
        
        # 尝试从 result 字段获取更完整的数据
        full_result = result.get("result", {})
        
        # 优先使用 style_prompt，否则使用 result
        base_style = (
            style_prompt.get("base_style") or 
            full_result.get("base_style") or 
            ""
        )
        detailed_prompt = (
            style_prompt.get("detailed_prompt") or 
            style_prompt.get("detailed_description") or
            full_result.get("detailed_description") or 
            ""
        )
        
        # 提取风格关键词（从 base_style 分割）
        style_keywords = []
        if base_style:
            # 按常见分隔符分割
            import re
            keywords = re.split(r'[,，、\s]+', base_style)
            style_keywords = [k.strip() for k in keywords if k.strip()]
        
        self.state.art_style = ArtStyleResult(
            base_style=base_style,
            style_keywords=style_keywords,
            detailed_prompt=detailed_prompt,
            mood=analysis.get("mood", full_result.get("mood", "")),
            genre=analysis.get("genre", full_result.get("genre", "")),
        )
        
        # 提取画风供 EntityAgent 使用
        self.state.derived_style = self.state.art_style.base_style or "写实"
        
        self._log(f"   🎨 画风: {self.state.art_style.base_style}")
        self._log(f"   🎭 基调: {self.state.art_style.mood}")
    
    def _parse_entity_result(self, result: Dict[str, Any]):
        """解析 EntityAgent 结果"""
        if not result.get("success"):
            return
        
        characters_json = result.get("characters_json", {})
        scenes_json = result.get("scenes_json", {})
        
        characters = characters_json.get("data", [])
        scenes = scenes_json.get("data", [])
        
        self.state.entities = EntityResult(
            characters=characters,
            scenes=scenes,
            character_count=len(characters),
            scene_count=len(scenes),
        )
        
        self._log(f"   👤 角色数: {self.state.entities.character_count}")
        self._log(f"   🏠 场景数: {self.state.entities.scene_count}")
    
    # ========================================================================
    # 结果聚合
    # ========================================================================
    
    def _aggregate_all_results(self) -> Dict[str, Any]:
        """聚合所有结果"""
        # 生成格式化输出
        formatted_output = self._generate_formatted_output()
        
        # 构建最终结果
        result = NovelAnalysisResult(
            success=True,
            source_file=self.state.source_file,
            content_length=self.state.content_length,
            synopsis=self.state.synopsis.to_dict() if self.state.synopsis else None,
            highlights=[h.to_dict() for h in self.state.highlights],
            art_style=self.state.art_style.to_dict() if self.state.art_style else None,
            entities=self.state.entities.to_dict() if self.state.entities else None,
            formatted_output=formatted_output,
            errors=self.state.errors,
        )
        
        return result.to_dict()
    
    def _generate_formatted_output(self) -> str:
        """生成格式化输出"""
        # 角色表格
        character_table = self._generate_character_table()
        
        # 场景表格
        scene_table = self._generate_scene_table()
        
        # 亮点列表
        highlights_list = self._generate_highlights_list()
        
        # 分镜部分
        storyboard_section = self._generate_storyboard_section()
        
        # 风格关键词
        style_keywords = ""
        if self.state.art_style and self.state.art_style.style_keywords:
            style_keywords = " ".join(
                f"`{kw}`" for kw in self.state.art_style.style_keywords
            )
        
        # 填充模板
        output = OUTPUT_FORMAT_TEMPLATE.format(
            title=self.state.synopsis.title if self.state.synopsis else "未知",
            genre=self.state.synopsis.genre if self.state.synopsis else "未知",
            summary=self.state.synopsis.summary if self.state.synopsis else "无",
            core_conflict=self.state.synopsis.core_conflict if self.state.synopsis else "无",
            base_style=self.state.art_style.base_style if self.state.art_style else "未分析",
            style_keywords=style_keywords,
            mood=self.state.art_style.mood if self.state.art_style else "未分析",
            detailed_prompt=self.state.art_style.detailed_prompt if self.state.art_style else "无",
            character_count=self.state.entities.character_count if self.state.entities else 0,
            character_table=character_table,
            scene_count=self.state.entities.scene_count if self.state.entities else 0,
            scene_table=scene_table,
            highlights_list=highlights_list,
            storyboard_section=storyboard_section,
        )
        
        return output
    
    def _generate_character_table(self) -> str:
        """生成角色表格"""
        if not self.state.entities or not self.state.entities.characters:
            return "暂无角色数据"
        
        lines = ["| 角色 | 性别 | 年龄段 | 特征描述 |", "|------|------|--------|----------|"]
        
        for char in self.state.entities.characters:
            ctx = char.get("elementCtx", {})
            name = ctx.get("name", "未知")
            gender = ctx.get("gender", "-")
            age_group = ctx.get("ageGroup", "-")
            
            # 简化描述
            prompt = ctx.get("prompt", "")
            desc = prompt[:50] + "..." if len(prompt) > 50 else prompt
            
            lines.append(f"| {name} | {gender} | {age_group} | {desc} |")
        
        return "\n".join(lines)
    
    def _generate_scene_table(self) -> str:
        """生成场景表格"""
        if not self.state.entities or not self.state.entities.scenes:
            return "暂无场景数据"
        
        lines = ["| 场景 | 风格 | 描述 |", "|------|------|------|"]
        
        for scene in self.state.entities.scenes:
            ctx = scene.get("elementCtx", {})
            name = ctx.get("name", "未知")
            style = ctx.get("style", "-")
            
            # 简化描述
            prompt = ctx.get("prompt", "")
            desc = prompt[:50] + "..." if len(prompt) > 50 else prompt
            
            lines.append(f"| {name} | {style} | {desc} |")
        
        return "\n".join(lines)
    
    def _generate_highlights_list(self) -> str:
        """生成亮点列表"""
        if not self.state.highlights:
            return "暂无亮点数据"
        
        lines = []
        for h in self.state.highlights:
            lines.append(f"### 亮点{h.index}: {h.title}")
            lines.append(f"> {h.description}")
            lines.append("")
        
        return "\n".join(lines)
    
    def _generate_storyboard_section(self) -> str:
        """生成分镜部分"""
        if not self.state.storyboard_result or not self.state.storyboard_result.get("success"):
            return ""
        
        storyboard = self.state.storyboard_result.get("storyboard", {})
        shots = storyboard.get("shots", [])
        
        if not shots:
            return ""
        
        lines = [
            "---",
            "",
            "## 🎬 场景分镜",
            "",
            f"**分镜数量**: {len(shots)} 个镜头",
            "",
        ]
        
        for i, shot in enumerate(shots[:10], 1):  # 只显示前10个镜头
            shot_id = shot.get("shot_id", i)
            scene = shot.get("scene", "")
            description = shot.get("description", "")
            characters = shot.get("characters", [])
            dialogue = shot.get("dialogue", "")
            action = shot.get("action", "")
            camera = shot.get("camera", "")
            
            lines.append(f"### 镜头 {shot_id}")
            if scene:
                lines.append(f"**场景**: {scene}")
            if description:
                lines.append(f"**画面**: {description}")
            if characters:
                char_str = ", ".join(characters) if isinstance(characters, list) else str(characters)
                lines.append(f"**角色**: {char_str}")
            if camera:
                lines.append(f"**镜头**: {camera}")
            if action:
                lines.append(f"**动作**: {action}")
            if dialogue:
                lines.append(f"**对白**: {dialogue}")
            lines.append("")
        
        if len(shots) > 10:
            lines.append(f"*... 还有 {len(shots) - 10} 个镜头未显示 ...*")
            lines.append("")
        
        return "\n".join(lines)
    
    # ========================================================================
    # JSON 结果保存
    # ========================================================================
    
    def _save_json_results(self) -> Dict[str, Any]:
        """
        保存 JSON 结果到文件
        
        Returns:
            保存结果，包含保存的文件路径
        """
        import json
        
        output_path = Path(self.output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        saved_files = {}
        
        self._log("\n" + "-" * 40)
        self._log(f"💾 保存 JSON 结果到: {output_path}")
        self._log("-" * 40)
        
        try:
            # 保存角色 JSON
            if self.state.entities and self.state.entities.characters:
                characters_file = output_path / "characters.json"
                characters_data = {
                    "code": 200,
                    "msg": "操作成功",
                    "data": self.state.entities.characters
                }
                with open(characters_file, 'w', encoding='utf-8') as f:
                    json.dump(characters_data, f, ensure_ascii=False, indent=2)
                saved_files["characters"] = str(characters_file)
                self._log(f"   ✅ 角色文件: {characters_file}")
            
            # 保存场景 JSON
            if self.state.entities and self.state.entities.scenes:
                scenes_file = output_path / "scenes.json"
                scenes_data = {
                    "code": 200,
                    "msg": "操作成功",
                    "data": self.state.entities.scenes
                }
                with open(scenes_file, 'w', encoding='utf-8') as f:
                    json.dump(scenes_data, f, ensure_ascii=False, indent=2)
                saved_files["scenes"] = str(scenes_file)
                self._log(f"   ✅ 场景文件: {scenes_file}")
            
            # 保存完整分析结果 JSON（解析后的结构化数据）
            analysis_file = output_path / "analysis.json"
            analysis_data = {
                "synopsis": self.state.synopsis.to_dict() if self.state.synopsis else None,
                "art_style": self.state.art_style.to_dict() if self.state.art_style else None,
                "highlights": [h.to_dict() for h in self.state.highlights],
                "entities": self.state.entities.to_dict() if self.state.entities else None,
                "storyboard": self.state.storyboard_result.get("storyboard") if self.state.storyboard_result and self.state.storyboard_result.get("success") else None,
            }
            with open(analysis_file, 'w', encoding='utf-8') as f:
                json.dump(analysis_data, f, ensure_ascii=False, indent=2)
            saved_files["analysis"] = str(analysis_file)
            self._log(f"   ✅ 分析结果: {analysis_file}")
            
            # 保存所有子Agent原始产物的聚合 JSON
            full_result_file = output_path / "full_result.json"
            full_result_data = {
                "code": 200,
                "msg": "操作成功",
                "data": {
                    "source_file": self.state.source_file,
                    "content_length": self.state.content_length,
                    "phases": {
                        "phase1_highlight": self.state.highlight_result,
                        "phase1_style": self.state.style_result,
                        "phase2_entity": self.state.entity_result,
                        "phase4_storyboard": self.state.storyboard_result,
                    },
                    "parsed_results": {
                        "synopsis": self.state.synopsis.to_dict() if self.state.synopsis else None,
                        "art_style": self.state.art_style.to_dict() if self.state.art_style else None,
                        "highlights": [h.to_dict() for h in self.state.highlights],
                        "entities": self.state.entities.to_dict() if self.state.entities else None,
                        "storyboard": self.state.storyboard_result.get("storyboard") if self.state.storyboard_result and self.state.storyboard_result.get("success") else None,
                    },
                    "errors": self.state.errors,
                }
            }
            with open(full_result_file, 'w', encoding='utf-8') as f:
                json.dump(full_result_data, f, ensure_ascii=False, indent=2)
            saved_files["full_result"] = str(full_result_file)
            self._log(f"   ✅ 完整聚合结果: {full_result_file}")
            
            # 保存 Markdown 报告
            report_file = output_path / "report.md"
            formatted_output = self._generate_formatted_output()
            with open(report_file, 'w', encoding='utf-8') as f:
                f.write(formatted_output)
            saved_files["report"] = str(report_file)
            self._log(f"   ✅ Markdown 报告: {report_file}")
            
            return {"success": True, "files": saved_files}
            
        except Exception as e:
            self._log(f"   ❌ 保存失败: {str(e)}")
            return {"success": False, "error": str(e), "files": saved_files}
    
    def save_results(self, output_dir: Optional[str] = None) -> Dict[str, Any]:
        """
        手动保存分析结果到指定目录
        
        Args:
            output_dir: 输出目录（可选，默认使用初始化时的设置）
            
        Returns:
            保存结果
        """
        if output_dir:
            self.output_dir = output_dir
        return self._save_json_results()
    
    # ========================================================================
    # 工具函数实现 (供 DeepAgent 调用)
    # ========================================================================
    
    def _tool_load_content(
        self, 
        file_path: str = None, 
        content: str = None
    ) -> Dict[str, Any]:
        """工具: 加载内容"""
        if file_path:
            path = Path(file_path)
            if not path.exists():
                return {"success": False, "error": f"文件不存在: {file_path}"}
            
            try:
                content = path.read_text(encoding="utf-8")
                self.state.source_file = str(path)
            except Exception as e:
                return {"success": False, "error": f"读取文件失败: {str(e)}"}
        
        if not content:
            return {"success": False, "error": "请提供 file_path 或 content"}
        
        self.state.content = content
        self.state.content_length = len(content)
        self.state.current_phase = AnalysisPhase.LOADING
        
        preview = content[:200] + "..." if len(content) > 200 else content
        
        return {
            "success": True,
            "content_length": len(content),
            "preview": preview,
        }
    
    def _tool_analyze_highlights(self) -> Dict[str, Any]:
        """工具: 分析梗概"""
        if not self.state.content:
            return {"success": False, "error": "请先加载内容"}
        
        result = self._run_highlight_agent()
        self.state.highlight_result = result
        self._parse_highlight_result(result)
        
        return {
            "success": result.get("success", False),
            "synopsis": self.state.synopsis.to_dict() if self.state.synopsis else None,
            "highlights": [h.to_dict() for h in self.state.highlights],
        }
    
    def _tool_analyze_style(self) -> Dict[str, Any]:
        """工具: 分析风格"""
        if not self.state.content:
            return {"success": False, "error": "请先加载内容"}
        
        result = self._run_style_agent()
        self.state.style_result = result
        self._parse_style_result(result)
        
        return {
            "success": result.get("success", False),
            "base_style": self.state.art_style.base_style if self.state.art_style else None,
            "style_keywords": self.state.art_style.style_keywords if self.state.art_style else [],
            "detailed_prompt": self.state.art_style.detailed_prompt if self.state.art_style else None,
            "mood": self.state.art_style.mood if self.state.art_style else None,
            "genre": self.state.art_style.genre if self.state.art_style else None,
        }
    
    def _tool_extract_entities(self, style: str = None) -> Dict[str, Any]:
        """工具: 提取实体"""
        if not self.state.content:
            return {"success": False, "error": "请先加载内容"}
        
        # 使用传入的 style 或已分析的 style
        use_style = style or self.state.derived_style or "写实"
        
        result = self._run_entity_agent(style=use_style)
        self.state.entity_result = result
        self._parse_entity_result(result)
        
        return {
            "success": result.get("success", False),
            "characters": self.state.entities.characters if self.state.entities else [],
            "scenes": self.state.entities.scenes if self.state.entities else [],
            "character_count": self.state.entities.character_count if self.state.entities else 0,
            "scene_count": self.state.entities.scene_count if self.state.entities else 0,
        }
    
    def _tool_aggregate_results(self) -> Dict[str, Any]:
        """工具: 聚合结果"""
        self.state.current_phase = AnalysisPhase.PHASE3_AGGREGATE
        
        return {
            "success": True,
            "synopsis": self.state.synopsis.to_dict() if self.state.synopsis else None,
            "art_style": self.state.art_style.to_dict() if self.state.art_style else None,
            "entities": self.state.entities.to_dict() if self.state.entities else None,
        }
    
    def _tool_get_formatted_output(self) -> str:
        """工具: 获取格式化输出"""
        return self._generate_formatted_output()
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_synopsis(self) -> Optional[Dict[str, Any]]:
        """获取故事梗概"""
        return self.state.synopsis.to_dict() if self.state.synopsis else None
    
    def get_art_style(self) -> Optional[Dict[str, Any]]:
        """获取美术风格"""
        return self.state.art_style.to_dict() if self.state.art_style else None
    
    def get_entities(self) -> Optional[Dict[str, Any]]:
        """获取实体列表"""
        return self.state.entities.to_dict() if self.state.entities else None
    
    def get_formatted_output(self) -> str:
        """获取格式化输出"""
        return self._generate_formatted_output()


# ============================================================================
# 便捷函数
# ============================================================================

def analyze_novel(
    content: str = None,
    file_path: str = None,
    model: str = None,
    verbose: bool = True,
    output_dir: str = None,
    auto_save: bool = True,
    streaming: bool = False,
    on_token: Callable[[str], None] = None,
    enable_storyboard: bool = True,
    on_progress: Callable[[str, str, int], None] = None,
    on_log: Callable[[str], None] = None,
) -> Dict[str, Any]:
    """
    分析小说内容（便捷函数）
    
    Args:
        content: 小说文本内容（与 file_path 二选一）
        file_path: 小说文件路径（与 content 二选一）
        model: 模型名称
        verbose: 是否输出日志
        output_dir: 输出目录（默认 ./output/novel_analysis）
        auto_save: 是否自动保存 JSON 结果（默认 True）
        streaming: 是否启用流式输出
        on_token: 流式输出时的 token 回调函数
        enable_storyboard: 是否启用分镜生成（Phase 4，默认 True）
        on_progress: 进度回调函数 (phase: str, message: str, progress: int) -> None
        on_log: 日志回调函数 (message: str) -> None，用于将日志发送到 SSE 流
        
    Returns:
        分析结果
        
    使用示例:
        # 从文件分析（自动保存到默认目录，包含分镜）
        result = analyze_novel(file_path="novel.md")
        
        # 指定输出目录
        result = analyze_novel(file_path="novel.md", output_dir="./my_output")
        
        # 禁用自动保存
        result = analyze_novel(content=novel_text, auto_save=False)
        
        # 禁用分镜生成
        result = analyze_novel(file_path="novel.md", enable_storyboard=False)
        
        # 启用流式输出
        result = analyze_novel(
            file_path="novel.md",
            streaming=True,
            on_token=lambda t: print(t, end="", flush=True)
        )
        
        # 使用进度回调（用于后端 SSE 推送）
        result = analyze_novel(
            file_path="novel.md",
            on_progress=lambda phase, msg, prog: print(f"[{phase}] {prog}% - {msg}"),
            on_log=lambda msg: print(f"LOG: {msg}")
        )
        
        # 获取结果
        print(result["synopsis"])       # 故事梗概
        print(result["art_style"])      # 美术风格
        print(result["entities"])       # 主体列表
        print(result["storyboard"])     # 分镜数据
        print(result["formatted_output"])  # 格式化报告
        print(result["saved_files"])    # 保存的文件路径
    """
    orchestrator = NovelAnalyzerOrchestrator(
        model=model,
        verbose=verbose,
        output_dir=output_dir,
        auto_save=auto_save,
        streaming=streaming,
        on_token=on_token,
        enable_storyboard=enable_storyboard,
        on_progress=on_progress,
        on_log=on_log,
    )
    
    if file_path:
        return orchestrator.analyze_file(file_path)
    elif content:
        return orchestrator.analyze_content(content)
    else:
        return {"success": False, "error": "请提供 content 或 file_path"}

