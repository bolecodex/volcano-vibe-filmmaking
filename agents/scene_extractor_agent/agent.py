# -*- coding: utf-8 -*-
"""
🎬 SceneExtractorAgent - 场景提取 Agent

使用 LangGraph StateGraph + Send API 实现并行场景处理。

两阶段提取 + 并发处理：
1. Stage 1: 从剧本提取场景列表并保存到数据库
2. Stage 2: 并发生成多角度镜头并保存

使用示例:
    from agents.scene_extractor_agent import SceneExtractorAgent
    
    # 创建 Agent
    agent = SceneExtractorAgent(project_id="your-project-uuid")
    
    # 非流式执行
    result = agent.run(screenplay_content)
    
    # 流式执行
    for chunk in agent.run_stream(screenplay_content):
        print(chunk, end="", flush=True)
    
    # 便捷函数
    from agents.scene_extractor_agent import extract_scenes
    result = extract_scenes(screenplay, project_id)
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, Callable, Dict, Generator, List, Optional

from langsmith import traceable

from core.config import get_llm_config, create_llm, LLMConfig
from backend.db_tools.base_tools import set_project_context, resolve_project_id

from .graph import create_graph
from .nodes import set_llm, reset_llm, reset_llm_semaphore
from .state import SceneExtractionState
from .prompts import DEFAULT_STYLE_INFO


class SceneExtractorAgent:
    """
    场景提取主 Agent（编排器）
    
    使用 LangGraph StateGraph 协调两个阶段的处理：
    - Stage 1: 场景列表提取（单次 LLM 调用）
    - Stage 2: 多角度镜头生成（并发，使用 Send API）
    
    每个阶段完成后数据自动保存到数据库。
    
    使用示例:
        # 基本使用
        agent = SceneExtractorAgent(project_id="uuid")
        result = agent.run(screenplay)
        
        # 流式输出
        for chunk in agent.run_stream(screenplay):
            print(chunk, end="", flush=True)
        
        # 带回调
        agent = SceneExtractorAgent(
            project_id="uuid",
            on_progress=lambda phase, msg, pct: print(f"[{phase}] {pct}% - {msg}")
        )
    """
    
    def __init__(
        self,
        project_id: str,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        max_concurrent: int = 5,
        verbose: bool = True,
        # 回调函数
        on_progress: Optional[Callable[[str, str, int], None]] = None,
        on_phase_start: Optional[Callable[[str, str], None]] = None,
        on_phase_complete: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    ):
        """
        初始化编排器
        
        Args:
            project_id: 项目 UUID（必填）
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            max_concurrent: 多角度生成的并发数（默认5）
            verbose: 是否输出详细日志
            on_progress: 进度回调 (phase, message, progress_percent)
            on_phase_start: 阶段开始回调 (phase, description)
            on_phase_complete: 阶段完成回调 (phase, result)
        """
        self.project_id = project_id
        self.model = model
        self.max_concurrent = max_concurrent
        self.verbose = verbose
        
        # 回调函数
        self.on_progress = on_progress
        self.on_phase_start = on_phase_start
        self.on_phase_complete = on_phase_complete
        
        # LLM 配置
        if llm_config:
            self.llm_config = llm_config
        else:
            self.llm_config = get_llm_config()
            if model:
                self.llm_config.model = model
        
        # 验证项目存在
        result = resolve_project_id(project_id)
        if not result:
            raise ValueError(f"项目不存在: {project_id}")
        
        self._db_id = result[0]
        set_project_context(project_id)
        
        # 设置全局 LLM
        llm = self.llm_config.create_llm()
        set_llm(llm)
        
        # 创建 Graph
        self.graph = create_graph(checkpointer=False)
        
        if verbose:
            print(f"[OK] SceneExtractorAgent 初始化完成 (项目: {project_id})")
    
    def _emit_progress(self, phase: str, message: str, progress: int):
        """发送进度事件"""
        if self.on_progress:
            self.on_progress(phase, message, progress)
        if self.verbose:
            print(f"[{phase}] {progress}% - {message}")
    
    @traceable(name="scene_extractor.run")
    def run(self, screenplay: str) -> Dict[str, Any]:
        """
        执行完整的场景提取流程（非流式）
        
        Args:
            screenplay: 剧本内容
            
        Returns:
            提取结果
        """
        # 重置 LLM 调用信号量（确保每次分析任务开始时信号量是干净的）
        reset_llm_semaphore()
        
        self._emit_progress("init", "开始场景提取...", 0)
        
        if self.on_phase_start:
            self.on_phase_start("extraction", "从剧本提取场景")
        
        # 构建初始状态
        initial_state: SceneExtractionState = {
            "project_id": self.project_id,
            "screenplay": screenplay,
            "characters": [],
            "props": [],
            "style": {},
            "project_meta": {},
            "extracted_scenes": [],
            "camera_angle_results": [],
            "errors": [],
            "total_scenes": 0,
            "total_angles": 0,
            "final_result": {},
        }
        
        try:
            # 运行 Graph（使用异步调用以支持并行 LLM 请求）
            # 注意：max_concurrency 必须在 configurable 内才能正确控制并发
            config = {
                "recursion_limit": 100,
                "configurable": {
                    "thread_id": f"scene-extractor-{self.project_id}",
                    "max_concurrency": self.max_concurrent,
                }
            }
            
            # 使用异步执行以支持并行 worker
            result = asyncio.run(self.graph.ainvoke(initial_state, config=config))
            
            final_result = result.get("final_result", {})
            
            if self.on_phase_complete:
                self.on_phase_complete("extraction", final_result)
            
            self._emit_progress("complete", "场景提取完成", 100)
            
            return final_result
            
        except Exception as e:
            error_result = {
                "success": False,
                "error": str(e),
                "scene_ids": [],
                "scenes_count": 0,
                "total_angles": 0,
                "total_camera_angles": 0,
            }
            
            if self.verbose:
                print(f"❌ 场景提取失败: {e}")
            
            return error_result
    
    @traceable(name="scene_extractor.run_stream")
    def run_stream(self, screenplay: str) -> Generator[str, None, Dict[str, Any]]:
        """
        执行完整的场景提取流程（流式）
        
        Args:
            screenplay: 剧本内容
            
        Yields:
            流式输出的内容块
            
        Returns:
            最终结果
        """
        yield "=" * 60 + "\n"
        yield "🎬 场景提取开始\n"
        yield "=" * 60 + "\n\n"
        
        if self.on_phase_start:
            self.on_phase_start("extraction", "从剧本提取场景")
        
        # 构建初始状态
        initial_state: SceneExtractionState = {
            "project_id": self.project_id,
            "screenplay": screenplay,
            "characters": [],
            "props": [],
            "style": {},
            "project_meta": {},
            "extracted_scenes": [],
            "camera_angle_results": [],
            "errors": [],
            "total_scenes": 0,
            "total_angles": 0,
            "final_result": {},
        }
        
        final_result = {}
        
        try:
            # 运行 Graph（使用异步流式）
            # 注意：max_concurrency 必须在 configurable 内才能正确控制并发
            config = {
                "recursion_limit": 100,
                "configurable": {
                    "thread_id": f"scene-extractor-{self.project_id}",
                    "max_concurrency": self.max_concurrent,
                }
            }
            
            current_phase = ""
            
            # 使用线程和队列实现异步流式输出
            import queue
            import threading
            
            event_queue: queue.Queue = queue.Queue()
            error_holder = [None]
            
            def run_async_stream():
                async def _stream():
                    try:
                        async for event in self.graph.astream(
                            initial_state, config=config, stream_mode="updates"
                        ):
                            event_queue.put(("event", event))
                    except Exception as e:
                        error_holder[0] = e
                    finally:
                        event_queue.put(("done", None))
                
                asyncio.run(_stream())
            
            # 在后台线程中运行异步流
            stream_thread = threading.Thread(target=run_async_stream, daemon=True)
            stream_thread.start()
            
            # 从队列中消费事件
            while True:
                msg_type, event = event_queue.get()
                if msg_type == "done":
                    if error_holder[0]:
                        raise error_holder[0]
                    break
                
                # event is the actual event dict
                # 解析事件
                for node_name, node_output in event.items():
                    if node_name == "load_context":
                        yield "[QUEUE] 加载项目上下文...\n"
                        chars = node_output.get("characters", [])
                        props = node_output.get("props", [])
                        yield f"   角色: {len(chars)} 个\n"
                        yield f"   道具: {len(props)} 个\n\n"
                    
                    elif node_name == "extract_scenes":
                        yield "🔍 Stage 1: 提取场景列表...\n"
                        scenes = node_output.get("extracted_scenes", [])
                        errors = node_output.get("errors", [])
                        
                        if scenes:
                            yield f"   识别到 {len(scenes)} 个场景\n"
                            for scene in scenes:
                                yield f"   - 场景 {scene.scene_number}: {scene.name}\n"
                        
                        if errors:
                            for err in errors:
                                yield f"   [WARN]️ 错误: {err.error}\n"
                        
                        yield "\n"
                    
                    elif node_name == "save_scenes":
                        yield "[SAVE] 保存场景到数据库...\n"
                        scenes = node_output.get("extracted_scenes", [])
                        saved_count = len([s for s in scenes if s.db_scene_id])
                        yield f"   已保存 {saved_count} 个场景\n\n"
                    
                    elif node_name == "dispatch_workers":
                        # 分发节点完成，Stage 2 开始
                        yield "📷 Stage 2: 开始为每个场景生成镜头角度...\n"
                    
                    elif node_name == "camera_angle_worker":
                        results = node_output.get("camera_angle_results", [])
                        errors = node_output.get("errors", [])
                        
                        for result in results:
                            if result.success:
                                yield f"   📷 场景 {result.scene_number}: {len(result.angles)} 个镜头角度\n"
                            else:
                                yield f"   ❌ 场景 {result.scene_number}: {result.error}\n"
                        
                        for err in errors:
                            yield f"   ❌ 场景 {err.scene_number}: {err.error}\n"
                    
                    elif node_name == "aggregate_and_save":
                        yield "\n[SAVE] 保存镜头角度到数据库...\n"
                        final_result = node_output.get("final_result", {})
                        total_angles = final_result.get("total_angles", 0)
                        yield f"   共 {total_angles} 个镜头角度\n"
            
            # 输出最终结果
            yield "\n" + "=" * 60 + "\n"
            yield "🎬 提取完成\n"
            yield "=" * 60 + "\n"
            yield f"   场景数量: {final_result.get('scenes_count', 0)}\n"
            yield f"   镜头角度: {final_result.get('total_angles', 0)}\n"
            yield "=" * 60 + "\n"
            
            if self.on_phase_complete:
                self.on_phase_complete("extraction", final_result)
            
            return final_result
            
        except Exception as e:
            yield f"\n❌ 场景提取失败: {e}\n"
            
            return {
                "success": False,
                "error": str(e),
                "scene_ids": [],
                "scenes_count": 0,
                "total_angles": 0,
                "total_camera_angles": 0,
            }


# ============================================================================
#                              便捷函数
# ============================================================================

def extract_scenes(
    screenplay: str,
    project_id: str,
    model: Optional[str] = None,
    max_concurrent: int = 5,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    便捷函数：从剧本提取场景（LangGraph 版本）
    
    Args:
        screenplay: 剧本内容
        project_id: 项目 UUID
        model: 模型名称（可选）
        max_concurrent: 多角度生成的并发数
        verbose: 是否输出进度日志
        
    Returns:
        提取结果
        
    使用示例:
        from agents.scene_extractor_agent import extract_scenes
        
        result = extract_scenes(screenplay, "project-uuid")
        print(f"提取了 {result['scenes_count']} 个场景")
    """
    agent = SceneExtractorAgent(
        project_id=project_id,
        model=model,
        max_concurrent=max_concurrent,
        verbose=verbose,
    )
    return agent.run(screenplay)


def extract_scenes_stream(
    screenplay: str,
    project_id: str,
    model: Optional[str] = None,
    max_concurrent: int = 5,
    verbose: bool = False,
) -> Generator[str, None, Dict[str, Any]]:
    """
    便捷函数：流式从剧本提取场景
    
    Args:
        screenplay: 剧本内容
        project_id: 项目 UUID
        model: 模型名称（可选）
        max_concurrent: 多角度生成的并发数
        verbose: 是否输出详细日志
        
    Yields:
        流式输出的内容块
        
    Returns:
        最终结果
        
    使用示例:
        from agents.scene_extractor_agent import extract_scenes_stream
        
        for chunk in extract_scenes_stream(screenplay, "project-uuid"):
            print(chunk, end="", flush=True)
    """
    agent = SceneExtractorAgent(
        project_id=project_id,
        model=model,
        max_concurrent=max_concurrent,
        verbose=verbose,
    )
    return agent.run_stream(screenplay)


def extract_scenes_from_project(
    project_id: str,
    model: Optional[str] = None,
    max_concurrent: int = 5,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    便捷函数：从项目剧本提取场景
    
    自动从项目数据库加载剧本内容。
    
    Args:
        project_id: 项目 UUID
        model: 模型名称（可选）
        max_concurrent: 多角度生成的并发数
        verbose: 是否输出日志
        
    Returns:
        提取结果
    """
    try:
        from backend.models.project_db import Project, get_project_database
        
        result = resolve_project_id(project_id)
        if not result:
            return {"success": False, "error": f"项目不存在: {project_id}"}
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            project = session.query(Project).filter(Project.id == result[0]).first()
            if not project:
                return {"success": False, "error": f"项目不存在: {project_id}"}
            
            if not project.screenplay:
                return {"success": False, "error": "项目没有剧本内容，请先运行 ScreenplayAgent"}
            
            return extract_scenes(
                screenplay=project.screenplay,
                project_id=project_id,
                model=model,
                max_concurrent=max_concurrent,
                verbose=verbose,
            )
        finally:
            session.close()
            
    except ImportError as e:
        return {"success": False, "error": f"无法导入数据库模块: {e}"}


def extract_scenes_from_project_stream(
    project_id: str,
    model: Optional[str] = None,
    max_concurrent: int = 5,
    batch_mode: bool = False,
    verbose: bool = True,
) -> Generator[str, None, Dict[str, Any]]:
    """
    便捷函数：流式从项目剧本提取场景
    
    Args:
        project_id: 项目 UUID
        model: 模型名称（可选）
        max_concurrent: 多角度生成的并发数
        batch_mode: 是否批量模式（保留兼容性，当前未使用）
        verbose: 是否输出详细日志
        
    Yields:
        流式输出的内容块
        
    Returns:
        最终结果
    """
    try:
        from backend.models.project_db import Project, get_project_database
        
        result = resolve_project_id(project_id)
        if not result:
            yield "❌ 项目不存在\n"
            return {"success": False, "error": f"项目不存在: {project_id}"}
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            project = session.query(Project).filter(Project.id == result[0]).first()
            if not project:
                yield "❌ 项目不存在\n"
                return {"success": False, "error": f"项目不存在: {project_id}"}
            
            if not project.screenplay:
                yield "❌ 项目没有剧本内容\n"
                return {"success": False, "error": "项目没有剧本内容"}
            
            screenplay = project.screenplay
        finally:
            session.close()
        
        # 委托给流式提取
        gen = extract_scenes_stream(
            screenplay=screenplay,
            project_id=project_id,
            model=model,
            max_concurrent=max_concurrent,
            verbose=verbose,
        )
        
        result = None
        try:
            while True:
                chunk = next(gen)
                yield chunk
        except StopIteration as e:
            result = e.value if hasattr(e, 'value') else None
        
        return result or {"success": False, "error": "未获取到结果"}
            
    except ImportError as e:
        yield f"❌ 无法导入数据库模块: {e}\n"
        return {"success": False, "error": str(e)}
