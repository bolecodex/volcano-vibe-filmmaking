# -*- coding: utf-8 -*-
"""
🎬 SceneExtractorAgent - 场景提取 Agent

两阶段提取 + 并发处理：
1. Stage 1: SceneListAgent - 从剧本提取场景列表并保存到数据库
2. Stage 2: CameraAngleAgent × N - 并发生成多角度镜头并保存

遵循 OrchestratorAgent 模式，支持流式输出。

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

import json
from typing import Any, Callable, Dict, Generator, List, Optional

from langsmith import traceable

from core.config import get_llm_config, create_llm, LLMConfig
from backend.db_tools.base_tools import set_project_context, resolve_project_id

from .scene_list_agent import SceneListAgent
from .camera_angle_agent import (
    ConcurrentCameraAngleProcessor,
    get_scene_infos_from_db,
)
from .prompts import DEFAULT_STYLE_INFO


class SceneExtractorAgent:
    """
    场景提取主 Agent（编排器）
    
    协调两个阶段的处理：
    - Stage 1: 场景列表提取（串行，使用 SceneListAgent）
    - Stage 2: 多角度镜头生成（并发，使用 CameraAngleAgent × N）
    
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
        
        # 加载风格配置
        self._load_style_config()
        
        if verbose:
            print(f"✅ SceneExtractorAgent 初始化完成 (项目: {project_id})")
    
    def _load_style_config(self):
        """加载项目风格配置"""
        self.style_info = DEFAULT_STYLE_INFO
        
        try:
            from backend.models.project_db import StyleAnchor, get_project_database
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                anchor = session.query(StyleAnchor).filter(
                    StyleAnchor.project_id == self._db_id
                ).first()
                
                if anchor:
                    style_info = f"风格名称: {anchor.base_style or '自定义风格'}\n"
                    
                    # 构建 style_description：优先使用 art_style，其次 style_prompt
                    if anchor.art_style:
                        style_info += f"style_description: {anchor.art_style}\n"
                    elif anchor.style_prompt:
                        style_info += f"style_description: {anchor.style_prompt}\n"
                    
                    if anchor.style_prompt:
                        style_info += f"提示词: {anchor.style_prompt}\n"
                    if anchor.negative_prompt:
                        style_info += f"负向提示词: {anchor.negative_prompt}\n"
                    if anchor.lighting_style:
                        style_info += f"光影风格: {anchor.lighting_style}\n"
                    
                    self.style_info = style_info
            finally:
                session.close()
        except:
            pass
    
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
        results = {
            "success": False,
            "scene_ids": [],
            "scenes_count": 0,
            "total_angles": 0,
            "total_camera_angles": 0,  # 兼容旧 API
        }
        
        # ========== Stage 1: 场景列表提取 ==========
        self._emit_progress("stage1", "开始提取场景列表...", 0)
        
        if self.on_phase_start:
            self.on_phase_start("stage1", "从剧本提取场景列表")
        
        scene_list_agent = SceneListAgent(
            project_id=self.project_id,
            model=self.model,
            llm_config=self.llm_config,
            verbose=self.verbose,
        )
        
        stage1_result = scene_list_agent.extract(screenplay)
        
        if not stage1_result.get("success"):
            results["error"] = stage1_result.get("error", "场景提取失败")
            return results
        
        scene_ids = stage1_result.get("scene_ids", [])
        results["scene_ids"] = scene_ids
        results["scenes_count"] = len(scene_ids)
        
        if self.on_phase_complete:
            self.on_phase_complete("stage1", stage1_result)
        
        self._emit_progress("stage1", f"完成，共 {len(scene_ids)} 个场景", 50)
        
        if not scene_ids:
            results["success"] = True
            results["message"] = "未识别到场景"
            return results
        
        # ========== Stage 2: 并发生成多角度镜头 ==========
        self._emit_progress("stage2", "开始生成多角度镜头...", 50)
        
        if self.on_phase_start:
            self.on_phase_start("stage2", "并发生成多角度镜头")
        
        # 从数据库获取完整的场景信息
        scene_infos = get_scene_infos_from_db(scene_ids)
        
        processor = ConcurrentCameraAngleProcessor(
            project_id=self.project_id,
            style_info=self.style_info,
            model=self.model,
            llm_config=self.llm_config,
            max_workers=self.max_concurrent,
            verbose=self.verbose,
        )
        
        stage2_result = processor.process(
            scene_ids=scene_ids,
            scene_infos=scene_infos,
        )
        
        results["total_angles"] = stage2_result.get("total_angles", 0)
        results["total_camera_angles"] = results["total_angles"]  # 兼容旧 API
        
        if self.on_phase_complete:
            self.on_phase_complete("stage2", stage2_result)
        
        self._emit_progress("stage2", "完成", 100)
        
        results["success"] = True
        return results
    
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
        results = {
            "success": False,
            "scene_ids": [],
            "scenes_count": 0,
            "total_angles": 0,
            "total_camera_angles": 0,  # 兼容旧 API
        }
        
        # ========== Stage 1: 场景列表提取 ==========
        yield "=" * 60 + "\n"
        yield "📋 Stage 1: 场景列表提取\n"
        yield "=" * 60 + "\n\n"
        
        if self.on_phase_start:
            self.on_phase_start("stage1", "从剧本提取场景列表")
        
        scene_list_agent = SceneListAgent(
            project_id=self.project_id,
            model=self.model,
            llm_config=self.llm_config,
            verbose=False,  # 流式模式下关闭 verbose
        )
        
        # 流式提取场景列表
        stage1_result = None
        try:
            gen = scene_list_agent.extract_stream(screenplay)
            while True:
                try:
                    chunk = next(gen)
                    yield chunk
                except StopIteration as e:
                    stage1_result = e.value if hasattr(e, 'value') else None
                    break
        except Exception as e:
            yield f"\n❌ 场景提取失败: {e}\n"
            results["error"] = str(e)
            return results
        
        if not stage1_result:
            stage1_result = {"success": False, "scene_ids": []}
        
        if not stage1_result.get("success"):
            results["error"] = stage1_result.get("error", "场景提取失败")
            return results
        
        scene_ids = stage1_result.get("scene_ids", [])
        results["scene_ids"] = scene_ids
        results["scenes_count"] = len(scene_ids)
        
        if self.on_phase_complete:
            self.on_phase_complete("stage1", stage1_result)
        
        yield f"\n✅ Stage 1 完成: {len(scene_ids)} 个场景已保存\n"
        
        if not scene_ids:
            results["success"] = True
            results["message"] = "未识别到场景"
            return results
        
        # ========== Stage 2: 并发生成多角度镜头 ==========
        yield "\n" + "=" * 60 + "\n"
        yield "📷 Stage 2: 多角度镜头生成\n"
        yield "=" * 60 + "\n\n"
        
        if self.on_phase_start:
            self.on_phase_start("stage2", "并发生成多角度镜头")
        
        # 从数据库获取完整的场景信息
        scene_infos = get_scene_infos_from_db(scene_ids)
        
        yield f"准备并发处理 {len(scene_ids)} 个场景 (并发数: {min(self.max_concurrent, len(scene_ids))})\n\n"
        
        # 并发处理（非流式，因为是多线程）
        processor = ConcurrentCameraAngleProcessor(
            project_id=self.project_id,
            style_info=self.style_info,
            model=self.model,
            llm_config=self.llm_config,
            max_workers=self.max_concurrent,
            verbose=False,
        )
        
        # 使用回调输出进度
        def on_scene_complete(scene_id: int, angles_count: int):
            pass  # 无法在生成器内部 yield
        
        stage2_result = processor.process(
            scene_ids=scene_ids,
            scene_infos=scene_infos,
            on_complete=on_scene_complete,
        )
        
        # 输出结果
        for scene_id, detail in stage2_result.get("details", {}).items():
            scene_name = scene_infos.get(scene_id, {}).get("name", f"场景{scene_id}")
            if detail.get("success"):
                angles_count = detail.get("angles_count", 0)
                yield f"   ✅ {scene_name}: {angles_count} 个镜头角度\n"
            else:
                yield f"   ❌ {scene_name}: {detail.get('error', '失败')}\n"
        
        results["total_angles"] = stage2_result.get("total_angles", 0)
        results["total_camera_angles"] = results["total_angles"]  # 兼容旧 API
        
        if self.on_phase_complete:
            self.on_phase_complete("stage2", stage2_result)
        
        yield f"\n✅ Stage 2 完成: 共生成 {results['total_angles']} 个镜头角度\n"
        
        # 最终汇总
        yield "\n" + "=" * 60 + "\n"
        yield "🎬 提取完成\n"
        yield "=" * 60 + "\n"
        yield f"   场景数量: {results['scenes_count']}\n"
        yield f"   镜头角度: {results['total_angles']}\n"
        yield "=" * 60 + "\n"
        
        results["success"] = True
        return results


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
    便捷函数：从剧本提取场景（两阶段 + 并发 + 自动保存数据库）
    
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
