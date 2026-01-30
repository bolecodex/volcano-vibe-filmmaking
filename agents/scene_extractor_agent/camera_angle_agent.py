# -*- coding: utf-8 -*-
"""
📷 多角度镜头 Agent (Stage 2)

为单个场景生成多角度镜头，保存到数据库。
支持并发处理多个场景。
"""

from __future__ import annotations

import json
from typing import Any, Dict, Generator, List, Optional, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed

from langchain.agents import create_agent
from langsmith import traceable

from core.config import get_llm_config, create_llm, LLMConfig
from backend.db_tools.base_tools import set_project_context, get_db_session
from backend.db_tools.scene_tools import get_scene

from .tools import CAMERA_ANGLE_TOOLS
from .prompts import (
    CAMERA_ANGLE_AGENT_SYSTEM_PROMPT,
    CAMERA_ANGLE_TASK_PROMPT,
    DEFAULT_STYLE_INFO,
)


class CameraAngleAgent:
    """
    多角度镜头生成 Agent
    
    为单个场景生成 3-5 个镜头角度，保存到数据库。
    
    使用示例:
        agent = CameraAngleAgent(project_id="uuid", style_info="...")
        result = agent.generate(scene_id=1, scene_info={...})
    """
    
    def __init__(
        self,
        project_id: str,
        style_info: str = DEFAULT_STYLE_INFO,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = False,
    ):
        """
        初始化 Agent
        
        Args:
            project_id: 项目 UUID
            style_info: 风格描述
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            verbose: 是否输出日志
        """
        self.project_id = project_id
        self.style_info = style_info
        self.verbose = verbose
        
        set_project_context(project_id)
        
        # 配置 LLM
        if llm_config:
            self.llm_config = llm_config
        else:
            self.llm_config = get_llm_config()
            if model:
                self.llm_config.model = model
        
        self.llm = self.llm_config.create_llm()
        
        # 创建 Agent
        self.agent = create_agent(
            model=self.llm,
            tools=CAMERA_ANGLE_TOOLS,
            system_prompt=CAMERA_ANGLE_AGENT_SYSTEM_PROMPT,
        )
    
    def _build_task_prompt(self, scene_id: int, scene_info: Dict[str, Any]) -> str:
        """构建任务 Prompt"""
        matched_props = scene_info.get("matched_props", [])
        if isinstance(matched_props, list):
            matched_props_str = "、".join(matched_props) if matched_props else "无"
        else:
            matched_props_str = str(matched_props) if matched_props else "无"
        
        return CAMERA_ANGLE_TASK_PROMPT.format(
            scene_id=scene_id,
            scene_name=scene_info.get("name", "未知场景"),
            scene_type=scene_info.get("scene_type", "室内"),
            location=scene_info.get("location", ""),
            time_of_day=scene_info.get("time_of_day", ""),
            weather=scene_info.get("weather", ""),
            atmosphere=scene_info.get("atmosphere", ""),
            environment_elements=scene_info.get("environment_elements", ""),
            spatial_structure=scene_info.get("spatial_structure", ""),
            lighting_description=scene_info.get("lighting_description", ""),
            texture_quality=scene_info.get("texture_quality", ""),
            matched_props=matched_props_str,
            style_info=self.style_info,
        )
    
    @traceable(name="camera_angle_agent.generate")
    def generate(self, scene_id: int, scene_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        为场景生成多角度镜头（非流式）
        
        Args:
            scene_id: 场景数据库 ID
            scene_info: 场景信息字典
            
        Returns:
            生成结果 {"success": bool, "angles_count": int, ...}
        """
        task_prompt = self._build_task_prompt(scene_id, scene_info)
        
        try:
            result = self.agent.invoke({
                "messages": [{"role": "user", "content": task_prompt}]
            })
            
            angles_count = self._parse_angles_count(result)
            
            return {
                "success": True,
                "scene_id": scene_id,
                "angles_count": angles_count,
            }
            
        except Exception as e:
            return {
                "success": False,
                "scene_id": scene_id,
                "error": str(e),
                "angles_count": 0,
            }
    
    @traceable(name="camera_angle_agent.generate_stream")
    def generate_stream(
        self, 
        scene_id: int, 
        scene_info: Dict[str, Any]
    ) -> Generator[str, None, Dict[str, Any]]:
        """
        为场景生成多角度镜头（流式）
        
        Args:
            scene_id: 场景数据库 ID
            scene_info: 场景信息字典
            
        Yields:
            流式输出的内容块
            
        Returns:
            生成结果
        """
        task_prompt = self._build_task_prompt(scene_id, scene_info)
        angles_count = 0
        
        try:
            for chunk, metadata in self.agent.stream(
                {"messages": [{"role": "user", "content": task_prompt}]},
                stream_mode="messages",
            ):
                if hasattr(chunk, 'content') and chunk.content:
                    if metadata.get("langgraph_node") in ["agent", "model"]:
                        yield chunk.content
                    
                    # 尝试解析角度数量
                    content = str(chunk.content)
                    if "angles_count" in content:
                        try:
                            data = json.loads(content)
                            if data.get("success") and "angles_count" in data:
                                angles_count = data["angles_count"]
                        except:
                            pass
            
            return {
                "success": True,
                "scene_id": scene_id,
                "angles_count": angles_count,
            }
            
        except Exception as e:
            yield f"\n❌ 生成失败: {e}\n"
            return {
                "success": False,
                "scene_id": scene_id,
                "error": str(e),
                "angles_count": 0,
            }
    
    def _parse_angles_count(self, result) -> int:
        """从结果中解析生成的角度数量"""
        angles_count = 0
        
        if "messages" not in result:
            return angles_count
        
        for msg in result["messages"]:
            if hasattr(msg, "content"):
                content = str(msg.content)
                if "angles_count" in content:
                    try:
                        data = json.loads(content)
                        if data.get("success") and "angles_count" in data:
                            angles_count = data["angles_count"]
                    except:
                        pass
        
        return angles_count


class ConcurrentCameraAngleProcessor:
    """
    并发多角度镜头处理器
    
    使用线程池并发处理多个场景的镜头生成。
    
    使用示例:
        processor = ConcurrentCameraAngleProcessor(
            project_id="uuid",
            style_info="...",
            max_workers=5,
        )
        result = processor.process(scene_ids, scene_infos)
    """
    
    def __init__(
        self,
        project_id: str,
        style_info: str = DEFAULT_STYLE_INFO,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        max_workers: int = 5,
        verbose: bool = True,
    ):
        """
        初始化处理器
        
        Args:
            project_id: 项目 UUID
            style_info: 风格描述
            model: 模型名称
            llm_config: LLM 配置
            max_workers: 最大并发数
            verbose: 是否输出日志
        """
        self.project_id = project_id
        self.style_info = style_info
        self.model = model
        self.llm_config = llm_config
        self.max_workers = max_workers
        self.verbose = verbose
    
    def _create_agent(self) -> CameraAngleAgent:
        """创建一个新的 Agent 实例（每个线程独立）"""
        return CameraAngleAgent(
            project_id=self.project_id,
            style_info=self.style_info,
            model=self.model,
            llm_config=self.llm_config,
            verbose=False,
        )
    
    @traceable(name="concurrent_camera_processor.process")
    def process(
        self,
        scene_ids: List[int],
        scene_infos: Dict[int, Dict[str, Any]],
        on_complete: Optional[Callable[[int, int], None]] = None,
    ) -> Dict[str, Any]:
        """
        并发处理多个场景
        
        Args:
            scene_ids: 场景 ID 列表
            scene_infos: 场景信息字典 {scene_id: {...}}
            on_complete: 单个场景完成回调 (scene_id, angles_count)
            
        Returns:
            处理结果
        """
        if self.verbose:
            print(f"📷 开始并发生成多角度镜头 (并发数: {min(self.max_workers, len(scene_ids))})...")
        
        results = {}
        total_angles = 0
        errors = []
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(
                    self._process_single,
                    scene_id,
                    scene_infos.get(scene_id, {}),
                ): scene_id
                for scene_id in scene_ids
            }
            
            for future in as_completed(futures):
                scene_id = futures[future]
                try:
                    result = future.result()
                    results[scene_id] = result
                    angles_count = result.get("angles_count", 0)
                    total_angles += angles_count
                    
                    if on_complete:
                        on_complete(scene_id, angles_count)
                    
                    if self.verbose:
                        scene_name = scene_infos.get(scene_id, {}).get("name", f"场景{scene_id}")
                        print(f"   [OK] {scene_name}: {angles_count} 个镜头角度")
                        
                except Exception as e:
                    error_msg = f"场景 {scene_id} 处理失败: {e}"
                    errors.append(error_msg)
                    if self.verbose:
                        print(f"   ❌ {error_msg}")
                    results[scene_id] = {"success": False, "error": str(e)}
        
        if self.verbose:
            print(f"📷 全部完成，共生成 {total_angles} 个镜头角度")
        
        return {
            "success": len(errors) == 0,
            "scenes_processed": len(results),
            "total_angles": total_angles,
            "errors": errors,
            "details": results,
        }
    
    def _process_single(
        self, 
        scene_id: int, 
        scene_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """处理单个场景（在线程中执行）"""
        # 每个线程创建独立的 Agent 实例
        agent = self._create_agent()
        return agent.generate(scene_id, scene_info)


def get_scene_info_from_db(scene_id: int) -> Dict[str, Any]:
    """
    从数据库获取场景信息
    
    Args:
        scene_id: 场景 ID
        
    Returns:
        场景信息字典
    """
    try:
        from backend.models.project_db import Scene, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            scene = session.query(Scene).filter(Scene.id == scene_id).first()
            
            if not scene:
                return {}
            
            # 解析 extra_data
            extra_data = {}
            if scene.extra_data_json:
                try:
                    extra_data = json.loads(scene.extra_data_json)
                except:
                    pass
            
            return {
                "scene_id": scene.id,
                "scene_number": scene.scene_number,
                "name": scene.name,
                "scene_type": extra_data.get("scene_type", "室内"),
                "location": scene.location or "",
                "time_of_day": scene.time_of_day or "",
                "weather": scene.weather or "",
                "atmosphere": scene.atmosphere or "",
                "environment_elements": extra_data.get("environment_elements", ""),
                "spatial_structure": extra_data.get("spatial_structure", ""),
                "lighting_description": extra_data.get("lighting_description", ""),
                "texture_quality": extra_data.get("texture_quality", ""),
                "matched_props": extra_data.get("matched_props", []),
                "description": scene.description or "",
                "prompt": scene.prompt or "",
            }
        finally:
            session.close()
            
    except Exception as e:
        print(f"[WARN]️ 获取场景信息失败: {e}")
        return {}


def get_scene_infos_from_db(scene_ids: List[int]) -> Dict[int, Dict[str, Any]]:
    """
    批量从数据库获取场景信息
    
    Args:
        scene_ids: 场景 ID 列表
        
    Returns:
        {scene_id: scene_info, ...}
    """
    result = {}
    for scene_id in scene_ids:
        info = get_scene_info_from_db(scene_id)
        if info:
            result[scene_id] = info
    return result

