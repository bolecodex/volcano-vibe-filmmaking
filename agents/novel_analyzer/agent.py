"""
🤖 NovelAnalyzerOrchestrator - 小说分析编排 Agent (重构版)

协调 ProjectSummaryAgent、EntityExtractorAgent、SceneShotExtractorAgent 完成小说综合分析。

输入: 项目ID
输出:
- 故事梗概和元数据（风格、类型、时代等）
- 实体列表（角色 + 道具）
- 场景和分镜头

支持流式输出。
"""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Any, AsyncGenerator, Callable, Dict, Generator, List, Optional

from langsmith import traceable

from core.config import LLMConfig, get_llm_config

from .models import (
    AnalysisPhase,
    OrchestratorState,
    NovelAnalysisResult,
    SummaryResult,
    EntityResult,
    SceneShotResult,
    StyleResult,
)


class NovelAnalyzerOrchestrator:
    """
    小说分析编排 Agent (重构版)
    
    协调 ProjectSummaryAgent、EntityExtractorAgent、SceneShotExtractorAgent 完成综合分析。
    
    工作流程:
    1. Phase 1: ProjectSummaryAgent - 提取项目概要（名称、描述、类型、风格等）
    2. Phase 2: EntityExtractorAgent - 提取实体（角色、道具）
    3. Phase 3: SceneShotExtractorAgent - 提取场景和分镜头
    4. Phase 4: 聚合结果并格式化输出
    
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
            on_token: 流式输出时的 token 回调函数
            on_progress: 进度回调函数 (phase: str, message: str, progress: int) -> None
            on_log: 日志回调函数 (message: str) -> None
            on_phase_start: 阶段开始回调函数 (phase: str, message: str) -> None
            on_phase_complete: 阶段完成回调函数 (phase: str, result: dict) -> None
            save_to_db: 是否保存到数据库（默认 True）
        """
        self.verbose = verbose
        self.streaming = streaming
        self.on_token = on_token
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
        self._summary_agent = None
        self._entity_agent = None
        self._scene_shot_agent = None
        
        # 状态
        self.state = OrchestratorState()
        
        # 消息日志
        self.messages: List[str] = []
        
        # 当前项目ID
        self._current_project_id: Optional[str] = None
    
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
    
    @property
    def scene_shot_agent(self):
        """获取 SceneShotExtractor (延迟初始化)"""
        if self._scene_shot_agent is None:
            from agents.scene_shot_extractor_agent import extract_scenes
            # 返回函数引用，后续调用时使用
            self._scene_shot_agent = extract_scenes
        return self._scene_shot_agent
    
    def _reset_agents(self):
        """重置所有子 Agent"""
        self._summary_agent = None
        self._entity_agent = None
        self._scene_shot_agent = None
    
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
        
        try:
            # ============================================================
            # Phase 1: 项目概要分析
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE1_SUMMARY
            self._log("\n" + "-" * 40)
            self._log("📋 Phase 1: 项目概要分析")
            self._log("-" * 40)
            self._emit_phase_start("phase1", "开始分析项目概要")
            self._emit_progress("phase1", "开始分析项目概要", 5)
            
            summary_result = self._run_summary_agent(project_id)
            self.state.summary_result = summary_result
            
            if summary_result.get("success"):
                self._parse_summary_result(summary_result)
                self.state.phase_status["phase1"] = "completed"
                self._log("✅ Phase 1 完成")
                self._emit_progress("phase1", "概要分析完成", 25)
                
                # 推送 Phase 1 结果
                self._emit_phase_result("summary", {
                    "project": summary_result.get("project", {}),
                    "meta": summary_result.get("meta", {}),
                })
            else:
                self._log(f"⚠️ Phase 1 失败: {summary_result.get('error', '未知错误')}")
                self.state.errors.append(f"概要分析失败: {summary_result.get('error')}")
            
            # ============================================================
            # Phase 2: 风格提取
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE2_STYLE
            self._log("\n" + "-" * 40)
            self._log("🎨 Phase 2: 风格提取")
            self._log("-" * 40)
            self._emit_phase_start("phase2", "开始提取美术风格")
            self._emit_progress("phase2", "开始提取美术风格", 30)
            
            style_result = self._run_style_agent(project_id)
            self.state.style_result = style_result
            
            if style_result.get("success"):
                self._parse_style_result(style_result)
                self.state.phase_status["phase2"] = "completed"
                self._log("✅ Phase 2 完成")
                self._emit_progress("phase2", "风格提取完成", 40)
                
                # 推送 Phase 2 结果
                self._emit_phase_result("style", {
                    "base_style": style_result.get("base_style", ""),
                    "style_prompt": style_result.get("style_prompt", ""),
                    "matched_style_name": style_result.get("matched_style_name", ""),
                })
            else:
                self._log(f"⚠️ Phase 2 失败: {style_result.get('error', '未知错误')}")
                self.state.errors.append(f"风格提取失败: {style_result.get('error')}")
            
            # ============================================================
            # Phase 3: 实体提取
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE3_ENTITY
            self._log("\n" + "-" * 40)
            self._log("🎭 Phase 3: 实体提取")
            self._log("-" * 40)
            self._emit_phase_start("phase3", "开始提取角色和道具")
            self._emit_progress("phase3", "开始提取角色和道具", 45)
            
            entity_result = self._run_entity_agent(project_id)
            self.state.entity_result = entity_result
            
            if entity_result.get("success"):
                self._parse_entity_result(entity_result)
                self.state.phase_status["phase3"] = "completed"
                self._log("✅ Phase 3 完成")
                self._emit_progress("phase3", "实体提取完成", 65)
                
                # 推送 Phase 3 结果
                self._emit_phase_result("entities", {
                    "characters": entity_result.get("characters", []),
                    "items": entity_result.get("items", []),
                    "characters_count": entity_result.get("characters_count", 0),
                    "items_count": entity_result.get("items_count", 0),
                })
            else:
                self._log(f"⚠️ Phase 3 失败: {entity_result.get('error', '未知错误')}")
                self.state.errors.append(f"实体提取失败: {entity_result.get('error')}")
            
            # ============================================================
            # Phase 4: 场景和分镜提取
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE4_SCENE_SHOT
            self._log("\n" + "-" * 40)
            self._log("🎬 Phase 4: 场景和分镜提取")
            self._log("-" * 40)
            self._emit_phase_start("phase4", "开始提取场景和分镜")
            self._emit_progress("phase4", "开始提取场景和分镜", 70)
            
            scene_shot_result = self._run_scene_shot_agent(project_id)
            self.state.scene_shot_result = scene_shot_result
            
            if scene_shot_result.get("success"):
                self._parse_scene_shot_result(scene_shot_result)
                self.state.phase_status["phase4"] = "completed"
                self._log("✅ Phase 4 完成")
                self._emit_progress("phase4", "场景分镜提取完成", 90)
                
                # 推送 Phase 4 结果
                self._emit_phase_result("scenes", {
                    "scenes": scene_shot_result.get("scenes", []),
                    "total_scenes": scene_shot_result.get("metadata", {}).get("total_scenes", 0),
                    "total_shots": scene_shot_result.get("metadata", {}).get("total_shots", 0),
                })
            else:
                self._log(f"⚠️ Phase 4 失败: {scene_shot_result.get('error', '未知错误')}")
                self.state.errors.append(f"场景分镜提取失败: {scene_shot_result.get('error')}")
            
            # ============================================================
            # Phase 5: 聚合结果
            # ============================================================
            self.state.current_phase = AnalysisPhase.PHASE5_AGGREGATE
            self._log("\n" + "-" * 40)
            self._log("📦 Phase 5: 结果聚合")
            self._log("-" * 40)
            self._emit_progress("phase5", "聚合分析结果", 95)
            
            final_result = self._aggregate_all_results()
            
            self.state.phase_status["phase5"] = "completed"
            self.state.current_phase = AnalysisPhase.COMPLETED
            
            self._log("\n" + "=" * 60)
            self._log("✅ 分析完成!")
            self._log("=" * 60)
            self._emit_progress("completed", "分析完成", 100)
            
            return final_result
            
        except Exception as e:
            self.state.current_phase = AnalysisPhase.FAILED
            self.state.errors.append(str(e))
            self._log(f"\n❌ 分析失败: {str(e)}")
            import traceback
            traceback.print_exc()
            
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
            - type: 事件类型 (phase_start, progress, log, phase_complete, token, error, complete)
            - data: 事件数据
        """
        # 设置流式回调
        events: List[Dict[str, Any]] = []
        
        original_on_progress = self.on_progress
        original_on_log = self.on_log
        original_on_phase_start = self.on_phase_start
        original_on_phase_complete = self.on_phase_complete
        original_on_token = self.on_token
        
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
        
        # 替换回调
        self.on_progress = on_progress
        self.on_log = on_log
        self.on_phase_start = on_phase_start
        self.on_phase_complete = on_phase_complete
        self.on_token = on_token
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
    
    def _run_summary_agent(self, project_id: str) -> Dict[str, Any]:
        """执行 ProjectSummaryAgent"""
        self._log("   📋 正在分析项目概要...")
        try:
            result = self.summary_agent.run(
                project_id=project_id,
                save_to_db=self.save_to_db,
            )
            
            if result.get("success"):
                project = result.get("project", {})
                meta = result.get("meta", {})
                
                if project.get("name"):
                    self._log(f"   ✓ 识别到项目名称: {project.get('name')}")
                if meta.get("genre"):
                    self._log(f"   ✓ 识别到类型: {meta.get('genre')}")
                if meta.get("tone"):
                    self._log(f"   ✓ 识别到基调: {meta.get('tone')}")
            else:
                self._log(f"   ⚠️ 概要分析未成功: {result.get('error', '未知原因')}")
            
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
                self._log(f"   ✓ 提取到 {char_count} 个角色")
                self._log(f"   ✓ 提取到 {item_count} 个道具")
            else:
                self._log(f"   ⚠️ 实体提取未成功: {result.get('error', '未知原因')}")
            
            return result
            
        except Exception as e:
            self._log(f"   ❌ 实体提取失败: {str(e)}")
            self.state.errors.append(f"EntityExtractorAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def _run_scene_shot_agent(self, project_id: str) -> Dict[str, Any]:
        """执行 SceneShotExtractorAgent"""
        self._log("   🎬 正在提取场景和分镜...")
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
            
            # 调用场景分镜提取
            from agents.scene_shot_extractor_agent import extract_scenes
            
            result = extract_scenes(
                novel_content=content,
                project_id=project_id,
                batch_mode=True,
                verbose=self.verbose,
                save_to_db=self.save_to_db,
                streaming=self.streaming,
                on_token=self.on_token,
            )
            
            if result.get("success"):
                metadata = result.get("metadata", {})
                self._log(f"   ✓ 提取到 {metadata.get('total_scenes', 0)} 个场景")
                self._log(f"   ✓ 提取到 {metadata.get('total_shots', 0)} 个分镜")
            else:
                self._log(f"   ⚠️ 场景分镜提取未成功: {result.get('error', '未知原因')}")
            
            return result
            
        except Exception as e:
            self._log(f"   ❌ 场景分镜提取失败: {str(e)}")
            self.state.errors.append(f"SceneShotExtractorAgent 失败: {str(e)}")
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
                
                self._log(f"   ✓ 匹配到风格: {style_name}")
                self._log(f"   ✓ 置信度: {confidence:.0%}")
                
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
                self._log(f"   ⚠️ 风格提取未成功: {result.get('error', '未知原因')}")
                return result
            
        except Exception as e:
            self._log(f"   ❌ 风格提取失败: {str(e)}")
            self.state.errors.append(f"StylePromptAgent 失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # 结果解析
    # ========================================================================
    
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
        
        self._log(f"   📋 项目名称: {self.state.summary.name}")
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
    
    def _parse_scene_shot_result(self, result: Dict[str, Any]):
        """解析 SceneShotExtractorAgent 结果"""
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
        
        # 构建最终结果
        result = NovelAnalysisResult(
            success=len(self.state.errors) == 0,
            project_id=self._current_project_id,
            summary=self.state.summary.to_dict() if self.state.summary else None,
            entities=self.state.entities.to_dict() if self.state.entities else None,
            scene_shots=self.state.scene_shots.to_dict() if self.state.scene_shots else None,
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
        
        # 项目概要
        if self.state.summary:
            lines.append(f"\n## 📋 项目概要")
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
        
        # 场景分镜
        if self.state.scene_shots:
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
            lines.append(f"\n## ⚠️ 错误")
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
        on_token: 流式输出时的 token 回调函数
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
    """
    orchestrator = NovelAnalyzerOrchestrator(
        model=model,
        verbose=verbose,
        streaming=streaming,
        on_token=on_token,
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
