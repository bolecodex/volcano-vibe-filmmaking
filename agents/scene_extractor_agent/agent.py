# -*- coding: utf-8 -*-
"""
🎬 SceneExtractorAgent - 场景提取 Agent

从剧本（screenplay）中提取场景信息，生成场景 Prompt 和多角度镜头。
支持保存到数据库。

使用 LangChain v1 的 create_agent 模式，支持流式输出。

使用示例:
    from agents.scene_extractor_agent import create_scene_extractor_agent, run_agent_stream
    
    # 创建 Agent
    agent = create_scene_extractor_agent(project_id="your-project-uuid")
    
    # 非流式调用
    result = agent.invoke({
        "messages": [{"role": "user", "content": "从项目剧本中提取场景"}]
    })
    
    # 流式调用
    for chunk in run_agent_stream("从项目剧本中提取场景", agent=agent):
        print(chunk, end="", flush=True)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, Generator, List, Optional

from langchain_core.tools import tool

from core.config import LLMConfig, get_llm_config, create_llm

from agents.scene_extractor_agent.extractor import SceneExtractor
from agents.shared_models import (
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    PropInfo,
    ExtractedScene,
)


# ============================================================================
#                              全局状态管理（单例模式）
# ============================================================================

class SceneExtractorContext:
    """场景提取器上下文，用于工具间共享状态（单例模式）"""
    
    _instance: Optional["SceneExtractorContext"] = None
    
    def __init__(self):
        self.extractor: Optional[SceneExtractor] = None
        self.project_id: Optional[str] = None
        self._db_id: Optional[int] = None
        self.auto_save: bool = True
        self.verbose: bool = True
        self.messages: List[str] = []
        # 流式输出相关
        self.streaming: bool = False
        self.on_token: Optional[Callable[[str], None]] = None
    
    @classmethod
    def get_instance(cls) -> "SceneExtractorContext":
        """获取单例实例"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    @classmethod
    def reset(cls):
        """重置单例实例"""
        cls._instance = None
    
    def log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    def clear(self):
        """清空状态（不重置实例）"""
        self.extractor = None
        self.project_id = None
        self._db_id = None
        self.messages = []


def get_context() -> SceneExtractorContext:
    """获取全局上下文（保持向后兼容）"""
    return SceneExtractorContext.get_instance()


def init_context(
    project_id: Optional[str] = None,
    llm=None,
    verbose: bool = True,
    auto_save: bool = True,
    streaming: bool = False,
    on_token: Optional[Callable[[str], None]] = None,
) -> SceneExtractorContext:
    """初始化上下文"""
    ctx = SceneExtractorContext.get_instance()
    ctx.clear()
    ctx.project_id = project_id
    ctx.auto_save = auto_save
    ctx.verbose = verbose
    ctx.streaming = streaming
    ctx.on_token = on_token
    
    if llm is None:
        llm = create_llm()
    
    ctx.extractor = SceneExtractor(
        llm=llm,
        streaming=streaming,
        on_token=on_token,
    )
    
    return ctx


# ============================================================================
#                              工具定义
# ============================================================================

@tool
def load_screenplay_content(screenplay: str, source_file: Optional[str] = None) -> str:
    """
    加载剧本内容到提取器
    
    Args:
        screenplay: 剧本文本内容（Markdown 格式）
        source_file: 源文件路径（可选）
        
    Returns:
        加载结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化，请先调用初始化工具"
    
    result = ctx.extractor.load_screenplay(screenplay, source_file)
    if result.get("success"):
        ctx.log(f"✅ 已加载 {result['screenplay_length']} 字符的剧本")
        return f"✅ 成功加载剧本，共 {result['screenplay_length']} 字符"
    else:
        return f"❌ 加载失败: {result.get('error')}"


@tool
def load_screenplay_from_project(project_id: str) -> str:
    """
    从项目数据库加载剧本内容
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        加载结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    try:
        from backend.models.project_db import Project, get_project_database
        from backend.db_tools.base_tools import resolve_project_id, set_project_context
        
        result = resolve_project_id(project_id)
        if not result:
            return f"❌ 项目不存在: {project_id}"
        
        ctx._db_id = result[0]
        ctx.project_id = project_id
        set_project_context(project_id)
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            project = session.query(Project).filter(
                Project.id == ctx._db_id
            ).first()
            
            if not project:
                return f"❌ 项目不存在: {project_id}"
            
            if not project.screenplay:
                return "❌ 项目没有剧本内容 (screenplay 为空)，请先运行 ScreenplayAgent"
            
            ctx.extractor.load_screenplay(project.screenplay)
            ctx.log(f"✅ 已加载项目 [{project.name}] 的剧本，共 {len(project.screenplay)} 字符")
            
            return f"✅ 成功加载项目 [{project.name}] 的剧本，共 {len(project.screenplay)} 字符"
        finally:
            session.close()
            
    except ImportError as e:
        return f"❌ 无法导入数据库模块: {str(e)}"


@tool
def load_project_config(project_id: str) -> str:
    """
    从数据库加载项目配置（角色、风格、元数据、道具）
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        加载结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    ctx.project_id = project_id
    
    try:
        from backend.db_tools.base_tools import resolve_project_id, set_project_context
        result = resolve_project_id(project_id)
        if result:
            ctx._db_id = result[0]
            set_project_context(project_id)
        else:
            return f"❌ 项目不存在: {project_id}"
    except ImportError:
        return f"⚠️ 无法导入数据库工具，使用默认配置"
    
    loaded_items = []
    
    # 加载角色
    characters = _load_characters_from_db(ctx._db_id)
    if characters:
        ctx.extractor.set_characters(characters)
        loaded_items.append(f"{len(characters)} 个角色")
    
    # 加载风格
    style = _load_style_from_db(ctx._db_id)
    if style:
        ctx.extractor.set_style(style)
        loaded_items.append(f"风格: {style.base_style}")
    
    # 加载项目元数据
    meta = _load_project_meta_from_db(ctx._db_id)
    if meta:
        ctx.extractor.set_project_meta(meta)
        loaded_items.append("项目元数据")
    
    # 加载道具
    props = _load_props_from_db(ctx._db_id)
    if props:
        ctx.extractor.set_props(props)
        loaded_items.append(f"{len(props)} 个道具")
    
    if loaded_items:
        ctx.log(f"✅ 已加载项目配置: {', '.join(loaded_items)}")
        return f"✅ 成功加载项目配置:\n- " + "\n- ".join(loaded_items)
    else:
        return "⚠️ 项目配置为空"


@tool
def set_extraction_style(
    base_style: str,
    style_prompt: str,
    style_description: Optional[str] = None,
    negative_prompt: Optional[str] = None,
    lighting_style: Optional[str] = None,
) -> str:
    """
    手动设置提取风格
    
    Args:
        base_style: 基础风格名称，如 "动漫"、"写实"、"国风"
        style_prompt: 风格提示词
        style_description: 详细风格描述（可选）
        negative_prompt: 负向提示词（可选）
        lighting_style: 光影风格（可选）
        
    Returns:
        设置结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    style = StyleAnchorInfo(
        base_style=base_style,
        style_prompt=style_prompt,
        style_description=style_description,
        negative_prompt=negative_prompt,
        lighting_style=lighting_style,
    )
    ctx.extractor.set_style(style)
    ctx.log(f"✅ 已设置风格: {base_style}")
    return f"✅ 成功设置风格: {base_style}"


@tool
def extract_scenes_batch() -> str:
    """
    批量提取场景（一次完成所有步骤）
    
    适用于较短的剧本，效率更高。
    
    Returns:
        提取结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    if not ctx.extractor.state.is_loaded:
        return "❌ 错误：请先加载剧本内容"
    
    ctx.log("🔍 开始批量提取场景...")
    result = ctx.extractor.extract(batch_mode=True)
    
    if result.get("success"):
        msg = f"✅ 提取完成!\n"
        msg += f"- 场景数: {result['scenes_count']}\n"
        msg += f"- 镜头角度数: {result['total_camera_angles']}\n"
        msg += f"- 处理耗时: {result.get('processing_time_ms', 0)}ms"
        ctx.log(msg)
        return msg
    else:
        return f"❌ 提取失败: {result.get('error')}"


@tool
def extract_scenes_stepwise() -> str:
    """
    分步提取场景（适用于较长内容，可以逐步调试）
    
    执行步骤: 场景识别 → 场景分析 → Prompt生成 → 多角度镜头生成
    
    Returns:
        提取结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    if not ctx.extractor.state.is_loaded:
        return "❌ 错误：请先加载剧本内容"
    
    ctx.log("🔍 开始分步提取...")
    result = ctx.extractor.extract(batch_mode=False)
    
    if result.get("success"):
        msg = f"✅ 提取完成!\n"
        msg += f"- 场景数: {result['scenes_count']}\n"
        msg += f"- 镜头角度数: {result['total_camera_angles']}\n"
        msg += f"- 处理耗时: {result.get('processing_time_ms', 0)}ms"
        ctx.log(msg)
        return msg
    else:
        return f"❌ 提取失败: {result.get('error')}"


@tool
def save_scenes_to_db() -> str:
    """
    将提取的场景保存到数据库
    
    Returns:
        保存结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    if not ctx.project_id:
        return "❌ 错误：未设置项目 ID"
    
    if not ctx._db_id:
        try:
            from backend.db_tools.base_tools import resolve_project_id, set_project_context
            result = resolve_project_id(ctx.project_id)
            if result:
                ctx._db_id = result[0]
                set_project_context(ctx.project_id)
            else:
                return f"❌ 项目不存在: {ctx.project_id}"
        except ImportError:
            return "❌ 无法导入数据库工具"
    
    scenes = ctx.extractor.get_scenes()
    if not scenes:
        return "❌ 没有可保存的场景数据"
    
    saved_scenes = 0
    errors = []
    
    for scene in scenes:
        try:
            result = _save_scene(scene)
            if result.get("success"):
                saved_scenes += 1
                scene.db_scene_id = result.get("scene_id")
                scene.save_status = "saved"
                
                # 保存多角度镜头
                if scene.camera_angles:
                    _save_scene_camera_angles(scene)
            else:
                scene.save_status = "error"
                errors.append(f"场景 {scene.name}: {result.get('error')}")
        except Exception as e:
            scene.save_status = "error"
            errors.append(f"场景 {scene.name}: {str(e)}")
    
    msg = f"✅ 保存完成!\n- 场景: {saved_scenes}/{len(scenes)}"
    if errors:
        msg += f"\n⚠️ 错误 ({len(errors)} 条):\n- " + "\n- ".join(errors[:5])
    
    ctx.log(msg)
    return msg


@tool
def get_scenes_summary() -> str:
    """
    获取当前提取结果的摘要
    
    Returns:
        提取结果摘要
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    scenes = ctx.extractor.get_scenes()
    if not scenes:
        return "📝 尚未提取任何场景"
    
    output = ctx.extractor.format_output()
    return output


@tool
def get_scenes_json() -> str:
    """
    获取提取结果的 JSON 格式
    
    Returns:
        JSON 格式的提取结果
    """
    ctx = get_context()
    if not ctx.extractor:
        return '{"error": "提取器未初始化"}'
    
    result = ctx.extractor.get_result()
    return json.dumps(result.to_dict(), ensure_ascii=False, indent=2)


# ============================================================================
#                              数据库辅助函数
# ============================================================================

def _load_characters_from_db(db_id: int) -> List[CharacterInfo]:
    """从数据库加载角色列表"""
    try:
        from backend.models.project_db import Character, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            characters = session.query(Character).filter(
                Character.project_id == db_id,
                Character.is_visible == True
            ).all()
            
            result = []
            for char in characters:
                aliases = char.name_aliases if char.name_aliases else []
                result.append(CharacterInfo(
                    id=char.id,
                    name=char.name,
                    name_aliases=aliases,
                    gender=char.gender,
                    age=char.age,
                    role_type=char.role_type,
                    personality=char.personality,
                    appearance=char.appearance,
                    prompt=char.prompt,
                ))
            return result
        finally:
            session.close()
    except ImportError:
        return []


def _load_style_from_db(db_id: int) -> Optional[StyleAnchorInfo]:
    """从数据库加载项目风格设定"""
    try:
        from backend.models.project_db import StyleAnchor, StyleTemplate, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            anchor = session.query(StyleAnchor).filter(
                StyleAnchor.project_id == db_id
            ).first()
            
            if anchor:
                style_description = ""
                
                if anchor.template_id:
                    template = session.query(StyleTemplate).filter(
                        StyleTemplate.id == anchor.template_id
                    ).first()
                    if template and template.description:
                        style_description = template.description
                
                if not style_description:
                    if anchor.art_style:
                        style_description = anchor.art_style
                    elif anchor.base_style:
                        style_description = f"{anchor.base_style}风格"
                
                return StyleAnchorInfo(
                    base_style=anchor.base_style or "",
                    style_prompt=anchor.style_prompt or "",
                    style_description=style_description,
                    negative_prompt=anchor.negative_prompt or "",
                    lighting_style=anchor.lighting_style or "",
                    color_palette=anchor.color_palette,
                    reference_images=anchor.reference_images,
                )
        finally:
            session.close()
    except ImportError:
        pass
    
    return None


def _load_project_meta_from_db(db_id: int) -> Optional[ProjectMetaInfo]:
    """从数据库加载项目元数据"""
    try:
        from backend.models.project_db import ProjectMeta, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            meta = session.query(ProjectMeta).filter(
                ProjectMeta.project_id == db_id
            ).first()
            
            if meta:
                return ProjectMetaInfo(
                    genre=meta.genre,
                    era=meta.era,
                    tone=meta.tone,
                    world_setting=meta.world_setting,
                    synopsis=meta.synopsis,
                    default_aspect_ratio=meta.default_aspect_ratio or "16:9",
                )
        finally:
            session.close()
    except ImportError:
        pass
    
    return None


def _load_props_from_db(db_id: int) -> List[PropInfo]:
    """从数据库加载道具列表"""
    try:
        from backend.models.project_db import Prop, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            props = session.query(Prop).filter(
                Prop.project_id == db_id,
                Prop.is_visible == True
            ).all()
            
            result = []
            for prop in props:
                result.append(PropInfo(
                    id=prop.id,
                    name=prop.name,
                    category=prop.category,
                    significance=prop.significance or "normal",
                    description=prop.description,
                    prompt=prop.prompt,
                ))
            return result
        finally:
            session.close()
    except ImportError:
        return []


def _save_scene(scene: ExtractedScene) -> Dict[str, Any]:
    """保存单个场景"""
    try:
        from backend.db_tools.scene_tools import create_scene
        import re
        
        # 构建 extra_data 保存 scene_type 等字段
        extra_data = {}
        if scene.scene_type:
            extra_data["scene_type"] = scene.scene_type
        if scene.environment_elements:
            extra_data["environment_elements"] = scene.environment_elements
        if scene.spatial_structure:
            extra_data["spatial_structure"] = scene.spatial_structure
        if scene.lighting_description:
            extra_data["lighting_description"] = scene.lighting_description
        if scene.texture_quality:
            extra_data["texture_quality"] = scene.texture_quality
        
        extra_data_json = json.dumps(extra_data, ensure_ascii=False) if extra_data else ""
        
        result = create_scene.invoke({
            "name": scene.name,
            "scene_number": scene.scene_number,
            "location": scene.location or "",
            "time_period": scene.time_period or "",
            "time_of_day": scene.time_of_day or "",
            "weather": scene.weather or "",
            "atmosphere": scene.atmosphere or "",
            "description": scene.description or "",
            "source_text": scene.source_text or "",
            "prompt": scene.prompt or "",
            "extra_data_json": extra_data_json,
        })
        
        if "创建成功" in result:
            id_match = re.search(r'ID:\s*(\d+)', result)
            if id_match:
                return {"success": True, "scene_id": int(id_match.group(1))}
            return {"success": True, "scene_id": None}
        
        return {"success": False, "error": result}
        
    except Exception as e:
        return {"success": False, "error": str(e)}


def _save_scene_camera_angles(scene: ExtractedScene):
    """保存场景的多角度镜头"""
    if not scene.db_scene_id or not scene.camera_angles:
        return
    
    try:
        from backend.db_tools.scene_tools import batch_create_scene_camera_angles
        import json
        
        angles_data = [
            {
                "angle_index": angle.angle_index,
                "angle_name": angle.angle_name,
                "shot_type": angle.shot_type,
                "camera_position": angle.camera_position,
                "camera_height": angle.camera_height,
                "focal_length": angle.focal_length,
                "shooting_distance": angle.shooting_distance,
                "depth_of_field": angle.depth_of_field,
                "focus_point": angle.focus_point,
                "camera_angle_sentence": angle.camera_angle_sentence,
                "composition_description": angle.composition_description,
                "prompt": angle.prompt,
            }
            for angle in scene.camera_angles
        ]
        
        batch_create_scene_camera_angles.invoke({
            "scene_id": scene.db_scene_id,
            "angles_json": json.dumps(angles_data, ensure_ascii=False),
        })
    except Exception:
        pass


# ============================================================================
#                              Agent 创建 (LangChain v1 模式)
# ============================================================================

AGENT_SYSTEM_PROMPT = """你是一个专业的场景提取专家。你的任务是从剧本中提取场景信息，生成场景 Prompt 和多角度镜头设计。

## 你的能力

1. **加载剧本**: 可以从项目或直接文本加载剧本内容
2. **加载配置**: 可以从项目数据库加载角色、风格等配置
3. **提取场景**: 识别场景边界，分析场景环境信息
4. **生成 Prompt**: 为每个场景生成四段式绘图 Prompt
5. **多角度镜头**: 为每个场景设计 3-5 个拍摄角度
6. **保存结果**: 将提取结果保存到数据库

## 工作流程

对于场景提取任务，你应该：

1. 首先加载剧本内容（使用 load_screenplay_from_project 或 load_screenplay_content）
2. 如果有项目 ID，加载项目配置（使用 load_project_config）
3. 如果没有项目配置，可以手动设置风格
4. 执行提取（使用 extract_scenes_batch 或 extract_scenes_stepwise）
5. 查看结果摘要（使用 get_scenes_summary）
6. 如果需要保存，执行保存（使用 save_scenes_to_db）

## 注意事项

- 批量模式（extract_scenes_batch）适合较短剧本，效率高
- 分步模式（extract_scenes_stepwise）适合较长剧本，可逐步调试
- 场景图中不包含人物，只描绘纯粹的环境空间
- 保存前需要确保已设置项目 ID

你可以使用以下工具来完成场景提取任务:

1. load_screenplay_content - 直接加载剧本内容
2. load_screenplay_from_project - 从项目加载剧本
3. load_project_config - 加载项目配置
4. set_extraction_style - 设置提取风格
5. extract_scenes_batch - 批量提取场景
6. extract_scenes_stepwise - 分步提取场景
7. save_scenes_to_db - 保存场景到数据库
8. get_scenes_summary - 获取提取结果摘要
9. get_scenes_json - 获取 JSON 格式结果

回答时请简洁明了，重点展示提取结果。
"""

# 所有可用工具
SCENE_EXTRACTOR_TOOLS = [
    load_screenplay_content,
    load_screenplay_from_project,
    load_project_config,
    set_extraction_style,
    extract_scenes_batch,
    extract_scenes_stepwise,
    save_scenes_to_db,
    get_scenes_summary,
    get_scenes_json,
]


def create_scene_extractor_agent(
    project_id: Optional[str] = None,
    model: Any = None,
    llm_config: Optional[LLMConfig] = None,
    verbose: bool = True,
    streaming: bool = False,
    on_token: Optional[Callable[[str], None]] = None,
    auto_save: bool = True,
    include_db_tools: bool = True,
):
    """
    创建场景提取 Agent（LangChain v1 标准方法）
    
    Args:
        project_id: 项目 UUID（可选）
        model: LLM 模型实例（可选，默认使用全局配置）
        llm_config: LLM 配置对象（可选）
        verbose: 是否输出详细日志
        streaming: 是否启用流式输出
        on_token: 流式输出回调函数
        auto_save: 是否自动保存到数据库
        include_db_tools: 是否包含数据库操作工具
        
    Returns:
        LangChain Agent 实例
        
    使用示例:
        ```python
        from agents.scene_extractor_agent import create_scene_extractor_agent, run_agent_stream
        
        # 创建 Agent
        agent = create_scene_extractor_agent()
        
        # 非流式使用
        result = agent.invoke({
            "messages": [{"role": "user", "content": "从项目 xxx 提取场景"}]
        })
        
        # 流式使用
        for chunk in run_agent_stream("从项目 xxx 提取场景", agent=agent):
            print(chunk, end="", flush=True)
        ```
    """
    try:
        from langchain.agents import create_agent
    except ImportError as e:
        raise ImportError(
            "需要安装 langchain >= 1.0: pip install langchain"
        ) from e
    
    # 初始化上下文
    ctx = SceneExtractorContext.get_instance()
    ctx.project_id = project_id
    ctx.verbose = verbose
    ctx.messages = []
    ctx.streaming = streaming
    ctx.on_token = on_token
    ctx.auto_save = auto_save
    
    # 配置 LLM
    if model is not None:
        llm = model
    elif llm_config:
        if streaming:
            llm_config.streaming = True
        llm = llm_config.create_llm()
    else:
        config = get_llm_config()
        if streaming:
            config.streaming = True
        llm = config.create_llm()
    
    # 初始化提取器
    ctx.extractor = SceneExtractor(
        llm=llm,
        streaming=streaming,
        on_token=on_token,
    )
    
    # 定义工具列表
    tools = [
        load_screenplay_content,
        load_screenplay_from_project,
        load_project_config,
        set_extraction_style,
        extract_scenes_batch,
        extract_scenes_stepwise,
        get_scenes_summary,
        get_scenes_json,
    ]
    
    if include_db_tools:
        tools.append(save_scenes_to_db)
    
    # 创建 Agent
    agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=AGENT_SYSTEM_PROMPT,
    )
    
    if verbose:
        print("✅ SceneExtractorAgent 创建成功 (LangChain v1 模式)")
    
    return agent


def get_scene_extractor_tools() -> List:
    """
    获取场景提取工具列表（不创建 Agent）
    
    适用于需要将工具集成到其他 Agent 中的场景
    
    Returns:
        工具函数列表
    """
    return SCENE_EXTRACTOR_TOOLS.copy()


# ============================================================================
#                              流式输出函数
# ============================================================================

def run_agent_stream(
    query: str,
    agent=None,
    thread_id: Optional[str] = None,
    config: Optional[Dict] = None,
) -> Generator[str, None, None]:
    """
    流式运行 SceneExtractorAgent
    
    使用 stream_mode="messages" 流式输出 LLM tokens。
    
    Args:
        query: 用户查询
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID，用于维持多轮对话上下文（可选）
        config: 自定义配置（可选，会覆盖 thread_id）
        
    Yields:
        流式输出的内容块
        
    使用示例:
        ```python
        from agents.scene_extractor_agent import create_scene_extractor_agent, run_agent_stream
        
        agent = create_scene_extractor_agent()
        for chunk in run_agent_stream("从项目 xxx 提取场景", agent=agent):
            print(chunk, end="", flush=True)
        ```
    """
    if agent is None:
        agent = create_scene_extractor_agent(verbose=False)
    
    # 构建配置
    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}
    
    # 使用 stream_mode="messages" 来流式输出 LLM tokens
    for chunk, metadata in agent.stream(
        {"messages": [{"role": "user", "content": query}]},
        config=config,
        stream_mode="messages",
    ):
        # 只处理 AI 消息的内容
        if hasattr(chunk, 'content') and chunk.content:
            # 检查是否是 AI 消息节点
            if metadata.get("langgraph_node") in ["agent", "model"]:
                yield chunk.content


def run_agent(
    query: str,
    agent=None,
    thread_id: Optional[str] = None,
    config: Optional[Dict] = None,
) -> str:
    """
    非流式运行 SceneExtractorAgent
    
    Args:
        query: 用户查询
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID（可选）
        config: 自定义配置（可选）
        
    Returns:
        Agent 回复
        
    使用示例:
        ```python
        from agents.scene_extractor_agent import create_scene_extractor_agent, run_agent
        
        agent = create_scene_extractor_agent()
        response = run_agent("从项目 xxx 提取场景", agent=agent)
        print(response)
        ```
    """
    if agent is None:
        agent = create_scene_extractor_agent(verbose=False)
    
    # 构建配置
    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}
    
    result = agent.invoke(
        {"messages": [{"role": "user", "content": query}]},
        config=config
    )
    
    if "messages" in result:
        last_message = result["messages"][-1]
        if hasattr(last_message, "content"):
            return last_message.content
        return str(last_message)
    return str(result)


# ============================================================================
#                              便捷函数
# ============================================================================

def extract_scenes(
    screenplay: str,
    project_id: Optional[str] = None,
    model: Any = None,
    batch_mode: bool = True,
    verbose: bool = True,
    save_to_db: bool = False,
    streaming: bool = False,
    on_token: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """
    便捷函数：从剧本提取场景
    
    Args:
        screenplay: 剧本内容
        project_id: 项目 UUID（用于加载配置和保存结果）
        model: LLM 模型实例
        batch_mode: 是否使用批量模式
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        streaming: 是否启用流式输出
        on_token: 流式输出时的 token 回调函数
        
    Returns:
        提取结果字典
    """
    if model is None:
        model = create_llm()
    
    # 初始化上下文
    ctx = init_context(
        project_id=project_id,
        llm=model,
        verbose=verbose,
        streaming=streaming,
        on_token=on_token,
    )
    
    # 加载项目配置
    if project_id:
        try:
            from backend.db_tools.base_tools import resolve_project_id, set_project_context
            result = resolve_project_id(project_id)
            if result:
                ctx._db_id = result[0]
                set_project_context(project_id)
                
                characters = _load_characters_from_db(ctx._db_id)
                if characters:
                    ctx.extractor.set_characters(characters)
                
                style = _load_style_from_db(ctx._db_id)
                if style:
                    ctx.extractor.set_style(style)
                
                meta = _load_project_meta_from_db(ctx._db_id)
                if meta:
                    ctx.extractor.set_project_meta(meta)
                
                props = _load_props_from_db(ctx._db_id)
                if props:
                    ctx.extractor.set_props(props)
        except ImportError:
            pass
    
    # 加载剧本
    ctx.extractor.load_screenplay(screenplay)
    
    # 执行提取
    extract_result = ctx.extractor.extract(batch_mode=batch_mode)
    
    if not extract_result.get("success"):
        return extract_result
    
    # 获取完整结果
    full_result = ctx.extractor.get_result()
    
    # 保存到数据库
    if save_to_db and project_id and ctx._db_id:
        save_result = save_scenes_to_db.invoke({})
        full_result_dict = full_result.to_dict()
        full_result_dict["db_save_result"] = save_result
        return full_result_dict
    
    return full_result.to_dict()


def extract_scenes_from_project(
    project_id: str,
    model: Any = None,
    batch_mode: bool = True,
    verbose: bool = True,
    save_to_db: bool = True,
) -> Dict[str, Any]:
    """
    便捷函数：从项目提取场景（自动加载剧本和配置）
    
    Args:
        project_id: 项目 UUID
        model: LLM 模型实例
        batch_mode: 是否使用批量模式
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        
    Returns:
        提取结果字典
    """
    if model is None:
        model = create_llm()
    
    # 初始化上下文
    ctx = init_context(
        project_id=project_id,
        llm=model,
        verbose=verbose,
    )
    
    # 加载剧本
    load_result = load_screenplay_from_project.invoke({"project_id": project_id})
    if "❌" in load_result:
        return {"success": False, "error": load_result}
    
    # 加载配置
    load_project_config.invoke({"project_id": project_id})
    
    # 执行提取
    extract_result = ctx.extractor.extract(batch_mode=batch_mode)
    
    if not extract_result.get("success"):
        return extract_result
    
    # 获取完整结果
    full_result = ctx.extractor.get_result()
    
    # 保存到数据库
    if save_to_db:
        save_result = save_scenes_to_db.invoke({})
        full_result_dict = full_result.to_dict()
        full_result_dict["db_save_result"] = save_result
        return full_result_dict
    
    return full_result.to_dict()


# ============================================================================
#                              流式便捷函数
# ============================================================================

def extract_scenes_stream(
    screenplay: str,
    project_id: Optional[str] = None,
    model: Any = None,
    batch_mode: bool = True,
    verbose: bool = True,
) -> Generator[str, None, Dict[str, Any]]:
    """
    流式从剧本提取场景
    
    Args:
        screenplay: 剧本内容
        project_id: 项目 UUID（用于加载配置）
        model: LLM 模型实例
        batch_mode: 是否使用批量模式
        verbose: 是否输出日志
        
    Yields:
        流式输出的内容块
        
    Returns:
        最终返回结果字典 {"success": bool, "scenes": [...], ...}
        
    使用示例:
        ```python
        from agents.scene_extractor_agent import extract_scenes_stream
        
        result = None
        for chunk in extract_scenes_stream(screenplay_content):
            print(chunk, end="", flush=True)
            result = chunk  # 最后一个值是结果字典
        ```
    """
    from langchain_core.messages import HumanMessage, SystemMessage
    from agents.scene_extractor_agent.prompts import (
        SCENE_SYSTEM_PROMPT,
        BATCH_SCENE_EXTRACTION_PROMPT,
    )
    
    # 初始化上下文
    ctx = SceneExtractorContext.get_instance()
    ctx.verbose = verbose
    ctx.messages = []
    ctx.streaming = True
    
    result = {"success": False, "scenes": None}
    
    if model is None:
        model = create_llm()
    
    # 初始化提取器
    ctx.extractor = SceneExtractor(
        llm=model,
        streaming=True,
    )
    
    # 加载项目配置
    if project_id:
        ctx.project_id = project_id
        try:
            from backend.db_tools.base_tools import resolve_project_id, set_project_context
            db_result = resolve_project_id(project_id)
            if db_result:
                ctx._db_id = db_result[0]
                set_project_context(project_id)
                
                characters = _load_characters_from_db(ctx._db_id)
                if characters:
                    ctx.extractor.set_characters(characters)
                
                style = _load_style_from_db(ctx._db_id)
                if style:
                    ctx.extractor.set_style(style)
                
                meta = _load_project_meta_from_db(ctx._db_id)
                if meta:
                    ctx.extractor.set_project_meta(meta)
                
                props = _load_props_from_db(ctx._db_id)
                if props:
                    ctx.extractor.set_props(props)
        except ImportError:
            pass
    
    # 加载剧本
    ctx.extractor.load_screenplay(screenplay)
    
    ctx.log("🔍 开始流式提取场景...")
    
    # 获取项目上下文信息
    project_context = ctx.extractor._get_project_context()
    style_info = ctx.extractor._get_style_context()
    characters_json = ctx.extractor._get_characters_json()
    props_json = ctx.extractor._get_props_json()
    
    prompt = BATCH_SCENE_EXTRACTION_PROMPT.format(
        era=project_context["era"],
        genre=project_context["genre"],
        tone=project_context["tone"],
        world_setting=project_context["world_setting"],
        characters_json=characters_json,
        props_json=props_json,
        style_info=style_info,
        screenplay_content=screenplay[:60000] if len(screenplay) > 60000 else screenplay,
    )
    
    messages = [
        SystemMessage(content=SCENE_SYSTEM_PROMPT),
        HumanMessage(content=prompt),
    ]
    
    # 流式生成
    collected_content = []
    try:
        for chunk in model.stream(messages):
            if hasattr(chunk, 'content') and chunk.content:
                collected_content.append(chunk.content)
                yield chunk.content
        
        full_response = "".join(collected_content).strip()
        
        # 解析结果
        try:
            import json
            if "```json" in full_response:
                json_str = full_response.split("```json")[1].split("```")[0].strip()
            elif "```" in full_response:
                json_str = full_response.split("```")[1].split("```")[0].strip()
            else:
                json_str = full_response
            
            scenes_data = json.loads(json_str)
            if isinstance(scenes_data, dict) and "scenes" in scenes_data:
                scenes_data = scenes_data["scenes"]
            
            ctx.log(f"✅ 提取完成，共 {len(scenes_data)} 个场景")
            
            # 将解析的场景数据存储到 extractor 中，以便后续保存到数据库
            if ctx.extractor and scenes_data:
                from agents.shared_models import ExtractedScene, SceneCameraAngle
                ctx.extractor.state.scenes = []
                total_camera_angles = 0
                
                for scene_data in scenes_data:
                    # 处理多角度镜头
                    camera_angles = []
                    for angle_data in scene_data.get("camera_angles", []):
                        camera_angles.append(SceneCameraAngle(
                            angle_index=angle_data.get("angle_index", len(camera_angles)),
                            angle_name=angle_data.get("angle_name", ""),
                            shot_type=angle_data.get("shot_type", "wide"),
                            camera_position=angle_data.get("camera_position"),
                            camera_height=angle_data.get("camera_height"),
                            focal_length=angle_data.get("focal_length"),
                            shooting_distance=angle_data.get("shooting_distance"),
                            depth_of_field=angle_data.get("depth_of_field"),
                            focus_point=angle_data.get("focus_point"),
                            camera_angle_sentence=angle_data.get("camera_angle_sentence"),
                            composition_description=angle_data.get("composition_description"),
                            prompt=angle_data.get("prompt"),
                        ))
                    total_camera_angles += len(camera_angles)
                    
                    scene = ExtractedScene(
                        scene_number=scene_data.get("scene_number", len(ctx.extractor.state.scenes) + 1),
                        name=scene_data.get("name", f"场景 {len(ctx.extractor.state.scenes) + 1}"),
                        scene_type=scene_data.get("scene_type"),
                        location=scene_data.get("location"),
                        time_period=scene_data.get("time_period"),
                        time_of_day=scene_data.get("time_of_day"),
                        weather=scene_data.get("weather"),
                        atmosphere=scene_data.get("atmosphere"),
                        environment_elements=scene_data.get("environment_elements"),
                        spatial_structure=scene_data.get("spatial_structure"),
                        lighting_description=scene_data.get("lighting_description"),
                        texture_quality=scene_data.get("texture_quality"),
                        matched_props=scene_data.get("matched_props", []),
                        description=scene_data.get("description"),
                        prompt=scene_data.get("prompt"),
                        camera_angles=camera_angles,
                        appearing_character_ids=scene_data.get("appearing_character_ids", []),
                        source_text=scene_data.get("source_text"),
                    )
                    ctx.extractor.state.scenes.append(scene)
                
                # 更新 extractor 状态
                ctx.extractor.state.is_split = True
                ctx.extractor.state.is_analyzed = True
                ctx.extractor.state.is_prompts_generated = True
                ctx.extractor.state.is_camera_angles_generated = True
            
            result = {
                "success": True,
                "scenes": scenes_data,
                "scenes_count": len(scenes_data),
                "total_camera_angles": total_camera_angles if ctx.extractor else 0,
            }
        except json.JSONDecodeError as e:
            ctx.log(f"⚠️ JSON 解析失败: {str(e)}")
            ctx.log(f"   原始响应前200字符: {full_response[:200]}...")
            result = {
                "success": False,
                "error": f"JSON 解析失败: {str(e)}",
                "raw_response": full_response,
                "scenes_count": 0,
                "total_camera_angles": 0,
            }
    except Exception as e:
        ctx.log(f"❌ LLM 调用失败: {str(e)}")
        result = {
            "success": False, 
            "error": f"LLM 调用失败: {str(e)}",
            "scenes_count": 0,
            "total_camera_angles": 0,
        }
    
    return result


def extract_scenes_from_project_stream(
    project_id: str,
    model: Any = None,
    batch_mode: bool = True,
    verbose: bool = True,
) -> Generator[str, None, Dict[str, Any]]:
    """
    流式从项目提取场景
    
    Args:
        project_id: 项目 UUID
        model: LLM 模型实例
        batch_mode: 是否使用批量模式
        verbose: 是否输出日志
        
    Yields:
        流式输出的内容块
        
    Returns:
        最终返回结果字典
        
    使用示例:
        ```python
        from agents.scene_extractor_agent import extract_scenes_from_project_stream
        
        for chunk in extract_scenes_from_project_stream("project-uuid"):
            print(chunk, end="", flush=True)
        ```
    """
    # 先加载剧本
    ctx = SceneExtractorContext.get_instance()
    ctx.project_id = project_id
    ctx.verbose = verbose
    
    screenplay = None
    
    try:
        from backend.models.project_db import Project, get_project_database
        from backend.db_tools.base_tools import resolve_project_id, set_project_context
        
        result = resolve_project_id(project_id)
        if not result:
            yield ""  # 空 yield 确保这是一个生成器
            return {"success": False, "error": f"项目不存在: {project_id}"}
        
        ctx._db_id = result[0]
        set_project_context(project_id)
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            project = session.query(Project).filter(
                Project.id == ctx._db_id
            ).first()
            
            if not project:
                yield ""  # 空 yield 确保这是一个生成器
                return {"success": False, "error": f"项目不存在: {project_id}"}
            
            if not project.screenplay:
                yield ""  # 空 yield 确保这是一个生成器
                return {"success": False, "error": "项目没有剧本内容，请先运行 ScreenplayAgent"}
            
            screenplay = project.screenplay
        finally:
            session.close()
            
    except ImportError as e:
        yield ""  # 空 yield 确保这是一个生成器
        return {"success": False, "error": f"无法导入数据库模块: {str(e)}"}
    
    # 使用流式提取，委托给 extract_scenes_stream
    gen = extract_scenes_stream(
        screenplay=screenplay,
        project_id=project_id,
        model=model,
        batch_mode=batch_mode,
        verbose=verbose,
    )
    
    # 转发所有 yield 的内容
    result = None
    try:
        while True:
            chunk = next(gen)
            yield chunk
    except StopIteration as e:
        result = e.value if hasattr(e, 'value') and e.value else None
    
    # 如果没有获取到返回值，尝试从上下文获取场景信息
    if not result:
        if ctx.extractor and ctx.extractor.state.scenes:
            result = {
                "success": True,
                "scenes_count": len(ctx.extractor.state.scenes),
                "total_camera_angles": sum(len(s.camera_angles) for s in ctx.extractor.state.scenes),
            }
        else:
            result = {
                "success": False,
                "error": "未获取到提取结果",
                "scenes_count": 0,
                "total_camera_angles": 0,
            }
    
    return result

