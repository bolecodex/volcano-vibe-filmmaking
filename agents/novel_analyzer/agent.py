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
import uuid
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
from .checkpoint import CheckpointManager, ExecutionCheckpoint
from .db_writer import AnalysisDBWriter


class NovelAnalyzerOrchestrator:
    """
    小说分析编排 Agent
    
    协调 HighlightAgent、StylePromptAgent、EntityAgent 完成综合分析。
    
    工作流程:
    1. Phase 1 (并行): HighlightAgent + StylePromptAgent
    2. Phase 2 (串行): EntityAgent (使用 Phase 1 的画风)
    3. Phase 3 (聚合): 汇总结果并格式化输出
    
    输出目录结构:
        {output_dir}/
        └── {uuid}/                      # 每个分析任务的 UUID 目录
            ├── characters.json          # 角色数据
            ├── scenes.json              # 场景数据
            ├── analysis.json            # 解析后的结构化分析结果
            ├── full_result.json         # 完整聚合结果（含原始数据）
            ├── report.md                # Markdown 格式报告
            └── .checkpoint.json         # 检查点文件（用于中断恢复）
    
    使用示例:
        # 从文件分析
        orchestrator = NovelAnalyzerOrchestrator()
        result = orchestrator.analyze_file("novel.md")
        
        # 从文本分析
        result = orchestrator.analyze_content(novel_text)
        
        # 获取格式化输出
        print(result["formatted_output"])
        
        # 获取任务 UUID 和输出目录
        print(result["task_id"])          # UUID
        print(result["task_output_dir"])  # 完整路径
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
        on_phase_start: Optional[Callable[[str, str], None]] = None,
        on_phase_complete: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        # 检查点相关参数
        enable_checkpoint: bool = True,
        auto_resume: bool = True,
        checkpoint_dir: Optional[str] = None,
        # 数据库直接写入参数
        enable_db_write: bool = True,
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
            on_phase_start: 阶段开始回调函数 (phase: str, message: str) -> None，用于通知前端阶段开始
            on_phase_complete: 阶段完成回调函数 (phase: str, result: dict) -> None，用于推送阶段结果
            enable_checkpoint: 是否启用检查点存储（默认 True）
            auto_resume: 是否自动恢复未完成的任务（默认 True）
            checkpoint_dir: 检查点存储目录（可选，默认 {output_dir}/.checkpoints）
            enable_db_write: 是否启用数据库直接写入（默认 True，分析结果直接写入 SQLite）
        """
        self.verbose = verbose
        self.output_dir = output_dir or "./output/novel_analysis"
        self.auto_save = auto_save
        self.streaming = streaming
        self.on_token = on_token
        self.enable_storyboard = enable_storyboard
        self.on_progress = on_progress
        self.on_log = on_log
        self.on_phase_start = on_phase_start
        self.on_phase_complete = on_phase_complete
        
        # 检查点配置
        self.enable_checkpoint = enable_checkpoint
        self.auto_resume = auto_resume
        self._checkpoint_manager: Optional[CheckpointManager] = None
        self._current_execution_id: Optional[str] = None
        
        # 数据库直接写入配置
        self.enable_db_write = enable_db_write
        self._db_writer: Optional[AnalysisDBWriter] = None
        self._db_analysis_id: Optional[int] = None  # 数据库记录 ID
        
        # 当前任务的输出目录（UUID 目录）
        self._task_output_dir: Optional[str] = None
        
        # 初始化检查点管理器（使用基础 output_dir 作为索引目录）
        if enable_checkpoint:
            checkpoint_path = checkpoint_dir or f"{self.output_dir}/.checkpoints"
            self._checkpoint_manager = CheckpointManager(checkpoint_path)
        
        # 初始化数据库写入器
        if enable_db_write:
            self._db_writer = AnalysisDBWriter()
        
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
    
    def _emit_phase_start(self, phase: str, message: str):
        """
        发送阶段开始通知
        
        Args:
            phase: 阶段名称 (phase1, phase2, phase3, phase4)
            message: 阶段描述信息
        """
        if self.on_phase_start:
            self.on_phase_start(phase, message)
    
    def _emit_phase_result(self, phase: str, result: Dict[str, Any]):
        """
        发送阶段完成结果
        
        Args:
            phase: 阶段名称 (style, synopsis, entities, storyboard)
            result: 阶段结果数据
        """
        if self.on_phase_complete:
            self.on_phase_complete(phase, result)
    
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
        分析小说内容（支持中断恢复）
        
        Args:
            content: 小说文本内容
            
        Returns:
            分析结果
        """
        self._log("\n" + "=" * 60)
        self._log("📚 小说分析编排 Agent 启动")
        self._log("=" * 60)
        
        # ========== 检查点恢复逻辑 ==========
        if self.enable_checkpoint and self.auto_resume and self._checkpoint_manager:
            content_hash = self._checkpoint_manager._compute_content_hash(content)
            existing_checkpoint = self._checkpoint_manager.find_incomplete_by_source(
                self.state.source_file, content_hash
            )
            
            if existing_checkpoint:
                self._log(f"\n🔄 发现未完成的执行记录")
                self._log(f"   执行ID: {existing_checkpoint.execution_id[:8]}...")
                self._log(f"   中断阶段: {existing_checkpoint.current_phase}")
                self._log(f"   已完成: {existing_checkpoint.completed_phases}")
                return self._resume_from_checkpoint(existing_checkpoint, content)
        
        # ========== 正常执行逻辑 ==========
        # 重置状态
        self.state.reset()
        self.messages = []
        
        # 加载内容
        self.state.content = content
        self.state.content_length = len(content)
        self._log(f"\n📖 加载内容: {len(content)} 字符")
        
        # 创建任务 UUID 和输出目录
        self._current_execution_id = str(uuid.uuid4())
        self._task_output_dir = str(Path(self.output_dir) / self._current_execution_id)
        Path(self._task_output_dir).mkdir(parents=True, exist_ok=True)
        self._log(f"📁 任务ID: {self._current_execution_id}")
        self._log(f"📂 输出目录: {self._task_output_dir}")
        
        # 创建新的检查点（保存在任务目录内）
        if self.enable_checkpoint and self._checkpoint_manager:
            self._checkpoint_manager.create_checkpoint(
                self._current_execution_id,
                self.state.source_file,
                content,
                task_output_dir=self._task_output_dir,
            )
            self._log(f"💾 创建检查点")
        
        # 创建数据库分析记录
        if self.enable_db_write and self._db_writer:
            try:
                self._db_analysis_id = self._db_writer.create_analysis(
                    analysis_id=self._current_execution_id,
                    source_file=self.state.source_file,
                    content=content,
                )
                self._log(f"💾 创建数据库记录: {self._db_analysis_id}")
            except Exception as e:
                self._log(f"⚠️ 创建数据库记录失败: {str(e)}")
                self._db_analysis_id = None
        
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
            self._emit_phase_start("phase1", "开始分析风格和梗概")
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
            
            # 推送 Phase 1 结果到前端
            self._log("📤 准备推送 Phase 1 结果...")
            if self.state.synopsis:
                self._log(f"   📤 推送 synopsis: {self.state.synopsis.title}")
                self._emit_phase_result("synopsis", {
                    "title": self.state.synopsis.title,
                    "genre": self.state.synopsis.genre,
                    "summary": self.state.synopsis.summary,
                    "core_conflict": self.state.synopsis.core_conflict,
                    "themes": self.state.synopsis.themes,
                })
            else:
                self._log("   ⚠️ synopsis 为空，跳过推送")
                
            if self.state.art_style:
                self._log(f"   📤 推送 style: {self.state.art_style.base_style}")
                # 从原始结果中获取 matched_style_image
                style_prompt = {}
                if style_result and style_result.get('success'):
                    style_prompt = style_result.get('style_prompt', {}) or style_result.get('result', {})
                
                self._emit_phase_result("style", {
                    "base_style": self.state.art_style.base_style,
                    "style_keywords": self.state.art_style.style_keywords,
                    "detailed_prompt": self.state.art_style.detailed_prompt,
                    "mood": self.state.art_style.mood,
                    "genre": self.state.art_style.genre,
                    # 包含风格参考图
                    "matched_style_image": style_prompt.get('matched_style_image', ''),
                    "matched_style_name": style_prompt.get('matched_style_name', ''),
                    "matched_style_description": style_prompt.get('matched_style_description', ''),
                })
            else:
                self._log("   ⚠️ art_style 为空，跳过推送")
            
            # 保存 Phase 1 检查点（包含故事标题和概要）
            self._save_checkpoint_for_phase("phase1", {
                "phase1_highlight": highlight_result,
                "phase1_style": style_result,
            }, next_phase=AnalysisPhase.PHASE2_ENTITY.value)
            
            # 保存故事标题和概要到检查点（用于项目列表展示）
            self._save_story_info_to_checkpoint()
            
            # 写入 Phase 1 结果到数据库
            self._write_phase1_to_db()
            
            # ============================================================
            # Phase 2: 串行执行 EntityAgent
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE2_ENTITY
            self._log("\n" + "-" * 40)
            self._log("🔍 Phase 2: 实体提取")
            self._log("-" * 40)
            self._emit_phase_start("phase2", "开始提取角色和场景")
            self._emit_progress("phase2", "开始实体提取", 35)
            
            # 使用 Phase 1 分析出的画风（完整的风格描述）
            default_style = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
            style = self.state.derived_style or default_style
            self._log(f"   使用画风: {style[:50]}..." if len(style) > 50 else f"   使用画风: {style}")
            
            entity_result = self._run_entity_agent(style=style)
            self.state.entity_result = entity_result
            self._parse_entity_result(entity_result)
            
            self.state.phase_status["phase2"] = "completed"
            self._log("✅ Phase 2 完成")
            self._emit_progress("phase2", "实体提取完成", 60)
            
            # 推送 Phase 2 结果到前端
            self._log("📤 准备推送 Phase 2 结果...")
            if self.state.entities:
                self._log(f"   📤 推送 entities: {self.state.entities.character_count} 角色, {self.state.entities.scene_count} 场景")
                characters_data = []
                for char in self.state.entities.characters:
                    if hasattr(char, 'to_dict'):
                        characters_data.append(char.to_dict())
                    elif isinstance(char, dict) and 'elementCtx' in char:
                        characters_data.append(char)
                    elif isinstance(char, dict):
                        characters_data.append(char)
                    else:
                        characters_data.append({"data": str(char)})
                
                scenes_data = []
                for scene in self.state.entities.scenes:
                    if hasattr(scene, 'to_dict'):
                        scenes_data.append(scene.to_dict())
                    elif isinstance(scene, dict) and 'elementCtx' in scene:
                        scenes_data.append(scene)
                    elif isinstance(scene, dict):
                        scenes_data.append(scene)
                    else:
                        scenes_data.append({"data": str(scene)})
                
                self._emit_phase_result("entities", {
                    "characters": characters_data,
                    "scenes": scenes_data,
                    "character_count": self.state.entities.character_count,
                    "scene_count": self.state.entities.scene_count,
                })
            else:
                self._log("   ⚠️ entities 为空，跳过推送")
            
            # 保存 Phase 2 检查点
            self._save_checkpoint_for_phase("phase2", {
                "phase2_entity": entity_result,
            }, next_phase=AnalysisPhase.PHASE3_AGGREGATE.value)
            
            # 写入 Phase 2 结果到数据库
            self._write_phase2_to_db()
            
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
            
            # 保存 Phase 3 检查点
            self._save_checkpoint_for_phase("phase3", {}, 
                next_phase=AnalysisPhase.PHASE4_STORYBOARD.value)
            
            # ============================================================
            # Phase 4: 分镜生成
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE4_STORYBOARD
            self._log("\n" + "-" * 40)
            self._log("🎬 Phase 4: 分镜生成")
            self._log("-" * 40)
            self._emit_phase_start("phase4", "开始生成分镜")
            self._emit_progress("phase4", "开始生成分镜", 75)
            
            storyboard_result = self._run_storyboard_agent()
            self.state.storyboard_result = storyboard_result
            
            if storyboard_result.get("success"):
                final_result["storyboard"] = storyboard_result.get("storyboard")
                self._log("✅ Phase 4 完成")
                self._emit_progress("phase4", "分镜生成完成", 95)
                
                # 推送 Phase 4 结果到前端
                storyboard_data = storyboard_result.get("storyboard")
                if storyboard_data:
                    self._emit_phase_result("storyboard", {
                        "storyboard": storyboard_data,
                    })
            else:
                self._log(f"⚠️ Phase 4 失败: {storyboard_result.get('error', '未知错误')}")
                self._emit_progress("phase4", f"分镜生成失败: {storyboard_result.get('error', '未知错误')}", 95)
            
            self.state.phase_status["phase4"] = "completed"
            
            # 保存 Phase 4 检查点
            self._save_checkpoint_for_phase("phase4", {
                "phase4_storyboard": storyboard_result,
            }, next_phase=AnalysisPhase.COMPLETED.value)
            
            # 写入 Phase 4 结果到数据库
            self._write_phase4_to_db()
            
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
            
            # 标记检查点完成
            self._mark_checkpoint_completed()
            
            # 标记数据库记录完成
            self._mark_db_completed()
            
            return final_result
            
        except Exception as e:
            self.state.current_phase = AnalysisPhase.FAILED
            self.state.errors.append(str(e))
            self._log(f"\n❌ 分析失败: {str(e)}")
            
            # 标记检查点失败
            self._mark_checkpoint_failed(str(e))
            
            # 标记数据库记录失败
            self._mark_db_failed(str(e))
            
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
        self._log("   🌟 正在分析故事梗概...")
        self._log("   📖 提取故事标题、类型和核心冲突...")
        try:
            result = self.highlight_agent.analyze_content(self.state.content)
            if result.get('success'):
                analysis = result.get('analysis', {})
                synopsis = analysis.get('synopsis', {})
                if synopsis.get('title'):
                    self._log(f"   ✓ 识别到故事标题: {synopsis.get('title')}")
                if synopsis.get('genre'):
                    self._log(f"   ✓ 识别到故事类型: {synopsis.get('genre')}")
                highlights = analysis.get('highlights', [])
                self._log(f"   ✓ 提取到 {len(highlights)} 个故事亮点")
            else:
                self._log(f"   ⚠️ 梗概分析未成功: {result.get('error', '未知原因')}")
            return result
        except Exception as e:
            self._log(f"   ❌ 梗概分析失败: {str(e)}")
            self.state.errors.append(f"HighlightAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _run_style_agent(self) -> Dict[str, Any]:
        """执行 StylePromptAgent"""
        self._log("   🎨 正在分析美术风格...")
        self._log("   🔍 识别故事氛围和视觉风格...")
        try:
            result = self.style_agent.process(self.state.content)
            if result.get('success'):
                style_prompt = result.get('style_prompt', {}) or result.get('result', {})
                # 使用完整的风格描述，而非风格名称
                style_desc = style_prompt.get('matched_style_description') or style_prompt.get('base_style', '')
                style_name = style_prompt.get('matched_style_name', '')
                if style_desc:
                    self._log(f"   ✓ 匹配到画风: {style_name}")
                    self._log(f"   ✓ 风格描述: {style_desc[:50]}..." if len(style_desc) > 50 else f"   ✓ 风格描述: {style_desc}")
                matched_image = style_prompt.get('matched_style_image')
                if matched_image:
                    self._log(f"   ✓ 找到风格参考图")
            else:
                self._log(f"   ⚠️ 风格分析未成功: {result.get('error', '未知原因')}")
            return result
        except Exception as e:
            self._log(f"   ❌ StylePromptAgent 失败: {str(e)}")
            self.state.errors.append(f"StylePromptAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _run_entity_agent(self, style: str = None) -> Dict[str, Any]:
        """执行 EntityAgent"""
        default_style = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
        use_style = style or default_style
        style_display = use_style[:30] + "..." if len(use_style) > 30 else use_style
        self._log(f"   👥 正在提取故事主体 (画风: {style_display})...")
        self._log("   🔍 识别故事中的角色和场景...")
        try:
            result = self.entity_agent.extract_from_content(
                self.state.content,
                style=use_style
            )
            
            # 获取 JSON 格式的结果
            if result.get("success"):
                result["characters_json"] = self.entity_agent.get_characters_json()
                result["scenes_json"] = self.entity_agent.get_scenes_json()
                
                char_count = len(result.get("characters_json", {}).get("data", []))
                scene_count = len(result.get("scenes_json", {}).get("data", []))
                self._log(f"   ✓ 提取到 {char_count} 个角色")
                self._log(f"   ✓ 提取到 {scene_count} 个场景")
            else:
                self._log(f"   ⚠️ 实体提取未成功: {result.get('error', '未知原因')}")
            
            return result
        except Exception as e:
            self._log(f"   ❌ 实体提取失败: {str(e)}")
            self.state.errors.append(f"EntityAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _run_storyboard_agent(self) -> Dict[str, Any]:
        """执行 StoryboardGeneratorAgent"""
        self._log("   🎬 正在生成分镜剧本...")
        self._log("   📝 根据故事亮点规划镜头...")
        try:
            result = self.storyboard_agent.generate_from_analysis(
                content=self.state.content,
                synopsis=self.state.synopsis.to_dict() if self.state.synopsis else None,
                art_style=self.state.art_style.to_dict() if self.state.art_style else None,
                entities=self.state.entities.to_dict() if self.state.entities else None,
                highlights=[h.to_dict() for h in self.state.highlights],
            )
            if result.get('success'):
                storyboard = result.get('storyboard', {})
                scenes = storyboard.get('storyboard', {}).get('scenes', [])
                self._log(f"   ✓ 生成了 {len(scenes)} 个场景的分镜")
                total_shots = sum(len(s.get('shots', [])) for s in scenes)
                self._log(f"   ✓ 共计 {total_shots} 个镜头")
            else:
                self._log(f"   ⚠️ 分镜生成未成功: {result.get('error', '未知原因')}")
            return result
        except Exception as e:
            self._log(f"   ❌ 分镜生成失败: {str(e)}")
            self.state.errors.append(f"StoryboardGeneratorAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # 检查点管理
    # ========================================================================
    
    def _save_checkpoint_for_phase(
        self,
        phase: str,
        result: Dict[str, Any],
        next_phase: Optional[str] = None,
    ):
        """
        保存某个阶段的检查点
        
        Args:
            phase: 阶段名称
            result: 阶段结果
            next_phase: 下一阶段
        """
        if not self.enable_checkpoint or not self._checkpoint_manager:
            return
        
        if not self._current_execution_id:
            return
        
        try:
            self._checkpoint_manager.save_phase_result(
                self._current_execution_id,
                phase,
                result,
                next_phase=next_phase,
            )
            self._log(f"   💾 检查点已保存: {phase}")
        except Exception as e:
            self._log(f"   ⚠️ 检查点保存失败: {str(e)}")
    
    def _save_story_info_to_checkpoint(self):
        """
        保存故事标题和概要到检查点
        
        在 Phase 1 完成后调用，从 HighlightAgent 的结果中提取故事标题和概要，
        用于在项目列表中展示。
        """
        if not self.enable_checkpoint or not self._checkpoint_manager:
            return
        
        if not self._current_execution_id:
            return
        
        # 从 synopsis 中获取故事标题和概要
        story_title = None
        story_summary = None
        
        if self.state.synopsis:
            story_title = self.state.synopsis.title
            story_summary = self.state.synopsis.summary
        
        if story_title or story_summary:
            try:
                self._checkpoint_manager.update_story_info(
                    self._current_execution_id,
                    story_title=story_title,
                    story_summary=story_summary,
                )
                self._log(f"   📝 故事信息已保存: {story_title}")
            except Exception as e:
                self._log(f"   ⚠️ 故事信息保存失败: {str(e)}")
    
    def _mark_checkpoint_completed(self):
        """标记检查点完成"""
        if not self.enable_checkpoint or not self._checkpoint_manager:
            return
        
        if not self._current_execution_id:
            return
        
        try:
            self._checkpoint_manager.mark_completed(self._current_execution_id)
            self._log(f"💾 执行记录已标记完成: {self._current_execution_id[:8]}...")
        except Exception as e:
            self._log(f"⚠️ 标记完成失败: {str(e)}")
    
    def _mark_checkpoint_failed(self, error_message: str):
        """标记检查点失败"""
        if not self.enable_checkpoint or not self._checkpoint_manager:
            return
        
        if not self._current_execution_id:
            return
        
        try:
            self._checkpoint_manager.mark_failed(self._current_execution_id, error_message)
            self._log(f"💾 执行记录已标记失败: {self._current_execution_id[:8]}...")
        except Exception as e:
            self._log(f"⚠️ 标记失败失败: {str(e)}")
    
    # ========================================================================
    # 数据库直接写入方法
    # ========================================================================
    
    def _write_phase1_to_db(self):
        """写入 Phase 1 结果到数据库"""
        if not self.enable_db_write or not self._db_writer or not self._db_analysis_id:
            return
        
        try:
            # 准备 synopsis 数据
            synopsis_data = None
            if self.state.synopsis:
                synopsis_data = self.state.synopsis.to_dict()
            
            # 准备 style 数据
            style_data = None
            if self.state.art_style:
                style_data = self.state.art_style.to_dict()
                # 从原始结果中获取更多字段
                if self.state.style_result and self.state.style_result.get('success'):
                    style_prompt = self.state.style_result.get('style_prompt', {}) or self.state.style_result.get('result', {})
                    style_data['matched_style_image'] = style_prompt.get('matched_style_image', '')
                    style_data['matched_style_name'] = style_prompt.get('matched_style_name', '')
                    style_data['matched_style_description'] = style_prompt.get('matched_style_description', '')
            
            # 准备 highlights 数据
            highlights = [h.to_dict() for h in self.state.highlights] if self.state.highlights else []
            
            self._db_writer.write_phase1_results(
                db_id=self._db_analysis_id,
                synopsis_data=synopsis_data,
                style_data=style_data,
                highlights=highlights,
            )
            self._log(f"   💾 Phase 1 结果已写入数据库")
            
        except Exception as e:
            self._log(f"   ⚠️ Phase 1 写入数据库失败: {str(e)}")
    
    def _write_phase2_to_db(self):
        """写入 Phase 2 结果到数据库"""
        if not self.enable_db_write or not self._db_writer or not self._db_analysis_id:
            return
        
        try:
            # 准备 characters 数据
            characters = []
            if self.state.entities and self.state.entities.characters:
                characters = self.state.entities.characters
            
            # 准备 scenes 数据
            scenes = []
            if self.state.entities and self.state.entities.scenes:
                scenes = self.state.entities.scenes
            
            self._db_writer.write_phase2_results(
                db_id=self._db_analysis_id,
                characters=characters,
                scenes=scenes,
            )
            self._log(f"   💾 Phase 2 结果已写入数据库")
            
        except Exception as e:
            self._log(f"   ⚠️ Phase 2 写入数据库失败: {str(e)}")
    
    def _write_phase4_to_db(self):
        """写入 Phase 4 分镜结果到数据库"""
        if not self.enable_db_write or not self._db_writer or not self._db_analysis_id:
            return
        
        try:
            # 准备 storyboard 数据
            storyboard_data = None
            if self.state.storyboard_result and self.state.storyboard_result.get('success'):
                storyboard_data = self.state.storyboard_result.get('storyboard')
            
            if storyboard_data:
                self._db_writer.write_phase4_results(
                    db_id=self._db_analysis_id,
                    storyboard_data=storyboard_data,
                )
                self._log(f"   💾 Phase 4 结果已写入数据库")
            
        except Exception as e:
            self._log(f"   ⚠️ Phase 4 写入数据库失败: {str(e)}")
    
    def _mark_db_completed(self):
        """标记数据库记录完成"""
        if not self.enable_db_write or not self._db_writer or not self._db_analysis_id:
            return
        
        try:
            self._db_writer.mark_completed(self._db_analysis_id)
            self._log(f"💾 数据库记录已标记完成: {self._db_analysis_id}")
        except Exception as e:
            self._log(f"⚠️ 数据库标记完成失败: {str(e)}")
    
    def _mark_db_failed(self, error_message: str):
        """标记数据库记录失败"""
        if not self.enable_db_write or not self._db_writer or not self._db_analysis_id:
            return
        
        try:
            self._db_writer.mark_failed(self._db_analysis_id, error_message)
            self._log(f"💾 数据库记录已标记失败: {self._db_analysis_id}")
        except Exception as e:
            self._log(f"⚠️ 数据库标记失败失败: {str(e)}")
    
    def get_db_analysis_id(self) -> Optional[int]:
        """获取当前分析的数据库记录 ID"""
        return self._db_analysis_id
    
    def get_db_summary(self) -> Optional[Dict[str, Any]]:
        """获取当前分析的数据库摘要"""
        if not self._db_writer or not self._db_analysis_id:
            return None
        return self._db_writer.get_analysis_summary(self._db_analysis_id)
    
    def _resume_from_checkpoint(
        self,
        checkpoint: ExecutionCheckpoint,
        content: str,
    ) -> Dict[str, Any]:
        """
        从检查点恢复执行
        
        Args:
            checkpoint: 检查点对象
            content: 小说内容
            
        Returns:
            分析结果
        """
        self._log("\n" + "-" * 40)
        self._log("🔄 从检查点恢复执行")
        self._log("-" * 40)
        
        # 设置当前执行ID和任务输出目录
        self._current_execution_id = checkpoint.execution_id
        self._task_output_dir = checkpoint.task_output_dir or str(
            Path(self.output_dir) / checkpoint.execution_id
        )
        # 确保输出目录存在
        Path(self._task_output_dir).mkdir(parents=True, exist_ok=True)
        self._log(f"📁 任务ID: {self._current_execution_id}")
        self._log(f"📂 输出目录: {self._task_output_dir}")
        
        # 重置状态
        self.state.reset()
        self.messages = []
        
        # 恢复基本信息
        self.state.content = content
        self.state.content_length = len(content)
        self.state.source_file = checkpoint.source_file
        
        # 恢复各阶段结果
        phase_results = checkpoint.phase_results
        completed_phases = checkpoint.completed_phases
        
        if "phase1" in completed_phases:
            self._log("   📂 恢复 Phase 1 结果...")
            self.state.highlight_result = phase_results.get("phase1_highlight")
            self.state.style_result = phase_results.get("phase1_style")
            if self.state.highlight_result:
                self._parse_highlight_result(self.state.highlight_result)
            if self.state.style_result:
                self._parse_style_result(self.state.style_result)
            self.state.phase_status["phase1"] = "completed"
        
        if "phase2" in completed_phases:
            self._log("   📂 恢复 Phase 2 结果...")
            self.state.entity_result = phase_results.get("phase2_entity")
            if self.state.entity_result:
                self._parse_entity_result(self.state.entity_result)
            self.state.phase_status["phase2"] = "completed"
        
        if "phase3" in completed_phases:
            self._log("   📂 恢复 Phase 3 结果...")
            self.state.phase_status["phase3"] = "completed"
        
        if "phase4" in completed_phases:
            self._log("   📂 恢复 Phase 4 结果...")
            self.state.storyboard_result = phase_results.get("phase4_storyboard")
            self.state.phase_status["phase4"] = "completed"
        
        self._log(f"   ✅ 已恢复阶段: {completed_phases}")
        
        # 确定从哪个阶段继续
        current_phase = checkpoint.current_phase
        self._log(f"   ▶️ 从阶段继续: {current_phase}")
        
        return self._continue_from_phase(current_phase)
    
    def _continue_from_phase(self, phase: str) -> Dict[str, Any]:
        """
        从指定阶段继续执行
        
        Args:
            phase: 阶段名称
            
        Returns:
            分析结果
        """
        try:
            # 根据阶段决定从哪里开始
            if phase in [AnalysisPhase.IDLE.value, AnalysisPhase.LOADING.value, 
                        AnalysisPhase.PHASE1_PARALLEL.value]:
                # 从头开始
                return self._process_direct()
            
            elif phase == AnalysisPhase.PHASE2_ENTITY.value:
                # Phase 1 已完成，从 Phase 2 开始
                return self._process_from_phase2()
            
            elif phase == AnalysisPhase.PHASE3_AGGREGATE.value:
                # Phase 2 已完成，从 Phase 3 开始
                return self._process_from_phase3()
            
            elif phase == AnalysisPhase.PHASE4_STORYBOARD.value:
                # Phase 3 已完成，从 Phase 4 开始
                return self._process_from_phase4()
            
            elif phase == AnalysisPhase.COMPLETED.value:
                # 已完成，直接返回结果
                self._log("   ✅ 任务已完成，直接返回结果")
                return self._aggregate_all_results()
            
            else:
                # 未知阶段，从头开始
                self._log(f"   ⚠️ 未知阶段 {phase}，从头开始")
                return self._process_direct()
                
        except Exception as e:
            self.state.current_phase = AnalysisPhase.FAILED
            self.state.errors.append(str(e))
            self._log(f"\n❌ 恢复执行失败: {str(e)}")
            self._mark_checkpoint_failed(str(e))
            return {
                "success": False,
                "error": str(e),
                "state": self.state.to_dict()
            }
    
    def _process_from_phase2(self) -> Dict[str, Any]:
        """从 Phase 2 开始执行"""
        try:
            # Phase 2: EntityAgent
            self.state.current_phase = AnalysisPhase.PHASE2_ENTITY
            self._log("\n" + "-" * 40)
            self._log("🔍 Phase 2: 实体提取 (恢复)")
            self._log("-" * 40)
            self._emit_progress("phase2", "开始实体提取", 35)
            
            # 使用完整的风格描述
            default_style = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
            style = self.state.derived_style or default_style
            self._log(f"   使用画风: {style[:50]}..." if len(style) > 50 else f"   使用画风: {style}")
            
            entity_result = self._run_entity_agent(style=style)
            self.state.entity_result = entity_result
            self._parse_entity_result(entity_result)
            
            self.state.phase_status["phase2"] = "completed"
            self._log("✅ Phase 2 完成")
            self._emit_progress("phase2", "实体提取完成", 60)
            
            # 推送 Phase 2 结果到前端
            self._log("📤 准备推送 Phase 2 结果 (恢复流程)...")
            if self.state.entities:
                self._log(f"   📤 推送 entities: {self.state.entities.character_count} 角色, {self.state.entities.scene_count} 场景")
                characters_data = []
                for char in self.state.entities.characters:
                    if hasattr(char, 'to_dict'):
                        characters_data.append(char.to_dict())
                    elif isinstance(char, dict) and 'elementCtx' in char:
                        characters_data.append(char)
                    elif isinstance(char, dict):
                        characters_data.append(char)
                    else:
                        characters_data.append({"data": str(char)})
                
                scenes_data = []
                for scene in self.state.entities.scenes:
                    if hasattr(scene, 'to_dict'):
                        scenes_data.append(scene.to_dict())
                    elif isinstance(scene, dict) and 'elementCtx' in scene:
                        scenes_data.append(scene)
                    elif isinstance(scene, dict):
                        scenes_data.append(scene)
                    else:
                        scenes_data.append({"data": str(scene)})
                
                self._emit_phase_result("entities", {
                    "characters": characters_data,
                    "scenes": scenes_data,
                    "character_count": self.state.entities.character_count,
                    "scene_count": self.state.entities.scene_count,
                })
            else:
                self._log("   ⚠️ entities 为空，跳过推送")
            
            self._save_checkpoint_for_phase("phase2", {
                "phase2_entity": entity_result,
            }, next_phase=AnalysisPhase.PHASE3_AGGREGATE.value)
            
            # 继续执行 Phase 3
            return self._process_from_phase3()
            
        except Exception as e:
            self.state.current_phase = AnalysisPhase.FAILED
            self.state.errors.append(str(e))
            self._log(f"\n❌ Phase 2 失败: {str(e)}")
            self._mark_checkpoint_failed(str(e))
            return {"success": False, "error": str(e), "state": self.state.to_dict()}
    
    def _process_from_phase3(self) -> Dict[str, Any]:
        """从 Phase 3 开始执行"""
        try:
            # Phase 3: 聚合
            self.state.current_phase = AnalysisPhase.PHASE3_AGGREGATE
            self._log("\n" + "-" * 40)
            self._log("📦 Phase 3: 结果聚合 (恢复)")
            self._log("-" * 40)
            self._emit_progress("phase3", "聚合分析结果", 65)
            
            final_result = self._aggregate_all_results()
            
            self.state.phase_status["phase3"] = "completed"
            self._log("✅ Phase 3 完成")
            self._emit_progress("phase3", "结果聚合完成", 70)
            
            self._save_checkpoint_for_phase("phase3", {},
                next_phase=AnalysisPhase.PHASE4_STORYBOARD.value)
            
            # 继续执行 Phase 4
            return self._process_from_phase4_with_result(final_result)
            
        except Exception as e:
            self.state.current_phase = AnalysisPhase.FAILED
            self.state.errors.append(str(e))
            self._log(f"\n❌ Phase 3 失败: {str(e)}")
            self._mark_checkpoint_failed(str(e))
            return {"success": False, "error": str(e), "state": self.state.to_dict()}
    
    def _process_from_phase4(self) -> Dict[str, Any]:
        """从 Phase 4 开始执行"""
        # 先聚合之前的结果
        final_result = self._aggregate_all_results()
        return self._process_from_phase4_with_result(final_result)
    
    def _process_from_phase4_with_result(self, final_result: Dict[str, Any]) -> Dict[str, Any]:
        """从 Phase 4 开始执行（带已有结果）"""
        try:
            # Phase 4: 分镜生成
            self.state.current_phase = AnalysisPhase.PHASE4_STORYBOARD
            self._log("\n" + "-" * 40)
            self._log("🎬 Phase 4: 分镜生成 (恢复)")
            self._log("-" * 40)
            self._emit_phase_start("phase4", "开始生成分镜")
            self._emit_progress("phase4", "开始生成分镜", 75)
            
            storyboard_result = self._run_storyboard_agent()
            self.state.storyboard_result = storyboard_result
            
            if storyboard_result.get("success"):
                final_result["storyboard"] = storyboard_result.get("storyboard")
                self._log("✅ Phase 4 完成")
                self._emit_progress("phase4", "分镜生成完成", 95)
                
                # 推送 Phase 4 结果到前端
                storyboard_data = storyboard_result.get("storyboard")
                if storyboard_data:
                    self._emit_phase_result("storyboard", {
                        "storyboard": storyboard_data,
                    })
            else:
                self._log(f"⚠️ Phase 4 失败: {storyboard_result.get('error', '未知错误')}")
                self._emit_progress("phase4", f"分镜生成失败", 95)
            
            self.state.phase_status["phase4"] = "completed"
            
            self._save_checkpoint_for_phase("phase4", {
                "phase4_storyboard": storyboard_result,
            }, next_phase=AnalysisPhase.COMPLETED.value)
            
            self.state.current_phase = AnalysisPhase.COMPLETED
            
            # 保存结果
            if self.auto_save:
                self._emit_progress("save", "保存结果", 98)
                save_result = self._save_json_results()
                final_result["saved_files"] = save_result.get("files", {})
            
            self._log("\n" + "=" * 60)
            self._log("✅ 分析完成!")
            self._log("=" * 60)
            self._emit_progress("completed", "分析完成", 100)
            
            self._mark_checkpoint_completed()
            
            return final_result
            
        except Exception as e:
            self.state.current_phase = AnalysisPhase.FAILED
            self.state.errors.append(str(e))
            self._log(f"\n❌ Phase 4 失败: {str(e)}")
            self._mark_checkpoint_failed(str(e))
            return {"success": False, "error": str(e), "state": self.state.to_dict()}
    
    # ========================================================================
    # 检查点管理接口
    # ========================================================================
    
    def list_incomplete_tasks(self) -> List[Dict[str, Any]]:
        """
        列出所有未完成的分析任务
        
        Returns:
            未完成任务列表
        """
        if not self._checkpoint_manager:
            return []
        
        checkpoints = self._checkpoint_manager.list_incomplete_checkpoints()
        return [cp.get_summary() for cp in checkpoints]
    
    def list_all_tasks(self) -> List[Dict[str, Any]]:
        """
        列出所有分析任务（包括已完成的）
        
        Returns:
            任务列表
        """
        if not self._checkpoint_manager:
            return []
        
        checkpoints = self._checkpoint_manager.list_all_checkpoints()
        return [cp.get_summary() for cp in checkpoints]
    
    def resume_task(self, execution_id: str, content: Optional[str] = None) -> Dict[str, Any]:
        """
        恢复指定的未完成任务
        
        Args:
            execution_id: 执行 ID
            content: 小说内容（如果不提供，需要从 source_file 读取）
            
        Returns:
            分析结果
        """
        if not self._checkpoint_manager:
            return {"success": False, "error": "检查点功能未启用"}
        
        checkpoint = self._checkpoint_manager.load_checkpoint(execution_id)
        if not checkpoint:
            return {"success": False, "error": f"检查点不存在: {execution_id}"}
        
        if checkpoint.is_completed:
            return {"success": False, "error": "该任务已完成"}
        
        # 获取内容
        if content is None:
            if checkpoint.source_file:
                try:
                    content = Path(checkpoint.source_file).read_text(encoding="utf-8")
                except Exception as e:
                    return {"success": False, "error": f"无法读取源文件: {str(e)}"}
            else:
                return {"success": False, "error": "需要提供 content 参数"}
        
        # 验证内容一致性
        content_hash = self._checkpoint_manager._compute_content_hash(content)
        if content_hash != checkpoint.content_hash:
            return {
                "success": False,
                "error": "内容已变更，无法恢复（内容 hash 不匹配）"
            }
        
        self.state.source_file = checkpoint.source_file
        return self._resume_from_checkpoint(checkpoint, content)
    
    def delete_task(self, execution_id: str) -> bool:
        """
        删除指定的任务记录
        
        Args:
            execution_id: 执行 ID
            
        Returns:
            是否成功删除
        """
        if not self._checkpoint_manager:
            return False
        
        return self._checkpoint_manager.delete_checkpoint(execution_id)
    
    def cleanup_completed_tasks(self, older_than_days: int = 7) -> int:
        """
        清理指定天数前已完成的任务记录
        
        Args:
            older_than_days: 清理多少天前的记录
            
        Returns:
            清理的记录数量
        """
        if not self._checkpoint_manager:
            return 0
        
        return self._checkpoint_manager.cleanup_completed(older_than_days)
    
    def get_checkpoint_dir(self) -> Optional[str]:
        """获取检查点存储目录"""
        if self._checkpoint_manager:
            return self._checkpoint_manager.get_checkpoint_dir()
        return None
    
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
        
        # 获取风格库匹配的完整描述（description）
        matched_style_description = (
            style_prompt.get("matched_style_description") or
            full_result.get("matched_style_description") or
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
        # 优先使用风格库的完整描述（description），其次使用 detailed_prompt
        # 默认使用写实风格的完整描述
        default_style = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
        self.state.derived_style = matched_style_description or detailed_prompt or default_style
        
        self._log(f"   🎨 画风: {self.state.art_style.base_style}")
        self._log(f"   📝 风格描述: {self.state.derived_style[:50]}..." if len(self.state.derived_style) > 50 else f"   📝 风格描述: {self.state.derived_style}")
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
        
        # 添加任务标识信息
        result_dict = result.to_dict()
        result_dict["task_id"] = self._current_execution_id
        result_dict["task_output_dir"] = self._task_output_dir
        
        return result_dict
    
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
        
        文件保存到当前任务的 UUID 目录下。
        
        Returns:
            保存结果，包含保存的文件路径
        """
        import json
        
        # 使用任务 UUID 目录，如果没有则使用默认 output_dir
        output_path = Path(self._task_output_dir or self.output_dir)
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
        
        # 使用传入的 style 或已分析的 style（使用完整的风格描述）
        default_style = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
        use_style = style or self.state.derived_style or default_style
        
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
    # 检查点相关参数
    enable_checkpoint: bool = True,
    auto_resume: bool = True,
    checkpoint_dir: str = None,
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
        enable_checkpoint: 是否启用检查点存储（默认 True）
        auto_resume: 是否自动恢复未完成的任务（默认 True）
        checkpoint_dir: 检查点存储目录（可选）
        
    Returns:
        分析结果
        
    使用示例:
        # 从文件分析（自动保存到默认目录，包含分镜，启用检查点）
        result = analyze_novel(file_path="novel.md")
        
        # 指定输出目录
        result = analyze_novel(file_path="novel.md", output_dir="./my_output")
        
        # 禁用自动保存
        result = analyze_novel(content=novel_text, auto_save=False)
        
        # 禁用分镜生成
        result = analyze_novel(file_path="novel.md", enable_storyboard=False)
        
        # 禁用检查点功能
        result = analyze_novel(file_path="novel.md", enable_checkpoint=False)
        
        # 禁用自动恢复（每次都从头开始）
        result = analyze_novel(file_path="novel.md", auto_resume=False)
        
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
        enable_checkpoint=enable_checkpoint,
        auto_resume=auto_resume,
        checkpoint_dir=checkpoint_dir,
    )
    
    if file_path:
        return orchestrator.analyze_file(file_path)
    elif content:
        return orchestrator.analyze_content(content)
    else:
        return {"success": False, "error": "请提供 content 或 file_path"}

