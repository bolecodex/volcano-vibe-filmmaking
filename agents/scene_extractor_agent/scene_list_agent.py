# -*- coding: utf-8 -*-
"""
[QUEUE] 场景列表提取 Agent (Stage 1)

从剧本中识别场景，提取基础信息并保存到数据库。
使用 create_agent 创建，支持流式输出。
"""

from __future__ import annotations

import json
from typing import Any, Dict, Generator, List, Optional, Callable

from langchain.agents import create_agent
from langsmith import traceable

from core.config import get_llm_config, create_llm, LLMConfig
from backend.db_tools.base_tools import set_project_context, resolve_project_id
from backend.db_tools.scene_tools import clear_project_scenes

from .tools import SCENE_LIST_TOOLS
from .prompts import (
    SCENE_LIST_AGENT_SYSTEM_PROMPT,
    SCENE_LIST_TASK_PROMPT,
    get_style_info,
    DEFAULT_STYLE_INFO,
)



class SceneListAgent:
    """
    场景列表提取 Agent
    
    从剧本一次性提取所有场景的基础信息，保存到数据库。
    不生成多角度镜头（交给 Stage 2 处理）。
    
    使用示例:
        agent = SceneListAgent(project_id="your-project-uuid")
        result = agent.extract(screenplay_content)
        # result = {"success": True, "scene_ids": [1, 2, 3], ...}
        
        # 流式版本
        for chunk in agent.extract_stream(screenplay_content):
            print(chunk, end="", flush=True)
    """
    
    def __init__(
        self,
        project_id: str,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
    ):
        """
        初始化 Agent
        
        Args:
            project_id: 项目 UUID（必填）
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            verbose: 是否输出详细日志
        """
        self.project_id = project_id
        self.verbose = verbose
        self._db_id: Optional[int] = None
        
        # 验证项目并设置上下文
        result = resolve_project_id(project_id)
        if not result:
            raise ValueError(f"项目不存在: {project_id}")
        
        self._db_id = result[0]
        set_project_context(project_id)
        
        # 加载项目配置
        self._load_project_config()
        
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
            tools=SCENE_LIST_TOOLS,
            system_prompt=SCENE_LIST_AGENT_SYSTEM_PROMPT,
        )
        
        if verbose:
            print(f"[OK] SceneListAgent 初始化完成 (项目: {project_id})")
    
    def _load_project_config(self):
        """从数据库加载项目配置（角色、风格、道具等）"""
        self.project_context = {
            "era": "现代",
            "genre": "日常",
            "tone": "温馨",
            "world_setting": "",
        }
        self.characters_json = "[]"
        self.props_json = "[]"
        self.style_info = DEFAULT_STYLE_INFO
        
        if not self._db_id:
            return
        
        try:
            from backend.models.project_db import (
                Project, ProjectMeta, Character, Prop, 
                StyleAnchor, StyleTemplate, get_project_database
            )
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                # 加载项目元数据
                meta = session.query(ProjectMeta).filter(
                    ProjectMeta.project_id == self._db_id
                ).first()
                
                if meta:
                    self.project_context = {
                        "era": meta.era or "现代",
                        "genre": meta.genre or "日常",
                        "tone": meta.tone or "温馨",
                        "world_setting": f"世界观: {meta.world_setting}" if meta.world_setting else "",
                    }
                
                # 加载角色
                characters = session.query(Character).filter(
                    Character.project_id == self._db_id,
                    Character.is_visible == True
                ).all()
                
                if characters:
                    chars_data = []
                    for char in characters:
                        chars_data.append({
                            "id": char.id,
                            "name": char.name,
                            "aliases": char.name_aliases or [],
                            "gender": char.gender,
                            "role_type": char.role_type,
                            "appearance": char.appearance,
                        })
                    self.characters_json = json.dumps(chars_data, ensure_ascii=False, indent=2)
                
                # 加载道具
                props = session.query(Prop).filter(
                    Prop.project_id == self._db_id,
                    Prop.is_visible == True
                ).all()
                
                if props:
                    props_data = []
                    for prop in props:
                        props_data.append({
                            "id": prop.id,
                            "name": prop.name,
                            "category": prop.category,
                            "description": prop.description,
                        })
                    self.props_json = json.dumps(props_data, ensure_ascii=False, indent=2)
                
                # 加载风格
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
                
        except ImportError:
            if self.verbose:
                print("[WARN]️ 无法导入数据库模块，使用默认配置")
        except Exception as e:
            if self.verbose:
                print(f"[WARN]️ 加载项目配置失败: {e}")
    
    def _build_task_prompt(self, screenplay: str) -> str:
        """构建任务 Prompt"""
        return SCENE_LIST_TASK_PROMPT.format(
            era=self.project_context["era"],
            genre=self.project_context["genre"],
            tone=self.project_context["tone"],
            world_setting=self.project_context.get("world_setting", ""),
            characters_json=self.characters_json,
            props_json=self.props_json,
            style_info=self.style_info,
            screenplay_content=screenplay,
        )
    
    def _clear_old_scenes(self) -> Dict[str, Any]:
        """清理项目中的旧场景数据"""
        try:
            result_str = clear_project_scenes.invoke({})
            return json.loads(result_str)
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @traceable(name="scene_list_agent.extract")
    def extract(self, screenplay: str) -> Dict[str, Any]:
        """
        从剧本提取场景列表（非流式）
        
        Args:
            screenplay: 剧本内容
            
        Returns:
            提取结果 {"success": bool, "scene_ids": [int, ...], ...}
        """
        if self.verbose:
            print("[QUEUE] 开始提取场景列表...")
        
        # 清理旧场景数据
        clear_result = self._clear_old_scenes()
        if clear_result.get("deleted_scenes", 0) > 0:
            if self.verbose:
                print(f"   🧹 已清理 {clear_result['deleted_scenes']} 个旧场景")
        
        task_prompt = self._build_task_prompt(screenplay)
        
        try:
            result = self.agent.invoke({
                "messages": [{"role": "user", "content": task_prompt}]
            })
            
            # 解析结果，提取保存的场景 ID
            scene_ids, scene_infos = self._parse_result(result)
            
            if self.verbose:
                print(f"   [OK] 提取完成，共 {len(scene_ids)} 个场景已保存到数据库")
            
            return {
                "success": True,
                "scene_ids": scene_ids,
                "scene_infos": scene_infos,
                "scenes_count": len(scene_ids),
            }
            
        except Exception as e:
            if self.verbose:
                print(f"   ❌ 提取失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "scene_ids": [],
                "scenes_count": 0,
            }
    
    @traceable(name="scene_list_agent.extract_stream")
    def extract_stream(self, screenplay: str) -> Generator[str, None, Dict[str, Any]]:
        """
        从剧本提取场景列表（流式）
        
        Args:
            screenplay: 剧本内容
            
        Yields:
            流式输出的内容块
            
        Returns:
            最终结果 {"success": bool, "scene_ids": [int, ...], ...}
        """
        if self.verbose:
            yield "[QUEUE] 开始提取场景列表...\n\n"
        
        # 清理旧场景数据
        clear_result = self._clear_old_scenes()
        if clear_result.get("deleted_scenes", 0) > 0:
            yield f"   🧹 已清理 {clear_result['deleted_scenes']} 个旧场景\n"
        
        task_prompt = self._build_task_prompt(screenplay)
        
        scene_ids = []
        scene_infos = {}
        collected_messages = []
        
        try:
            # 使用 stream_mode="messages" 流式输出
            for chunk, metadata in self.agent.stream(
                {"messages": [{"role": "user", "content": task_prompt}]},
                stream_mode="messages",
            ):
                # 只处理 AI 消息的内容
                if hasattr(chunk, 'content') and chunk.content:
                    if metadata.get("langgraph_node") in ["agent", "model"]:
                        yield chunk.content
                
                # 收集完整消息用于解析结果
                collected_messages.append(chunk)
            
            # 从收集的消息中解析场景 ID
            scene_ids, scene_infos = self._parse_messages(collected_messages)
            
            if self.verbose:
                yield f"\n\n[OK] 提取完成，共 {len(scene_ids)} 个场景已保存到数据库\n"
            
            return {
                "success": True,
                "scene_ids": scene_ids,
                "scene_infos": scene_infos,
                "scenes_count": len(scene_ids),
            }
            
        except Exception as e:
            if self.verbose:
                yield f"\n\n❌ 提取失败: {e}\n"
            return {
                "success": False,
                "error": str(e),
                "scene_ids": [],
                "scenes_count": 0,
            }
    
    def _parse_result(self, result) -> tuple[List[int], Dict[int, Dict[str, Any]]]:
        """从 Agent 结果中解析场景 ID 列表和场景信息"""
        scene_ids = []
        scene_infos = {}
        
        if "messages" not in result:
            return scene_ids, scene_infos
        
        for msg in result["messages"]:
            # 检查工具调用结果
            if hasattr(msg, "content"):
                content = str(msg.content)
                if "scene_id" in content:
                    try:
                        data = json.loads(content)
                        if data.get("success") and "scene_id" in data:
                            scene_id = data["scene_id"]
                            if scene_id and scene_id not in scene_ids:
                                scene_ids.append(scene_id)
                                scene_infos[scene_id] = {
                                    "scene_number": data.get("scene_number"),
                                    "name": data.get("name"),
                                }
                    except (json.JSONDecodeError, TypeError):
                        pass
        
        return scene_ids, scene_infos
    
    def _parse_messages(self, messages) -> tuple[List[int], Dict[int, Dict[str, Any]]]:
        """从消息列表中解析场景 ID"""
        scene_ids = []
        scene_infos = {}
        
        for msg in messages:
            if hasattr(msg, "content"):
                content = str(msg.content)
                if "scene_id" in content:
                    try:
                        data = json.loads(content)
                        if data.get("success") and "scene_id" in data:
                            scene_id = data["scene_id"]
                            if scene_id and scene_id not in scene_ids:
                                scene_ids.append(scene_id)
                                scene_infos[scene_id] = {
                                    "scene_number": data.get("scene_number"),
                                    "name": data.get("name"),
                                }
                    except (json.JSONDecodeError, TypeError):
                        pass
        
        return scene_ids, scene_infos

