"""
🤖 NovelAnalyzerOrchestrator - 小说分析编排 Agent (重构版)

协调多个子 Agent 完成小说综合分析:
- ScreenplayAgent: 剧本改编
- ProjectSummaryAgent: 项目概要分析
- StylePromptAgent: 风格提取
- EntityExtractorAgent: 实体提取
- SceneExtractorAgent: 场景提取
- ShotExtractorAgent: 分镜头提取

输入: 项目ID
输出:
- 剧本（Markdown 格式）
- 故事梗概和元数据（风格、类型、时代等）
- 实体列表（角色 + 道具）
- 场景列表（带多角度镜头）
- 分镜头列表

支持流式输出。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from pathlib import Path
from typing import Any, AsyncGenerator, Callable, Dict, Generator, List, Optional

from langsmith import traceable

from core.config import LLMConfig, get_llm_config

from .models import (
    AnalysisPhase,
    OrchestratorState,
    NovelAnalysisResult,
    ScreenplayResult,
    SummaryResult,
    EntityResult,
    SceneShotResult,
    StyleResult,
)

# SSE 广播函数（延迟导入，避免循环依赖）
def _get_broadcast_sync():
    """获取 SSE 广播同步函数（延迟导入）"""
    try:
        from backend.services.notification_service import broadcast_sync
        return broadcast_sync
    except ImportError:
        return None

def _get_sse_events():
    """获取 SSE 事件类型常量（延迟导入）"""
    try:
        from backend.services.message_registry import SSEEvents
        return SSEEvents
    except ImportError:
        return None


class NovelAnalyzerOrchestrator:
    """
    小说分析编排 Agent (重构版)
    
    协调多个子 Agent 完成小说综合分析。
    
    工作流程:
    0. Phase 0: ScreenplayAgent - 将小说改编为剧本（第一步，为后续分析提供结构化文本）
    1. Phase 1: ProjectSummaryAgent - 提取项目概要（名称、描述、类型、风格等）
    2. Phase 2: StylePromptAgent - 提取美术风格锚点
    3. Phase 3: EntityExtractorAgent - 提取实体（角色、道具）
    4. Phase 4: SceneExtractorAgent - 提取场景（从剧本提取场景，生成多角度镜头）
    5. Phase 5: ShotExtractorAgent - 提取分镜头（从场景生成分镜序列）
    6. Phase 6: 聚合结果并格式化输出
    
    使用示例:
        # 基本使用
        orchestrator = NovelAnalyzerOrchestrator()
        result = orchestrator.run(project_id="xxx-xxx-xxx")
        
        # 流式输出
        orchestrator = NovelAnalyzerOrchestrator(
            streaming=True,
            on_progress=lambda phase, msg, prog: print(f"[{phase}] {prog}% - {msg}"),
            on_log=lambda msg: print(f"LOG: {msg}"),
        )
        result = orchestrator.run(project_id="xxx-xxx-xxx")
        
        # 异步流式输出
        async for event in orchestrator.run_stream(project_id="xxx-xxx-xxx"):
            print(event)
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
        on_screenplay_token: Optional[Callable[[str], None]] = None,
        on_progress: Optional[Callable[[str, str, int], None]] = None,
        on_log: Optional[Callable[[str], None]] = None,
        on_phase_start: Optional[Callable[[str, str], None]] = None,
        on_phase_complete: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        # 数据库相关
        save_to_db: bool = True,
    ):
        """
        初始化编排器
        
        Args:
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            verbose: 是否输出详细日志
            streaming: 是否启用流式输出
            on_token: 流式输出时的通用 token 回调函数
            on_screenplay_token: 剧本改编时的 token 回调函数（用于流式显示剧本生成过程）
            on_progress: 进度回调函数 (phase: str, message: str, progress: int) -> None
            on_log: 日志回调函数 (message: str) -> None
            on_phase_start: 阶段开始回调函数 (phase: str, message: str) -> None
            on_phase_complete: 阶段完成回调函数 (phase: str, result: dict) -> None
            save_to_db: 是否保存到数据库（默认 True）
        """
        self.verbose = verbose
        self.streaming = streaming
        self.on_token = on_token
        self.on_screenplay_token = on_screenplay_token
        self.on_progress = on_progress
        self.on_log = on_log
        self.on_phase_start = on_phase_start
        self.on_phase_complete = on_phase_complete
        self.save_to_db = save_to_db
        
        # 创建 LLM 配置
        if llm_config:
            if model:
                llm_config.model = model
            if streaming:
                llm_config.streaming = True
            self._llm_config = llm_config
        elif model:
            config = get_llm_config()
            config.model = model
            if streaming:
                config.streaming = True
            self._llm_config = config
        else:
            config = get_llm_config()
            if streaming:
                config.streaming = True
            self._llm_config = config
        
        # 子 Agents (延迟初始化)
        # 注意: SceneExtractorAgent 和 ShotExtractorAgent 通过便捷函数调用
        self._screenplay_agent = None
        self._summary_agent = None
        self._entity_agent = None
        
        # 状态
        self.state = OrchestratorState()
        
        # 消息日志
        self.messages: List[str] = []
        
        # 当前项目ID
        self._current_project_id: Optional[str] = None
        
        # 分析开始时间（用于计算总耗时）
        self._start_time: Optional[float] = None
        
        # 阶段名称映射
        self._phase_names = {
            "phase0": "screenplay",
            "phase1": "summary",
            "phase2": "style",
            "phase3": "entities",
            "phase4": "scenes",
            "phase5": "shots",
            "phase6": "aggregate",
        }
    
    def _broadcast_sse(self, event_type: str, payload: Dict[str, Any]):
        """
        发送 SSE 广播消息
        
        Args:
            event_type: 事件类型（如 SSEEvents.ANALYSIS_STARTED）
            payload: 消息内容
        """
        broadcast_sync = _get_broadcast_sync()
        if broadcast_sync:
            try:
                broadcast_sync(
                    event_type=event_type,
                    payload=payload,
                    project_id=self._current_project_id,
                )
            except Exception as e:
                if self.verbose:
                    print(f"[WARN]️ SSE 广播失败: {e}")
    
    def _broadcast_analysis_started(self):
        """广播分析开始事件"""
        SSEEvents = _get_sse_events()
        if SSEEvents:
            self._broadcast_sse(SSEEvents.ANALYSIS_STARTED, {
                "project_id": self._current_project_id,
                "phases": ["screenplay", "summary", "style", "entities", "scenes", "shots"],
            })
    
    def _broadcast_phase_start(self, phase_key: str, message: str):
        """广播阶段开始事件"""
        SSEEvents = _get_sse_events()
        if SSEEvents:
            phase_name = self._phase_names.get(phase_key, phase_key)
            phase_index = list(self._phase_names.keys()).index(phase_key) if phase_key in self._phase_names else -1
            self._broadcast_sse(SSEEvents.ANALYSIS_PHASE_START, {
                "project_id": self._current_project_id,
                "phase": phase_name,
                "phase_index": phase_index,
                "message": message,
            })
    
    def _broadcast_phase_complete(self, phase_key: str, result: Dict[str, Any]):
        """广播阶段完成事件"""
        SSEEvents = _get_sse_events()
        if SSEEvents:
            phase_name = self._phase_names.get(phase_key, phase_key)
            phase_index = list(self._phase_names.keys()).index(phase_key) if phase_key in self._phase_names else -1
            self._broadcast_sse(SSEEvents.ANALYSIS_PHASE_COMPLETE, {
                "project_id": self._current_project_id,
                "phase": phase_name,
                "phase_index": phase_index,
                "result": result,
            })
    
    def _broadcast_progress(self, phase_key: str, message: str, progress: int):
        """广播进度更新事件"""
        SSEEvents = _get_sse_events()
        if SSEEvents:
            phase_name = self._phase_names.get(phase_key, phase_key)
            self._broadcast_sse(SSEEvents.ANALYSIS_PROGRESS, {
                "project_id": self._current_project_id,
                "phase": phase_name,
                "progress": progress,
                "message": message,
            })
    
    def _broadcast_analysis_completed(self, summary: Dict[str, Any]):
        """广播分析完成事件"""
        SSEEvents = _get_sse_events()
        if SSEEvents:
            duration = time.time() - self._start_time if self._start_time else 0
            self._broadcast_sse(SSEEvents.ANALYSIS_COMPLETED, {
                "project_id": self._current_project_id,
                "duration": round(duration, 2),
                "summary": summary,
            })
    
    def _broadcast_analysis_failed(self, error: str, phase: Optional[str] = None):
        """广播分析失败事件"""
        SSEEvents = _get_sse_events()
        if SSEEvents:
            self._broadcast_sse(SSEEvents.ANALYSIS_FAILED, {
                "project_id": self._current_project_id,
                "error": error,
                "phase": phase,
            })
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
        self.state.messages.append(message)
        if self.on_log:
            self.on_log(message)
    
    def _emit_progress(self, phase: str, message: str, progress: int):
        """发送进度事件"""
        if self.on_progress:
            self.on_progress(phase, message, progress)
    
    def _emit_phase_start(self, phase: str, message: str):
        """发送阶段开始通知"""
        if self.on_phase_start:
            self.on_phase_start(phase, message)
    
    def _emit_phase_result(self, phase: str, result: Dict[str, Any]):
        """发送阶段完成结果"""
        if self.on_phase_complete:
            self.on_phase_complete(phase, result)
    
    # ========================================================================
    # 子Agent 懒加载
    # ========================================================================
    
    @property
    def screenplay_agent(self):
        """获取 ScreenplayAgent 相关函数 (延迟初始化)"""
        if self._screenplay_agent is None:
            from agents.screenplay_agent import convert_novel_to_screenplay
            # 返回函数引用，后续调用时使用
            self._screenplay_agent = convert_novel_to_screenplay
        return self._screenplay_agent
    
    @property
    def summary_agent(self):
        """获取 ProjectSummaryAgent (延迟初始化)"""
        if self._summary_agent is None:
            from agents.project_summary_agent import ProjectSummaryAgent
            self._summary_agent = ProjectSummaryAgent(
                llm_config=self._llm_config,
                verbose=self.verbose,
                streaming=self.streaming,
                on_token=self.on_token,
            )
        return self._summary_agent
    
    @property
    def entity_agent(self):
        """获取 EntityExtractorAgent (延迟初始化)"""
        if self._entity_agent is None:
            from agents.entity_extractor_agent import EntityExtractorAgent
            self._entity_agent = EntityExtractorAgent(
                project_id=self._current_project_id,
                llm_config=self._llm_config,
                verbose=self.verbose,
                streaming=self.streaming,
                on_token=self.on_token,
                auto_save=self.save_to_db,
            )
        return self._entity_agent
    
    def _reset_agents(self):
        """重置所有子 Agent"""
        self._screenplay_agent = None
        self._summary_agent = None
        self._entity_agent = None
        
        # 重置单例上下文
        try:
            from agents.scene_extractor_agent import SceneExtractorContext
            SceneExtractorContext.reset()
        except ImportError:
            pass
        
        try:
            from agents.shot_extractor_agent import ShotExtractorContext
            ShotExtractorContext.reset()
        except ImportError:
            pass
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="NovelAnalyzerOrchestrator.run", run_type="chain")
    def run(self, project_id: str) -> Dict[str, Any]:
        """
        运行完整分析流程
        
        Args:
            project_id: 项目的 UUID
            
        Returns:
            分析结果
        """
        self._log("\n" + "=" * 60)
        self._log("📚 小说分析编排 Agent 启动 (重构版)")
        self._log(f"📌 项目ID: {project_id}")
        self._log("=" * 60)
        
        # 重置状态
        self.state.reset()
        self.messages = []
        self._current_project_id = project_id
        self._reset_agents()
        self._start_time = time.time()
        
        # [BELL] SSE: 广播分析开始
        self._broadcast_analysis_started()
        
        try:
            # ============================================================
            # Phase 0: 剧本改编（第一步）
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE0_SCREENPLAY
            self._log("\n" + "-" * 40)
            self._log("🎬 Phase 0: 剧本改编")
            self._log("-" * 40)
            self._emit_phase_start("phase0", "开始改编剧本")
            self._emit_progress("phase0", "开始改编剧本", 2)
            
            # [BELL] SSE: 阶段开始
            self._broadcast_phase_start("phase0", "开始将小说改编为剧本")
            self._broadcast_progress("phase0", "开始改编剧本", 2)
            
            screenplay_result = self._run_screenplay_agent(project_id)
            self.state.screenplay_result = screenplay_result
            
            if screenplay_result.get("success"):
                self._parse_screenplay_result(screenplay_result)
                self.state.phase_status["phase0"] = "completed"
                self._log("[OK] Phase 0 完成")
                self._emit_progress("phase0", "剧本改编完成", 15)
                
                # 推送 Phase 0 结果
                phase0_result = {
                    "screenplay_length": screenplay_result.get("screenplay_length", 0),
                    "project_name": screenplay_result.get("project_name", ""),
                }
                self._emit_phase_result("screenplay", phase0_result)
                
                # [BELL] SSE: 阶段完成
                self._broadcast_phase_complete("phase0", phase0_result)
                self._broadcast_progress("phase0", "剧本改编完成", 15)
            else:
                self._log(f"[WARN]️ Phase 0 失败: {screenplay_result.get('error', '未知错误')}")
                self.state.errors.append(f"剧本改编失败: {screenplay_result.get('error')}")
            
            # ============================================================
            # Phase 1: 项目概要分析
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE1_SUMMARY
            self._log("\n" + "-" * 40)
            self._log("[QUEUE] Phase 1: 项目概要分析")
            self._log("-" * 40)
            self._emit_phase_start("phase1", "开始分析项目概要")
            self._emit_progress("phase1", "开始分析项目概要", 18)
            
            # [BELL] SSE: 阶段开始
            self._broadcast_phase_start("phase1", "开始分析项目概要信息")
            self._broadcast_progress("phase1", "开始分析项目概要", 18)
            
            summary_result = self._run_summary_agent(project_id)
            self.state.summary_result = summary_result
            
            if summary_result.get("success"):
                self._parse_summary_result(summary_result)
                self.state.phase_status["phase1"] = "completed"
                self._log("[OK] Phase 1 完成")
                self._emit_progress("phase1", "概要分析完成", 28)
                
                # 推送 Phase 1 结果
                phase1_result = {
                    "project_name": summary_result.get("project", {}).get("name", ""),
                    "genre": summary_result.get("meta", {}).get("genre", ""),
                    "tone": summary_result.get("meta", {}).get("tone", ""),
                }
                self._emit_phase_result("summary", phase1_result)
                
                # [BELL] SSE: 阶段完成
                self._broadcast_phase_complete("phase1", phase1_result)
                self._broadcast_progress("phase1", "概要分析完成", 28)
            else:
                self._log(f"[WARN]️ Phase 1 失败: {summary_result.get('error', '未知错误')}")
                self.state.errors.append(f"概要分析失败: {summary_result.get('error')}")
            
            # ============================================================
            # Phase 2: 风格提取
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE2_STYLE
            self._log("\n" + "-" * 40)
            self._log("🎨 Phase 2: 风格提取")
            self._log("-" * 40)
            self._emit_phase_start("phase2", "开始提取美术风格")
            self._emit_progress("phase2", "开始提取美术风格", 32)
            
            # [BELL] SSE: 阶段开始
            self._broadcast_phase_start("phase2", "开始提取美术风格锚点")
            self._broadcast_progress("phase2", "开始提取美术风格", 32)
            
            style_result = self._run_style_agent(project_id)
            self.state.style_result = style_result
            
            if style_result.get("success"):
                self._parse_style_result(style_result)
                self.state.phase_status["phase2"] = "completed"
                self._log("[OK] Phase 2 完成")
                self._emit_progress("phase2", "风格提取完成", 45)
                
                # 推送 Phase 2 结果
                phase2_result = {
                    "base_style": style_result.get("base_style", ""),
                    "matched_style_name": style_result.get("matched_style_name", ""),
                    "confidence": style_result.get("confidence", 0),
                }
                self._emit_phase_result("style", phase2_result)
                
                # [BELL] SSE: 阶段完成
                self._broadcast_phase_complete("phase2", phase2_result)
                self._broadcast_progress("phase2", "风格提取完成", 45)
            else:
                self._log(f"[WARN]️ Phase 2 失败: {style_result.get('error', '未知错误')}")
                self.state.errors.append(f"风格提取失败: {style_result.get('error')}")
            
            # ============================================================
            # Phase 3: 实体提取
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE3_ENTITY
            self._log("\n" + "-" * 40)
            self._log("🎭 Phase 3: 实体提取")
            self._log("-" * 40)
            self._emit_phase_start("phase3", "开始提取角色和道具")
            self._emit_progress("phase3", "开始提取角色和道具", 50)
            
            # [BELL] SSE: 阶段开始
            self._broadcast_phase_start("phase3", "开始提取角色和道具信息")
            self._broadcast_progress("phase3", "开始提取角色和道具", 50)
            
            entity_result = self._run_entity_agent(project_id)
            self.state.entity_result = entity_result
            
            if entity_result.get("success"):
                self._parse_entity_result(entity_result)
                self.state.phase_status["phase3"] = "completed"
                
                # 检查是否真的提取到了实体
                char_count = entity_result.get("characters_count", 0)
                item_count = entity_result.get("items_count", 0)
                if char_count == 0 and item_count == 0:
                    self._log("⚠️ Phase 3 完成但未提取到任何角色或道具，可能是 LLM 返回格式异常")
                else:
                    self._log("[OK] Phase 3 完成")
                self._emit_progress("phase3", "实体提取完成", 65)
                
                # 推送 Phase 3 结果
                phase3_result = {
                    "characters_count": entity_result.get("characters_count", 0),
                    "items_count": entity_result.get("items_count", 0),
                }
                self._emit_phase_result("entities", phase3_result)
                
                # [BELL] SSE: 阶段完成
                self._broadcast_phase_complete("phase3", phase3_result)
                self._broadcast_progress("phase3", "实体提取完成", 65)
            else:
                self._log(f"[WARN]️ Phase 3 失败: {entity_result.get('error', '未知错误')}")
                self.state.errors.append(f"实体提取失败: {entity_result.get('error')}")
            
            # ============================================================
            # Phase 4: 场景提取
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE4_SCENE
            self._log("\n" + "-" * 40)
            self._log("🎬 Phase 4: 场景提取")
            self._log("-" * 40)
            self._emit_phase_start("phase4", "开始提取场景")
            self._emit_progress("phase4", "开始提取场景", 68)
            
            # [BELL] SSE: 阶段开始
            self._broadcast_phase_start("phase4", "开始从剧本提取场景")
            self._broadcast_progress("phase4", "开始提取场景", 68)
            
            scene_result = self._run_scene_agent(project_id)
            self.state.scene_result = scene_result
            
            if scene_result.get("success"):
                self._parse_scene_result(scene_result)
                self.state.phase_status["phase4"] = "completed"
                self._log("[OK] Phase 4 完成")
                self._emit_progress("phase4", "场景提取完成", 78)
                
                # 推送 Phase 4 结果
                phase4_result = {
                    "scenes_count": scene_result.get("scenes_count", 0),
                    "total_camera_angles": scene_result.get("total_camera_angles", 0),
                }
                self._emit_phase_result("scenes", phase4_result)
                
                # [BELL] SSE: 阶段完成
                self._broadcast_phase_complete("phase4", phase4_result)
                self._broadcast_progress("phase4", "场景提取完成", 78)
            else:
                self._log(f"[WARN]️ Phase 4 失败: {scene_result.get('error', '未知错误')}")
                self.state.errors.append(f"场景提取失败: {scene_result.get('error')}")
            
            # ============================================================
            # Phase 5: 分镜头提取
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE5_SHOT
            self._log("\n" + "-" * 40)
            self._log("🎞️ Phase 5: 分镜头提取")
            self._log("-" * 40)
            self._emit_phase_start("phase5", "开始提取分镜头")
            self._emit_progress("phase5", "开始提取分镜头", 80)
            
            # [BELL] SSE: 阶段开始
            self._broadcast_phase_start("phase5", "开始从场景生成分镜头")
            self._broadcast_progress("phase5", "开始提取分镜头", 80)
            
            shot_result = self._run_shot_agent(project_id)
            self.state.shot_result = shot_result
            
            if shot_result.get("success"):
                self._parse_shot_result(shot_result)
                self.state.phase_status["phase5"] = "completed"
                
                # 检查是否已保存到数据库
                saved_to_db = shot_result.get("saved_to_db", False)
                saved_count = shot_result.get("saved_count", 0)
                
                if saved_to_db:
                    self._log(f"[OK] Phase 5 完成 (已保存 {saved_count} 个分镜)")
                else:
                    self._log("[OK] Phase 5 完成 (未保存到数据库)")
                
                self._emit_progress("phase5", "分镜头提取完成", 92)
                
                # 推送 Phase 5 结果
                phase5_result = {
                    "total_shots": shot_result.get("total_shots", 0),
                    "scenes_processed": len(shot_result.get("scenes_with_shots", [])),
                    "saved_to_db": saved_to_db,
                    "saved_count": saved_count,
                }
                self._emit_phase_result("shots", phase5_result)
                
                # [BELL] SSE: 阶段完成
                self._broadcast_phase_complete("phase5", phase5_result)
                self._broadcast_progress("phase5", "分镜头提取完成", 92)
            else:
                self._log(f"[WARN]️ Phase 5 失败: {shot_result.get('error', '未知错误')}")
                self.state.errors.append(f"分镜头提取失败: {shot_result.get('error')}")
            
            # ============================================================
            # Phase 6: 聚合结果
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE6_AGGREGATE
            self._log("\n" + "-" * 40)
            self._log("📦 Phase 6: 结果聚合")
            self._log("-" * 40)
            self._emit_progress("phase6", "聚合分析结果", 95)
            
            # [BELL] SSE: 聚合阶段开始
            self._broadcast_progress("phase6", "正在聚合分析结果", 95)
            
            final_result = self._aggregate_all_results()
            
            self.state.phase_status["phase6"] = "completed"
            self.state.current_phase = AnalysisPhase.COMPLETED
            
            self._log("\n" + "=" * 60)
            self._log("[OK] 分析完成!")
            self._log("=" * 60)
            self._emit_progress("completed", "分析完成", 100)
            
            # [BELL] SSE: 广播分析完成
            summary = {
                "characters": self.state.entities.characters_count if self.state.entities else 0,
                "scenes": self.state.scenes.total_scenes if self.state.scenes else 0,
                "shots": self.state.shots.total_shots if self.state.shots else 0,
            }
            self._broadcast_analysis_completed(summary)
            
            return final_result
            
        except Exception as e:
            self.state.current_phase = AnalysisPhase.FAILED
            self.state.errors.append(str(e))
            self._log(f"\n❌ 分析失败: {str(e)}")
            import traceback
            traceback.print_exc()
            
            # [BELL] SSE: 广播分析失败
            current_phase = self._phase_names.get(
                f"phase{list(self._phase_names.keys()).index(self.state.current_phase.value)}" 
                if hasattr(self.state.current_phase, 'value') else None,
                "unknown"
            )
            self._broadcast_analysis_failed(str(e), current_phase)
            
            return {
                "success": False,
                "error": str(e),
                "project_id": project_id,
                "state": self.state.to_dict(),
            }
    
    async def run_async(self, project_id: str) -> Dict[str, Any]:
        """
        异步运行完整分析流程
        
        Args:
            project_id: 项目的 UUID
            
        Returns:
            分析结果
        """
        # 目前使用同步运行，后续可以改为真正的异步
        return self.run(project_id)
    
    def run_stream(self, project_id: str) -> Generator[Dict[str, Any], None, None]:
        """
        流式运行分析流程
        
        Args:
            project_id: 项目的 UUID
            
        Yields:
            流式事件，包含:
            - type: 事件类型 (phase_start, progress, log, phase_complete, token, screenplay_token, error, complete)
            - data: 事件数据
            
        事件类型说明:
            - phase_start: 阶段开始 {"phase": str, "message": str}
            - progress: 进度更新 {"phase": str, "message": str, "progress": int}
            - log: 日志消息 {"message": str}
            - phase_complete: 阶段完成 {"phase": str, "result": dict}
            - token: 通用 LLM 生成的 token {"token": str}
            - screenplay_token: 剧本生成的 token {"token": str}（用于流式显示剧本）
            - error: 错误 {"error": str}
            - complete: 完成 {完整结果}
        """
        # 设置流式回调
        events: List[Dict[str, Any]] = []
        
        original_on_progress = self.on_progress
        original_on_log = self.on_log
        original_on_phase_start = self.on_phase_start
        original_on_phase_complete = self.on_phase_complete
        original_on_token = self.on_token
        original_on_screenplay_token = self.on_screenplay_token
        
        def on_progress(phase: str, message: str, progress: int):
            events.append({
                "type": "progress",
                "data": {"phase": phase, "message": message, "progress": progress}
            })
            if original_on_progress:
                original_on_progress(phase, message, progress)
        
        def on_log(message: str):
            events.append({
                "type": "log",
                "data": {"message": message}
            })
            if original_on_log:
                original_on_log(message)
        
        def on_phase_start(phase: str, message: str):
            events.append({
                "type": "phase_start",
                "data": {"phase": phase, "message": message}
            })
            if original_on_phase_start:
                original_on_phase_start(phase, message)
        
        def on_phase_complete(phase: str, result: Dict[str, Any]):
            events.append({
                "type": "phase_complete",
                "data": {"phase": phase, "result": result}
            })
            if original_on_phase_complete:
                original_on_phase_complete(phase, result)
        
        def on_token(token: str):
            events.append({
                "type": "token",
                "data": {"token": token}
            })
            if original_on_token:
                original_on_token(token)
        
        def on_screenplay_token(token: str):
            events.append({
                "type": "screenplay_token",
                "data": {"token": token}
            })
            if original_on_screenplay_token:
                original_on_screenplay_token(token)
        
        # 替换回调
        self.on_progress = on_progress
        self.on_log = on_log
        self.on_phase_start = on_phase_start
        self.on_phase_complete = on_phase_complete
        self.on_token = on_token
        self.on_screenplay_token = on_screenplay_token
        self.streaming = True
        
        try:
            # 运行分析
            import threading
            import queue
            
            result_queue: queue.Queue = queue.Queue()
            
            def run_analysis():
                try:
                    result = self.run(project_id)
                    result_queue.put(("complete", result))
                except Exception as e:
                    result_queue.put(("error", str(e)))
            
            thread = threading.Thread(target=run_analysis)
            thread.start()
            
            # 流式输出事件
            while thread.is_alive() or events:
                # 先输出已收集的事件
                while events:
                    yield events.pop(0)
                
                # 检查是否有最终结果
                try:
                    result_type, result_data = result_queue.get_nowait()
                    if result_type == "complete":
                        yield {"type": "complete", "data": result_data}
                    else:
                        yield {"type": "error", "data": {"error": result_data}}
                    break
                except queue.Empty:
                    pass
                
                # 短暂等待
                thread.join(timeout=0.05)
            
            thread.join()
            
            # 输出剩余事件
            while events:
                yield events.pop(0)
            
            # 检查最终结果
            try:
                result_type, result_data = result_queue.get_nowait()
                if result_type == "complete":
                    yield {"type": "complete", "data": result_data}
                else:
                    yield {"type": "error", "data": {"error": result_data}}
            except queue.Empty:
                pass
                
        finally:
            # 恢复原始回调
            self.on_progress = original_on_progress
            self.on_log = original_on_log
            self.on_phase_start = original_on_phase_start
            self.on_phase_complete = original_on_phase_complete
            self.on_token = original_on_token
            self.on_screenplay_token = original_on_screenplay_token
    
    async def run_stream_async(
        self, project_id: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        异步流式运行分析流程
        
        Args:
            project_id: 项目的 UUID
            
        Yields:
            流式事件
        """
        for event in self.run_stream(project_id):
            yield event
            await asyncio.sleep(0)  # 让出控制权
    
    # ========================================================================
    # 子Agent 执行
    # ========================================================================
    
    def _run_screenplay_agent(self, project_id: str) -> Dict[str, Any]:
        """执行 ScreenplayAgent 进行剧本改编（支持流式输出）"""
        self._log("   🎬 正在将小说改编为剧本...")
        try:
            # 流式模式
            if self.streaming:
                from agents.screenplay_agent import convert_novel_to_screenplay_stream
                
                collected_content = []
                result = None
                
                # 使用流式生成器
                gen = convert_novel_to_screenplay_stream(
                    project_id=project_id,
                    adaptation_requirements="按照影视剧本风格改编，保持原作精髓，突出场景和对话",
                    verbose=False,  # 流式模式下禁用内部日志
                )
                
                for chunk in gen:
                    if isinstance(chunk, str):
                        # 这是流式内容
                        collected_content.append(chunk)
                        # 优先使用专用的剧本 token 回调
                        if self.on_screenplay_token:
                            self.on_screenplay_token(chunk)
                        # 也触发通用的 token 回调
                        if self.on_token:
                            self.on_token(chunk)
                    elif isinstance(chunk, dict):
                        # 这是最终结果
                        result = chunk
                
                # 如果生成器没有返回结果字典，手动构建
                if result is None:
                    screenplay = "".join(collected_content).strip()
                    result = {
                        "success": True if screenplay else False,
                        "screenplay": screenplay,
                        "screenplay_length": len(screenplay),
                        "project_name": "",
                    }
                
                # 如果需要保存到数据库
                if self.save_to_db and result.get("success") and result.get("screenplay"):
                    self._save_screenplay_to_db(project_id, result["screenplay"])
                
                if result.get("success"):
                    screenplay_len = result.get("screenplay_length", 0)
                    project_name = result.get("project_name", "")
                    self._log(f"   [v] 剧本改编完成，共 {screenplay_len} 字符")
                    if project_name:
                        self._log(f"   [v] 项目名称: {project_name}")
                else:
                    self._log(f"   [WARN]️ 剧本改编未成功: {result.get('error', '未知原因')}")
                
                return result
            
            # 非流式模式
            else:
                from agents.screenplay_agent import convert_novel_to_screenplay
                
                result = convert_novel_to_screenplay(
                    project_id=project_id,
                    adaptation_requirements="按照影视剧本风格改编，保持原作精髓，突出场景和对话",
                    save_to_db=self.save_to_db,
                    verbose=self.verbose,
                )
                
                if result.get("success"):
                    screenplay_len = result.get("screenplay_length", 0)
                    project_name = result.get("project_name", "")
                    self._log(f"   [v] 剧本改编完成，共 {screenplay_len} 字符")
                    if project_name:
                        self._log(f"   [v] 项目名称: {project_name}")
                else:
                    self._log(f"   [WARN]️ 剧本改编未成功: {result.get('error', '未知原因')}")
                
                return result
            
        except Exception as e:
            self._log(f"   ❌ 剧本改编失败: {str(e)}")
            self.state.errors.append(f"ScreenplayAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _save_screenplay_to_db(self, project_id: str, screenplay: str):
        """保存剧本到数据库"""
        try:
            from backend.models.project_db import Project, get_project_database
            from datetime import datetime
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                project = session.query(Project).filter(
                    Project.project_id == project_id
                ).first()
                
                if project:
                    project.screenplay = screenplay
                    project.updated_at = datetime.utcnow()
                    session.commit()
                    self._log(f"   [SAVE] 剧本已保存到数据库")
            finally:
                session.close()
        except Exception as e:
            self._log(f"   [WARN]️ 保存剧本失败: {str(e)}")
    
    def _run_summary_agent(self, project_id: str) -> Dict[str, Any]:
        """执行 ProjectSummaryAgent"""
        self._log("   [QUEUE] 正在分析项目概要...")
        try:
            result = self.summary_agent.run(
                project_id=project_id,
                save_to_db=self.save_to_db,
            )
            
            if result.get("success"):
                project = result.get("project", {})
                meta = result.get("meta", {})
                
                if project.get("name"):
                    self._log(f"   [v] 识别到项目名称: {project.get('name')}")
                if meta.get("genre"):
                    self._log(f"   [v] 识别到类型: {meta.get('genre')}")
                if meta.get("tone"):
                    self._log(f"   [v] 识别到基调: {meta.get('tone')}")
            else:
                self._log(f"   [WARN]️ 概要分析未成功: {result.get('error', '未知原因')}")
            
            return result
            
        except Exception as e:
            self._log(f"   ❌ 概要分析失败: {str(e)}")
            self.state.errors.append(f"ProjectSummaryAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _run_entity_agent(self, project_id: str) -> Dict[str, Any]:
        """执行 EntityExtractorAgent"""
        self._log("   🎭 正在提取角色和道具...")
        try:
            # 需要从项目加载内容
            from backend.db_tools.base_tools import (
                set_project_context,
                get_current_db_id,
                get_db_session,
                Project,
            )
            
            set_project_context(project_id)
            db_id = get_current_db_id()
            session = get_db_session()
            
            try:
                project = session.query(Project).filter(Project.id == db_id).first()
                if not project or not project.source_content:
                    return {"success": False, "error": "项目内容不存在"}
                
                content = project.source_content
            finally:
                session.close()
            
            # 设置项目上下文并提取
            self.entity_agent.set_project(project_id)
            result = self.entity_agent.extract_from_content(content)
            
            if result.get("success"):
                char_count = result.get("characters_count", 0)
                item_count = result.get("items_count", 0)
                self._log(f"   [v] 提取到 {char_count} 个角色")
                self._log(f"   [v] 提取到 {item_count} 个道具")
            else:
                self._log(f"   [WARN]️ 实体提取未成功: {result.get('error', '未知原因')}")
            
            return result
            
        except Exception as e:
            self._log(f"   ❌ 实体提取失败: {str(e)}")
            self.state.errors.append(f"EntityExtractorAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _run_scene_agent(self, project_id: str) -> Dict[str, Any]:
        """执行 SceneExtractorAgent 提取场景（支持流式输出）"""
        self._log("   🎬 正在提取场景...")
        try:
            # 获取模型名称（用于传递给场景提取器）
            model_name = self._llm_config.model if self._llm_config else None
            
            # 流式模式
            if self.streaming:
                from agents.scene_extractor_agent import extract_scenes_from_project_stream
                
                collected_content = []
                result = None
                line_buffer = ""
                # 用于追踪镜头角度进度
                total_scenes_detected = 0
                camera_angles_completed = 0
                
                # 使用流式生成器
                gen = extract_scenes_from_project_stream(
                    project_id=project_id,
                    model=model_name,
                    max_concurrent=10,
                    batch_mode=True,
                    verbose=False,  # 流式模式下禁用内部日志
                )
                
                # 使用 try/except 正确获取生成器的返回值
                try:
                    while True:
                        chunk = next(gen)
                        if isinstance(chunk, str):
                            # 这是流式内容
                            collected_content.append(chunk)
                            # 触发 token 回调
                            if self.on_token:
                                self.on_token(chunk)
                            
                            # 解析进度里程碑，发送日志和进度事件
                            line_buffer += chunk
                            while "\n" in line_buffer:
                                line, line_buffer = line_buffer.split("\n", 1)
                                line_stripped = line.strip()
                                if not line_stripped:
                                    continue
                                
                                detected = self._detect_scene_extraction_progress(
                                    line_stripped,
                                    total_scenes_detected,
                                    camera_angles_completed,
                                )
                                if detected:
                                    total_scenes_detected = detected.get(
                                        "total_scenes", total_scenes_detected
                                    )
                                    camera_angles_completed = detected.get(
                                        "camera_angles_completed", camera_angles_completed
                                    )
                                    
                        elif isinstance(chunk, dict):
                            # 某些实现可能 yield 结果字典
                            result = chunk
                except StopIteration as e:
                    # 生成器 return 的值在 StopIteration.value 中
                    if hasattr(e, 'value') and e.value:
                        result = e.value
                
                # 如果仍然没有结果，手动构建
                if not result:
                    result = {
                        "success": True if collected_content else False,
                        "raw_response": "".join(collected_content),
                        "scenes_count": 0,
                        "total_camera_angles": 0,
                    }
                
                # 场景在提取过程中已自动保存到数据库，无需额外调用
                
                if result.get("success"):
                    scenes_count = result.get("scenes_count", 0)
                    angles_count = result.get("total_camera_angles", 0)
                    self._log(f"   [v] 提取到 {scenes_count} 个场景")
                    self._log(f"   [v] 生成了 {angles_count} 个镜头角度")
                else:
                    self._log(f"   [WARN]️ 场景提取未成功: {result.get('error', '未知原因')}")
                
                return result
            
            # 非流式模式
            else:
                from agents.scene_extractor_agent import extract_scenes_from_project
                
                self._log("   📋 加载项目上下文...")
                self._broadcast_progress("phase4", "加载项目上下文", 69)
                
                self._log("   🔍 从剧本提取场景列表...")
                self._broadcast_progress("phase4", "正在从剧本提取场景列表 (LLM 调用中)...", 70)
                
                result = extract_scenes_from_project(
                    project_id=project_id,
                    model=model_name,
                    max_concurrent=10,
                    verbose=self.verbose,
                )
                
                if result.get("success"):
                    scenes_count = result.get("scenes_count", 0)
                    angles_count = result.get("total_camera_angles", 0)
                    self._log(f"   [v] 提取到 {scenes_count} 个场景")
                    self._log(f"   [v] 生成了 {angles_count} 个镜头角度")
                else:
                    self._log(f"   [WARN]️ 场景提取未成功: {result.get('error', '未知原因')}")
                
                return result
            
        except Exception as e:
            self._log(f"   ❌ 场景提取失败: {str(e)}")
            self.state.errors.append(f"SceneExtractorAgent 失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return {"success": False, "error": str(e)}
    
    def _detect_scene_extraction_progress(
        self,
        line: str,
        total_scenes: int,
        camera_angles_completed: int,
    ) -> Optional[Dict[str, int]]:
        """
        从场景提取的流式输出中检测进度里程碑并发送日志/进度事件。
        
        Phase 4 的进度范围是 68% ~ 78%，在此范围内细分：
        - 68%: 开始
        - 69%: 加载上下文
        - 70%: Stage 1 - LLM 提取场景列表
        - 72%: 场景列表提取完成，保存到数据库
        - 73%: Stage 2 - 开始生成镜头角度
        - 73~77%: 各场景镜头角度逐步完成
        - 77%: 保存镜头角度到数据库
        
        Args:
            line: 当前行内容（已 strip）
            total_scenes: 当前已检测到的总场景数
            camera_angles_completed: 已完成镜头角度的场景数
            
        Returns:
            更新后的追踪数据，或 None（如果不是里程碑）
        """
        import re
        
        result = {
            "total_scenes": total_scenes,
            "camera_angles_completed": camera_angles_completed,
        }
        
        # 加载项目上下文
        if "加载项目上下文" in line:
            self._log("   📋 加载项目上下文...")
            self._broadcast_progress("phase4", "加载项目上下文", 69)
            return result
        
        # 角色/道具数量信息
        if line.startswith("角色:") or line.startswith("道具:"):
            self._log(f"   {line}")
            return result
        
        # Stage 1: 提取场景列表
        if "Stage 1" in line or "提取场景列表" in line:
            self._log("   🔍 Stage 1: 从剧本提取场景列表 (LLM 调用中)...")
            self._broadcast_progress("phase4", "正在从剧本提取场景列表 (LLM 调用中)...", 70)
            return result
        
        # 识别到场景数量
        match_scenes = re.search(r"识别到\s*(\d+)\s*个场景", line)
        if match_scenes:
            count = int(match_scenes.group(1))
            result["total_scenes"] = count
            self._log(f"   📊 识别到 {count} 个场景")
            self._broadcast_progress("phase4", f"识别到 {count} 个场景", 71)
            return result
        
        # 场景列表项 "- 场景 X: Name"
        if line.startswith("- 场景") or line.startswith("场景"):
            match_scene_item = re.match(r"-?\s*场景\s*(\d+)\s*[:：]\s*(.+)", line)
            if match_scene_item:
                scene_num = match_scene_item.group(1)
                scene_name = match_scene_item.group(2).strip()
                self._log(f"   📌 场景 {scene_num}: {scene_name}")
                return result
        
        # 保存场景到数据库
        if "保存场景到数据库" in line or ("已保存" in line and "个场景" in line):
            self._log(f"   💾 {line}")
            self._broadcast_progress("phase4", "保存场景到数据库", 72)
            return result
        
        # Stage 2: 开始生成镜头角度
        if "Stage 2" in line or "开始为每个场景生成镜头角度" in line:
            self._log("   📷 Stage 2: 开始为每个场景生成镜头角度...")
            self._broadcast_progress("phase4", "开始为每个场景生成镜头角度...", 73)
            return result
        
        # Stage 2: 镜头角度生成（每个场景完成时）
        match_camera = re.search(r"场景\s*(\d+)\s*[:：]\s*(\d+)\s*个镜头角度", line)
        if match_camera:
            scene_num = match_camera.group(1)
            angles_count = match_camera.group(2)
            result["camera_angles_completed"] = camera_angles_completed + 1
            completed = result["camera_angles_completed"]
            
            # 计算镜头角度阶段的进度 (73% ~ 77%)
            if total_scenes > 0:
                angle_progress = 73 + int((completed / total_scenes) * 4)
                angle_progress = min(angle_progress, 77)
            else:
                angle_progress = 75
            
            self._log(f"   📷 场景 {scene_num} 镜头角度完成: {angles_count} 个 ({completed}/{total_scenes})")
            self._broadcast_progress(
                "phase4",
                f"生成镜头角度: 场景 {scene_num} 完成 ({completed}/{total_scenes})",
                angle_progress,
            )
            return result
        
        # 场景处理失败
        if "❌" in line and "场景" in line:
            self._log(f"   ⚠️ {line}")
            return result
        
        # 保存镜头角度到数据库
        if "保存镜头角度" in line:
            self._log("   💾 保存镜头角度到数据库...")
            self._broadcast_progress("phase4", "保存镜头角度到数据库", 77)
            return result
        
        # 提取完成
        if "提取完成" in line:
            self._log(f"   ✅ {line}")
            return result
        
        return None
    
    def _run_shot_agent(self, project_id: str) -> Dict[str, Any]:
        """
        执行 ShotExtractorAgent 提取分镜头
        
        支持两种模式：
        - 并行模式（推荐）：使用 LangGraph Send API 并行处理多个场景
        - 流式模式：逐个处理场景，支持 token 回调
        
        使用并行模式可以显著提升多场景的处理速度。
        """
        self._log("   🎞️ 正在提取分镜头...")
        try:
            # 获取 LLM 实例
            llm = self._llm_config.create_llm()
            
            # 优先使用并行提取（更快）
            # 流式模式下也可以使用并行流式接口获取实时进度
            if self.streaming:
                from agents.shot_extractor_agent import extract_shots_parallel_stream
                
                result = None
                scenes_completed = 0
                
                # 使用并行流式生成器
                for event in extract_shots_parallel_stream(
                    project_id=project_id,
                    llm=llm,
                    max_concurrent=10,
                    max_shots_per_scene=30,
                    generate_prompts=True,
                    save_to_db=self.save_to_db,
                ):
                    event_type = event.get("event", "")
                    
                    if event_type == "scene_completed":
                        scenes_completed += 1
                        scene_num = event.get("scene_number", "?")
                        shots_count = event.get("shots_count", 0)
                        self._log(f"   [v] 场景 {scene_num} 完成: {shots_count} 个分镜")
                        
                        # 触发进度回调
                        if self.on_token:
                            self.on_token(f"[场景{scene_num}完成] ")
                            
                    elif event_type == "scene_error":
                        scene_num = event.get("scene_number", "?")
                        error = event.get("error", "未知错误")
                        self._log(f"   [WARN]️ 场景 {scene_num} 错误: {error}")
                        
                    elif event_type == "aggregation_complete":
                        total_shots = event.get("total_shots", 0)
                        error_count = event.get("error_count", 0)
                        # 先创建临时结果，等待 saved_to_db 事件确认保存完成
                        result = {
                            "success": error_count == 0 or total_shots > 0,
                            "total_shots": total_shots,
                            "error_count": error_count,
                            "saved_to_db": False,  # 等待 saved_to_db 事件更新
                        }
                        
                    elif event_type == "saved_to_db":
                        saved_count = event.get("saved_count", 0)
                        self._log(f"   [SAVE] 已保存 {saved_count} 个分镜到数据库")
                        # 更新 result，标记数据库保存已完成
                        if result:
                            result["saved_to_db"] = True
                            result["saved_count"] = saved_count
                
                # 如果没有获取到结果，构建一个
                if not result:
                    result = {
                        "success": scenes_completed > 0,
                        "total_shots": 0,
                        "scenes_completed": scenes_completed,
                        "saved_to_db": False,
                    }
                
                if result.get("success"):
                    shots_count = result.get("total_shots", 0)
                    self._log(f"   [v] 并行提取完成，共 {shots_count} 个分镜头")
                else:
                    self._log(f"   [WARN]️ 分镜头提取未成功: {result.get('error', '未知原因')}")
                
                return result
            
            # 非流式模式：使用并行提取
            else:
                from agents.shot_extractor_agent import extract_shots_parallel
                
                result = extract_shots_parallel(
                    project_id=project_id,
                    llm=llm,
                    max_concurrent=10,
                    max_shots_per_scene=30,
                    generate_prompts=True,
                    save_to_db=self.save_to_db,
                )
                
                if result.get("success"):
                    shots_count = result.get("total_shots", 0)
                    processing_time = result.get("processing_time_ms", 0)
                    saved_count = result.get("saved_count", 0)
                    
                    # 判断是否已保存到数据库（非流式模式下根据 saved_count 判断）
                    if saved_count > 0:
                        result["saved_to_db"] = True
                        self._log(f"   [SAVE] 已保存 {saved_count} 个分镜到数据库")
                    elif self.save_to_db:
                        result["saved_to_db"] = False
                    
                    self._log(f"   [v] 并行提取完成，共 {shots_count} 个分镜头 ({processing_time}ms)")
                else:
                    self._log(f"   [WARN]️ 分镜头提取未成功: {result.get('error', '未知原因')}")
                
                return result
            
        except Exception as e:
            self._log(f"   ❌ 分镜头提取失败: {str(e)}")
            self.state.errors.append(f"ShotExtractorAgent 失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return {"success": False, "error": str(e)}
    
    def _run_style_agent(self, project_id: str) -> Dict[str, Any]:
        """执行 StylePromptAgent 进行风格提取"""
        self._log("   🎨 正在分析美术风格...")
        try:
            # 从项目加载内容
            from backend.db_tools.base_tools import (
                set_project_context,
                get_current_db_id,
                get_db_session,
                Project,
            )
            
            set_project_context(project_id)
            db_id = get_current_db_id()
            session = get_db_session()
            
            try:
                project = session.query(Project).filter(Project.id == db_id).first()
                if not project or not project.source_content:
                    return {"success": False, "error": "项目内容不存在"}
                
                content = project.source_content
            finally:
                session.close()
            
            # 调用风格提取
            from agents.style_prompt_agent import analyze_novel_style
            
            result = analyze_novel_style(
                novel_content=content,
                project_id=project_id,
                verbose=self.verbose,
                save_to_db=self.save_to_db,  # 自动保存到数据库的 StyleAnchor 表
                streaming=self.streaming,
                on_token=self.on_token,
            )
            
            if result.get("success"):
                # 从 result 字段中提取详细信息
                result_data = result.get("result", {})
                style_anchor_data = result.get("style_anchor_data", {})
                
                # 获取匹配的风格名称和置信度
                style_name = result_data.get("matched_style_name", "")
                matched_style_id = result_data.get("matched_style_id", 0)
                confidence = result_data.get("match_confidence", 0)
                
                self._log(f"   [v] 匹配到风格: {style_name}")
                self._log(f"   [v] 置信度: {confidence:.0%}")
                
                return {
                    "success": True,
                    "base_style": style_anchor_data.get("base_style", ""),
                    "style_prompt": style_anchor_data.get("style_prompt", ""),
                    "negative_prompt": style_anchor_data.get("negative_prompt", ""),
                    "lighting_style": style_anchor_data.get("lighting_style", ""),
                    "color_palette": style_anchor_data.get("color_palette") or [],
                    "reference_images": style_anchor_data.get("reference_images") or [],
                    "matched_style_id": matched_style_id,
                    "matched_style_name": style_name,
                    "confidence": confidence,
                    "db_save_result": result.get("db_save_result"),
                }
            else:
                self._log(f"   [WARN]️ 风格提取未成功: {result.get('error', '未知原因')}")
                return result
            
        except Exception as e:
            self._log(f"   ❌ 风格提取失败: {str(e)}")
            self.state.errors.append(f"StylePromptAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # 结果解析
    # ========================================================================
    
    def _parse_screenplay_result(self, result: Dict[str, Any]):
        """解析 ScreenplayAgent 结果"""
        if not result.get("success"):
            return
        
        self.state.screenplay = ScreenplayResult(
            screenplay=result.get("screenplay", ""),
            screenplay_length=result.get("screenplay_length", 0),
            project_name=result.get("project_name", ""),
        )
        
        self._log(f"   📜 剧本长度: {self.state.screenplay.screenplay_length} 字符")
    
    def _parse_summary_result(self, result: Dict[str, Any]):
        """解析 ProjectSummaryAgent 结果"""
        if not result.get("success"):
            return
        
        project = result.get("project", {})
        meta = result.get("meta", {})
        
        self.state.summary = SummaryResult(
            name=project.get("name", ""),
            description=project.get("description", ""),
            genre=meta.get("genre", ""),
            target_audience=meta.get("target_audience", ""),
            tone=meta.get("tone", ""),
            era=meta.get("era", ""),
            world_setting=meta.get("world_setting", ""),
            synopsis=meta.get("synopsis", ""),
            themes=meta.get("themes", []),
        )
        
        self._log(f"   [QUEUE] 项目名称: {self.state.summary.name}")
        self._log(f"   🎭 类型: {self.state.summary.genre}")
    
    def _parse_entity_result(self, result: Dict[str, Any]):
        """解析 EntityExtractorAgent 结果"""
        if not result.get("success"):
            return
        
        # 从 EntityExtractorAgent 获取角色和道具
        characters = []
        items = []
        
        # 尝试从不同的结果格式中提取
        if "characters" in result:
            for char in result.get("characters", []):
                if hasattr(char, "to_dict"):
                    characters.append(char.to_dict())
                elif isinstance(char, dict):
                    characters.append(char)
        
        if "items" in result:
            for item in result.get("items", []):
                if hasattr(item, "to_dict"):
                    items.append(item.to_dict())
                elif isinstance(item, dict):
                    items.append(item)
        
        self.state.entities = EntityResult(
            characters=characters,
            items=items,
            characters_count=result.get("characters_count", len(characters)),
            items_count=result.get("items_count", len(items)),
        )
        
        self._log(f"   👤 角色数: {self.state.entities.characters_count}")
        self._log(f"   🗡️ 道具数: {self.state.entities.items_count}")
    
    def _parse_scene_result(self, result: Dict[str, Any]):
        """解析 SceneExtractorAgent 结果"""
        if not result.get("success"):
            return
        
        from .models import SceneResult
        
        scenes = result.get("scenes", [])
        # 转换场景对象为字典
        scene_dicts = []
        for scene in scenes:
            if hasattr(scene, "to_dict"):
                scene_dicts.append(scene.to_dict())
            elif isinstance(scene, dict):
                scene_dicts.append(scene)
            else:
                scene_dicts.append({"data": str(scene)})
        
        self.state.scenes = SceneResult(
            scenes=scene_dicts,
            total_scenes=result.get("scenes_count", len(scene_dicts)),
            total_camera_angles=result.get("total_camera_angles", 0),
        )
        
        self._log(f"   🎬 场景数: {self.state.scenes.total_scenes}")
        self._log(f"   📐 镜头角度数: {self.state.scenes.total_camera_angles}")
    
    def _parse_shot_result(self, result: Dict[str, Any]):
        """解析 ShotExtractorAgent 结果"""
        if not result.get("success"):
            return
        
        from .models import ShotResult
        
        all_shots = result.get("all_shots", [])
        # 转换分镜对象为字典
        shot_dicts = []
        for shot in all_shots:
            if hasattr(shot, "to_dict"):
                shot_dicts.append(shot.to_dict())
            elif isinstance(shot, dict):
                shot_dicts.append(shot)
            else:
                shot_dicts.append({"data": str(shot)})
        
        scenes_with_shots = result.get("scenes_with_shots", [])
        metadata = result.get("metadata", {})
        
        self.state.shots = ShotResult(
            shots=shot_dicts,
            scenes_with_shots=scenes_with_shots,
            total_shots=metadata.get("total_shots", len(shot_dicts)),
            total_duration_seconds=metadata.get("total_duration_seconds", 0.0),
        )
        
        self._log(f"   🎞️ 分镜数: {self.state.shots.total_shots}")
        self._log(f"   ⏱️ 总时长: {self.state.shots.total_duration_seconds:.1f}秒")
    
    def _parse_scene_shot_result(self, result: Dict[str, Any]):
        """解析 SceneShotExtractorAgent 结果 (兼容旧版)"""
        if not result.get("success"):
            return
        
        scenes = result.get("scenes", [])
        metadata = result.get("metadata", {})
        
        self.state.scene_shots = SceneShotResult(
            scenes=scenes,
            total_scenes=metadata.get("total_scenes", len(scenes)),
            total_shots=metadata.get("total_shots", 0),
        )
        
        self._log(f"   🎬 场景数: {self.state.scene_shots.total_scenes}")
        self._log(f"   📷 分镜数: {self.state.scene_shots.total_shots}")
    
    def _parse_style_result(self, result: Dict[str, Any]):
        """解析 StylePromptAgent 结果"""
        if not result.get("success"):
            return
        
        self.state.style = StyleResult(
            base_style=result.get("base_style", ""),
            style_prompt=result.get("style_prompt", ""),
            negative_prompt=result.get("negative_prompt", ""),
            lighting_style=result.get("lighting_style", ""),
            color_palette=result.get("color_palette", []),
            reference_images=result.get("reference_images", []),
            matched_style_id=result.get("matched_style_id"),
            matched_style_name=result.get("matched_style_name", ""),
            confidence=result.get("confidence", 0.0),
        )
        
        self._log(f"   🎨 基础风格: {self.state.style.base_style}")
        self._log(f"   🎯 匹配风格: {self.state.style.matched_style_name}")
    
    # ========================================================================
    # 结果聚合
    # ========================================================================
    
    def _aggregate_all_results(self) -> Dict[str, Any]:
        """聚合所有结果"""
        # 生成格式化输出
        formatted_output = self._generate_formatted_output()
        
        # 构建兼容的 scene_shots 结果（合并场景和分镜）
        scene_shots_dict = None
        if self.state.scenes and self.state.shots:
            scene_shots_dict = {
                "scenes": self.state.shots.scenes_with_shots,
                "total_scenes": self.state.scenes.total_scenes,
                "total_shots": self.state.shots.total_shots,
            }
        elif self.state.scene_shots:
            scene_shots_dict = self.state.scene_shots.to_dict()
        
        # 构建最终结果
        result = NovelAnalysisResult(
            success=len(self.state.errors) == 0,
            project_id=self._current_project_id,
            screenplay=self.state.screenplay.to_dict() if self.state.screenplay else None,
            summary=self.state.summary.to_dict() if self.state.summary else None,
            entities=self.state.entities.to_dict() if self.state.entities else None,
            scenes=self.state.scenes.to_dict() if self.state.scenes else None,
            shots=self.state.shots.to_dict() if self.state.shots else None,
            scene_shots=scene_shots_dict,
            style_anchor=self.state.style.to_dict() if self.state.style else None,
            formatted_output=formatted_output,
            errors=self.state.errors,
        )
        
        return result.to_dict()
    
    def _generate_formatted_output(self) -> str:
        """生成格式化输出"""
        lines = []
        lines.append("=" * 60)
        lines.append("📚 小说分析报告")
        lines.append("=" * 60)
        
        # 剧本改编
        if self.state.screenplay:
            lines.append(f"\n## 🎬 剧本改编")
            lines.append(f"- 剧本长度: {self.state.screenplay.screenplay_length} 字符")
            if self.state.screenplay.project_name:
                lines.append(f"- 项目名称: {self.state.screenplay.project_name}")
            
            # 显示剧本预览（前500字符）
            if self.state.screenplay.screenplay:
                preview = self.state.screenplay.screenplay[:500]
                if len(self.state.screenplay.screenplay) > 500:
                    preview += "\n... [剧本内容已截断] ..."
                lines.append(f"\n### 剧本预览")
                lines.append(f"```")
                lines.append(preview)
                lines.append(f"```")
        
        # 项目概要
        if self.state.summary:
            lines.append(f"\n## [QUEUE] 项目概要")
            lines.append(f"- **名称**: {self.state.summary.name}")
            lines.append(f"- **类型**: {self.state.summary.genre}")
            lines.append(f"- **基调**: {self.state.summary.tone}")
            lines.append(f"- **时代**: {self.state.summary.era}")
            lines.append(f"- **目标受众**: {self.state.summary.target_audience}")
            
            if self.state.summary.themes:
                lines.append(f"- **主题**: {', '.join(self.state.summary.themes)}")
            
            if self.state.summary.synopsis:
                lines.append(f"\n### 故事概要")
                lines.append(self.state.summary.synopsis)
        
        # 实体
        if self.state.entities:
            lines.append(f"\n## 🎭 角色和道具")
            lines.append(f"- 角色数: {self.state.entities.characters_count}")
            lines.append(f"- 道具数: {self.state.entities.items_count}")
            
            if self.state.entities.characters:
                lines.append("\n### 角色列表")
                for i, char in enumerate(self.state.entities.characters[:10], 1):
                    name = char.get("name", "未知")
                    role_type = char.get("role_type", "")
                    gender = char.get("gender", "")
                    lines.append(f"{i}. **{name}** ({gender}, {role_type})")
                
                if len(self.state.entities.characters) > 10:
                    lines.append(f"... 还有 {len(self.state.entities.characters) - 10} 个角色")
        
        # 场景
        if self.state.scenes:
            lines.append(f"\n## 🎬 场景")
            lines.append(f"- 场景数: {self.state.scenes.total_scenes}")
            lines.append(f"- 镜头角度数: {self.state.scenes.total_camera_angles}")
            
            if self.state.scenes.scenes:
                lines.append("\n### 场景列表")
                for i, scene in enumerate(self.state.scenes.scenes[:5], 1):
                    name = scene.get("name", f"场景 {i}")
                    location = scene.get("location", "")
                    angles_count = len(scene.get("camera_angles", []))
                    lines.append(f"{i}. **{name}** ({location}) - {angles_count} 个镜头角度")
                
                if len(self.state.scenes.scenes) > 5:
                    lines.append(f"... 还有 {len(self.state.scenes.scenes) - 5} 个场景")
        
        # 分镜头
        if self.state.shots:
            lines.append(f"\n## 🎞️ 分镜头")
            lines.append(f"- 分镜数: {self.state.shots.total_shots}")
            lines.append(f"- 总时长: {self.state.shots.total_duration_seconds:.1f} 秒")
            
            if self.state.shots.scenes_with_shots:
                lines.append("\n### 场景分镜概览")
                for i, scene in enumerate(self.state.shots.scenes_with_shots[:5], 1):
                    name = scene.get("name", f"场景 {i}")
                    shots = scene.get("shots", [])
                    lines.append(f"{i}. **{name}** - {len(shots)} 个分镜")
                
                if len(self.state.shots.scenes_with_shots) > 5:
                    lines.append(f"... 还有 {len(self.state.shots.scenes_with_shots) - 5} 个场景")
        
        # 兼容旧版 scene_shots
        elif self.state.scene_shots:
            lines.append(f"\n## 🎬 场景和分镜")
            lines.append(f"- 场景数: {self.state.scene_shots.total_scenes}")
            lines.append(f"- 分镜数: {self.state.scene_shots.total_shots}")
            
            if self.state.scene_shots.scenes:
                lines.append("\n### 场景列表")
                for i, scene in enumerate(self.state.scene_shots.scenes[:5], 1):
                    name = scene.get("name", f"场景 {i}")
                    location = scene.get("location", "")
                    shots_count = len(scene.get("shots", []))
                    lines.append(f"{i}. **{name}** ({location}) - {shots_count} 个分镜")
                
                if len(self.state.scene_shots.scenes) > 5:
                    lines.append(f"... 还有 {len(self.state.scene_shots.scenes) - 5} 个场景")
        
        # 风格锚点
        if self.state.style:
            lines.append(f"\n## 🎨 美术风格")
            lines.append(f"- 基础风格: {self.state.style.base_style}")
            lines.append(f"- 匹配风格: {self.state.style.matched_style_name}")
            lines.append(f"- 置信度: {self.state.style.confidence:.0%}")
            
            if self.state.style.lighting_style:
                lines.append(f"- 光影风格: {self.state.style.lighting_style}")
            
            if self.state.style.color_palette:
                lines.append(f"- 色彩方案: {', '.join(self.state.style.color_palette[:5])}")
            
            if self.state.style.style_prompt:
                lines.append(f"\n### 风格提示词")
                lines.append(f"```")
                lines.append(self.state.style.style_prompt[:200] + ("..." if len(self.state.style.style_prompt) > 200 else ""))
                lines.append(f"```")
        
        # 错误
        if self.state.errors:
            lines.append(f"\n## [WARN]️ 错误")
            for err in self.state.errors:
                lines.append(f"- {err}")
        
        lines.append("\n" + "=" * 60)
        
        return "\n".join(lines)
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_summary(self) -> Optional[Dict[str, Any]]:
        """获取项目概要"""
        return self.state.summary.to_dict() if self.state.summary else None
    
    def get_entities(self) -> Optional[Dict[str, Any]]:
        """获取实体列表"""
        return self.state.entities.to_dict() if self.state.entities else None
    
    def get_scene_shots(self) -> Optional[Dict[str, Any]]:
        """获取场景分镜"""
        return self.state.scene_shots.to_dict() if self.state.scene_shots else None
    
    def get_formatted_output(self) -> str:
        """获取格式化输出"""
        return self._generate_formatted_output()


# ============================================================================
# 便捷函数
# ============================================================================

def analyze_novel(
    project_id: str,
    model: str = None,
    verbose: bool = True,
    streaming: bool = False,
    on_token: Callable[[str], None] = None,
    on_screenplay_token: Callable[[str], None] = None,
    on_progress: Callable[[str, str, int], None] = None,
    on_log: Callable[[str], None] = None,
    save_to_db: bool = True,
) -> Dict[str, Any]:
    """
    分析小说项目（便捷函数）
    
    Args:
        project_id: 项目的 UUID
        model: 模型名称
        verbose: 是否输出日志
        streaming: 是否启用流式输出
        on_token: 流式输出时的通用 token 回调函数
        on_screenplay_token: 剧本改编时的 token 回调函数（用于流式显示剧本生成过程）
        on_progress: 进度回调函数
        on_log: 日志回调函数
        save_to_db: 是否保存到数据库
        
    Returns:
        分析结果
        
    使用示例:
        result = analyze_novel("xxx-xxx-xxx")
        print(result["summary"])       # 项目概要
        print(result["entities"])      # 实体列表
        print(result["scene_shots"])   # 场景分镜
        print(result["formatted_output"])  # 格式化报告
        
        # 流式输出剧本
        def print_screenplay(token):
            print(token, end="", flush=True)
        
        result = analyze_novel(
            "xxx-xxx-xxx",
            streaming=True,
            on_screenplay_token=print_screenplay
        )
    """
    orchestrator = NovelAnalyzerOrchestrator(
        model=model,
        verbose=verbose,
        streaming=streaming,
        on_token=on_token,
        on_screenplay_token=on_screenplay_token,
        on_progress=on_progress,
        on_log=on_log,
        save_to_db=save_to_db,
    )
    
    return orchestrator.run(project_id)


def analyze_novel_stream(
    project_id: str,
    model: str = None,
    verbose: bool = True,
    on_progress: Callable[[str, str, int], None] = None,
    on_log: Callable[[str], None] = None,
    save_to_db: bool = True,
) -> Generator[Dict[str, Any], None, None]:
    """
    流式分析小说项目（便捷函数）
    
    Args:
        project_id: 项目的 UUID
        model: 模型名称
        verbose: 是否输出日志（注意：流式模式下会自动禁用直接打印，改为通过事件输出）
        on_progress: 进度回调函数
        on_log: 日志回调函数
        save_to_db: 是否保存到数据库
        
    Yields:
        流式事件
        
    使用示例:
        for event in analyze_novel_stream("xxx-xxx-xxx"):
            if event["type"] == "progress":
                print(f"进度: {event['data']['progress']}%")
            elif event["type"] == "complete":
                print("分析完成")
                print(event["data"]["formatted_output"])
    """
    # 流式模式下禁用直接打印，避免重复输出
    # 日志会通过 "log" 类型的事件输出
    orchestrator = NovelAnalyzerOrchestrator(
        model=model,
        verbose=False,  # 禁用直接打印
        streaming=True,
        on_progress=on_progress,
        on_log=on_log,
        save_to_db=save_to_db,
    )
    
    for event in orchestrator.run_stream(project_id):
        yield event


async def analyze_novel_async(
    project_id: str,
    model: str = None,
    verbose: bool = True,
    save_to_db: bool = True,
) -> Dict[str, Any]:
    """
    异步分析小说项目（便捷函数）
    
    Args:
        project_id: 项目的 UUID
        model: 模型名称
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        
    Returns:
        分析结果
    """
    orchestrator = NovelAnalyzerOrchestrator(
        model=model,
        verbose=verbose,
        save_to_db=save_to_db,
    )
    
    return await orchestrator.run_async(project_id)


async def analyze_novel_stream_async(
    project_id: str,
    model: str = None,
    verbose: bool = True,
    save_to_db: bool = True,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    异步流式分析小说项目（便捷函数）
    
    Args:
        project_id: 项目的 UUID
        model: 模型名称
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        
    Yields:
        流式事件
    """
    orchestrator = NovelAnalyzerOrchestrator(
        model=model,
        verbose=verbose,
        streaming=True,
        save_to_db=save_to_db,
    )
    
    async for event in orchestrator.run_stream_async(project_id):
        yield event
