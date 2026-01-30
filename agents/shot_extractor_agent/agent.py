# -*- coding: utf-8 -*-
"""
🎞️ ShotExtractorAgent - 分镜提取 Agent

从场景数据中提取分镜序列，生成分镜 Prompt。
支持保存到数据库。

使用 LangChain v1 的 create_agent 模式，支持流式输出。

使用示例:
    from agents.shot_extractor_agent import create_shot_extractor_agent, run_agent_stream
    
    # 创建 Agent
    agent = create_shot_extractor_agent(project_id="your-project-uuid")
    
    # 非流式调用
    result = agent.invoke({
        "messages": [{"role": "user", "content": "从项目场景中提取分镜"}]
    })
    
    # 流式调用
    for chunk in run_agent_stream("从项目场景中提取分镜", agent=agent):
        print(chunk, end="", flush=True)
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, Generator, List, Optional

from langchain_core.tools import tool

from core.config import LLMConfig, get_llm_config, create_llm

from agents.shot_extractor_agent.extractor import ShotExtractor
from agents.shared_models import (
    CharacterInfo,
    StyleAnchorInfo,
    PropInfo,
    ExtractedScene,
    ExtractedShot,
    ShotExtractionOptions,
)


# ============================================================================
#                              全局状态管理（单例模式）
# ============================================================================

class ShotExtractorContext:
    """分镜提取器上下文，用于工具间共享状态（单例模式）"""
    
    _instance: Optional["ShotExtractorContext"] = None
    
    def __init__(self):
        self.extractor: Optional[ShotExtractor] = None
        self.project_id: Optional[str] = None
        self._db_id: Optional[int] = None
        self.auto_save: bool = True
        self.verbose: bool = True
        self.messages: List[str] = []
        # 流式输出相关
        self.streaming: bool = False
        self.on_token: Optional[Callable[[str], None]] = None
    
    @classmethod
    def get_instance(cls) -> "ShotExtractorContext":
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


def get_context() -> ShotExtractorContext:
    """获取全局上下文（保持向后兼容）"""
    return ShotExtractorContext.get_instance()


def init_context(
    project_id: Optional[str] = None,
    llm=None,
    verbose: bool = True,
    auto_save: bool = True,
    streaming: bool = False,
    on_token: Optional[Callable[[str], None]] = None,
) -> ShotExtractorContext:
    """初始化上下文"""
    ctx = ShotExtractorContext.get_instance()
    ctx.clear()
    ctx.project_id = project_id
    ctx.auto_save = auto_save
    ctx.verbose = verbose
    ctx.streaming = streaming
    ctx.on_token = on_token
    
    if llm is None:
        llm = create_llm()
    
    ctx.extractor = ShotExtractor(
        llm=llm,
        streaming=streaming,
        on_token=on_token,
    )
    
    return ctx


# ============================================================================
#                              工具定义
# ============================================================================

@tool
def load_scenes_data(scenes_json: str) -> str:
    """
    加载场景数据（JSON 格式）
    
    Args:
        scenes_json: 场景列表 JSON，格式为 [{"scene_number": 1, "name": "场景名", ...}, ...]
        
    Returns:
        加载结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    try:
        from agents.json_utils import parse_json_safely
        scenes_data, parse_error = parse_json_safely(scenes_json, default=None, repair=True)
        if scenes_data is None:
            return f"❌ JSON 解析失败: {parse_error}"
        
        result = ctx.extractor.load_scenes_from_dict(scenes_data)
        if result.get("success"):
            ctx.log(f"[OK] 已加载 {result['scenes_count']} 个场景")
            return f"[OK] 成功加载 {result['scenes_count']} 个场景"
        else:
            return f"❌ 加载失败: {result.get('error')}"
    except Exception as e:
        return f"❌ 处理失败: {str(e)}"


@tool
def load_scenes_from_db(project_id: str) -> str:
    """
    从数据库加载项目的场景
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        加载结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    try:
        from backend.db_tools.base_tools import resolve_project_id, set_project_context
        from backend.models.project_db import Scene, SceneCameraAngle, get_project_database
        from agents.shared_models import SceneCameraAngle as SceneCameraAngleModel
        
        result = resolve_project_id(project_id)
        if not result:
            return f"❌ 项目不存在: {project_id}"
        
        ctx._db_id = result[0]
        ctx.project_id = project_id
        set_project_context(project_id)
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            scenes = session.query(Scene).filter(
                Scene.project_id == ctx._db_id
            ).order_by(Scene.scene_number).all()
            
            if not scenes:
                return "❌ 项目没有场景数据，请先运行 SceneExtractorAgent"
            
            scenes_list = []
            total_angles = 0
            for scene in scenes:
                # 从 extra_data 中获取 scene_type（数据库模型中没有这个字段）
                extra_data = scene.extra_data or {}
                scene_type = extra_data.get("scene_type") if extra_data else None
                
                # 加载场景的多角度信息
                camera_angles = []
                angles_db = session.query(SceneCameraAngle).filter(
                    SceneCameraAngle.scene_id == scene.id
                ).order_by(SceneCameraAngle.angle_index).all()
                
                for angle in angles_db:
                    camera_angles.append(SceneCameraAngleModel(
                        id=angle.id,  # 数据库主键，用于分镜匹配
                        angle_index=angle.angle_index,
                        angle_name=angle.angle_name or "",
                        shot_type=angle.shot_type or "wide",
                        camera_position=angle.camera_position,
                        camera_height=angle.camera_height,
                        focal_length=angle.focal_length,
                        depth_of_field=angle.depth_of_field,
                        composition_description=angle.composition_description,
                        prompt=angle.prompt,
                        image_url=angle.image_url,
                    ))
                total_angles += len(camera_angles)
                
                scenes_list.append(ExtractedScene(
                    scene_number=scene.scene_number,
                    name=scene.name,
                    scene_type=scene_type,
                    location=scene.location,
                    time_period=scene.time_period,
                    time_of_day=scene.time_of_day,
                    weather=scene.weather,
                    atmosphere=scene.atmosphere,
                    description=scene.description,
                    prompt=scene.prompt,
                    source_text=scene.source_text,
                    db_scene_id=scene.id,
                    camera_angles=camera_angles,
                ))
            
            ctx.extractor.load_scenes(scenes_list)
            ctx.log(f"[OK] 已加载项目的 {len(scenes_list)} 个场景（含 {total_angles} 个场景角度）")
            
            return f"[OK] 成功加载 {len(scenes_list)} 个场景（含 {total_angles} 个场景角度）"
        finally:
            session.close()
            
    except ImportError as e:
        return f"❌ 无法导入数据库模块: {str(e)}"


@tool
def load_project_config(project_id: str) -> str:
    """
    从数据库加载项目配置（角色、风格、道具）
    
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
        return f"[WARN]️ 无法导入数据库工具，使用默认配置"
    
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
    
    # 加载道具
    props = _load_props_from_db(ctx._db_id)
    if props:
        ctx.extractor.set_props(props)
        loaded_items.append(f"{len(props)} 个道具")
    
    if loaded_items:
        ctx.log(f"[OK] 已加载项目配置: {', '.join(loaded_items)}")
        return f"[OK] 成功加载项目配置:\n- " + "\n- ".join(loaded_items)
    else:
        return "[WARN]️ 项目配置为空"


@tool
def set_shot_options(
    max_shots_per_scene: int = 30,
    default_shot_duration: float = 3.0,
    dialogue_strategy: str = "shot_reverse",
    generate_prompts: bool = True,
) -> str:
    """
    设置分镜提取选项
    
    Args:
        max_shots_per_scene: 每个场景最大分镜数
        default_shot_duration: 默认分镜时长（秒）
        dialogue_strategy: 对话处理策略 (shot_reverse/two_shot/group)
        generate_prompts: 是否生成图片 Prompt
        
    Returns:
        设置结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    options = ShotExtractionOptions(
        max_shots_per_scene=max_shots_per_scene,
        default_shot_duration=default_shot_duration,
        dialogue_shot_strategy=dialogue_strategy,
        generate_prompts=generate_prompts,
    )
    ctx.extractor.set_options(options)
    ctx.log(f"[OK] 已设置分镜选项: 最大{max_shots_per_scene}镜/场景, 对话策略={dialogue_strategy}")
    return f"[OK] 分镜选项设置成功"


@tool
def extract_shots_for_scene(scene_number: int) -> str:
    """
    为单个场景提取分镜
    
    Args:
        scene_number: 场景编号
        
    Returns:
        提取结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    if not ctx.extractor.state.is_loaded:
        return "❌ 错误：请先加载场景数据"
    
    # 查找场景
    scene = None
    for s in ctx.extractor.state.scenes:
        if s.scene_number == scene_number:
            scene = s
            break
    
    if not scene:
        return f"❌ 场景 {scene_number} 不存在"
    
    ctx.log(f"🔍 正在为场景 {scene_number} 提取分镜...")
    shots = ctx.extractor.extract_shots_for_scene(scene)
    ctx.extractor.state.shots_by_scene[scene_number] = shots
    
    ctx.log(f"[OK] 场景 {scene_number} 提取完成，共 {len(shots)} 个分镜")
    return f"[OK] 场景 {scene_number} ({scene.name}) 提取完成，共 {len(shots)} 个分镜"


@tool
def extract_all_shots() -> str:
    """
    批量提取所有场景的分镜
    
    Returns:
        提取结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    if not ctx.extractor.state.is_loaded:
        return "❌ 错误：请先加载场景数据"
    
    ctx.log("🔍 开始批量提取分镜...")
    result = ctx.extractor.extract(generate_prompts=True)
    
    if result.get("success"):
        msg = f"[OK] 提取完成!\n"
        msg += f"- 场景数: {result['scenes_count']}\n"
        msg += f"- 分镜数: {result['total_shots']}\n"
        msg += f"- 处理耗时: {result.get('processing_time_ms', 0)}ms"
        ctx.log(msg)
        return msg
    else:
        return f"❌ 提取失败: {result.get('error')}"


@tool
def save_shots_to_db() -> str:
    """
    将提取的分镜保存到数据库
    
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
    
    all_shots = ctx.extractor.get_all_shots()
    if not all_shots:
        return "❌ 没有可保存的分镜数据"
    
    saved_shots = 0
    errors = []
    
    for shot in all_shots:
        try:
            result = _save_shot(shot)
            if result.get("success"):
                saved_shots += 1
                shot.db_shot_id = result.get("shot_id")
                shot.save_status = "saved"
                
                # 保存角色关联
                _save_shot_characters(shot)
                # 保存道具关联
                _save_shot_props(shot)
            else:
                shot.save_status = "error"
                errors.append(f"分镜 {shot.shot_number}: {result.get('error')}")
        except Exception as e:
            shot.save_status = "error"
            errors.append(f"分镜 {shot.shot_number}: {str(e)}")
    
    msg = f"[OK] 保存完成!\n- 分镜: {saved_shots}/{len(all_shots)}"
    if errors:
        msg += f"\n[WARN]️ 错误 ({len(errors)} 条):\n- " + "\n- ".join(errors[:5])
    
    ctx.log(msg)
    return msg


@tool
def get_shots_summary() -> str:
    """
    获取当前提取结果的摘要
    
    Returns:
        提取结果摘要
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    all_shots = ctx.extractor.get_all_shots()
    if not all_shots:
        return "[LOG] 尚未提取任何分镜"
    
    output = ctx.extractor.format_output()
    return output


@tool
def get_shots_json() -> str:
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
                )
        finally:
            session.close()
    except ImportError:
        pass
    
    return None


def _load_props_from_db(db_id: int) -> List[PropInfo]:
    """从数据库加载道具列表（包含别名）"""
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
                # 获取别名：优先从 name_aliases 属性获取，其次从 extra_data 中获取
                aliases = prop.name_aliases if hasattr(prop, 'name_aliases') and prop.name_aliases else []
                if not aliases and prop.extra_data:
                    aliases = prop.extra_data.get("aliases", [])
                
                result.append(PropInfo(
                    id=prop.id,
                    name=prop.name,
                    name_aliases=aliases,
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


def _save_shot(shot: ExtractedShot) -> Dict[str, Any]:
    """保存单个分镜"""
    try:
        from backend.db_tools.shot_tools import create_shot
        import re
        
        if shot.scene_id is None:
            return {"success": False, "error": "scene_id 为空，无法保存分镜"}
        
        result = create_shot.invoke({
            "scene_id": shot.scene_id,
            "shot_type": shot.shot_type or "medium",
            "camera_angle": shot.camera_angle or "eye_level",
            "camera_movement": shot.camera_movement or "static",
            "composition": shot.composition or "",
            "action_description": shot.action_description or "",
            "dialogue": shot.dialogue or "",
            "dialogue_speaker": shot.dialogue_speaker or "",
            "dialogue_type": shot.dialogue_type or "dialogue",
            "image_prompt": shot.image_prompt or "",
            "video_prompt": shot.video_prompt or "",
            "duration_seconds": shot.duration_seconds,
        })
        
        if "创建成功" in result:
            id_match = re.search(r'ID:\s*(\d+)', result)
            if id_match:
                return {"success": True, "shot_id": int(id_match.group(1))}
            return {"success": True, "shot_id": None}
        
        return {"success": False, "error": result}
        
    except Exception as e:
        return {"success": False, "error": str(e)}


def _save_shot_characters(shot: ExtractedShot):
    """保存分镜-角色关联（去重处理，避免唯一约束冲突）"""
    if not shot.db_shot_id or not shot.appearing_characters:
        return
    
    try:
        from backend.models.project_db import ShotCharacter, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            # 去重：同一分镜内相同角色只保存一次
            seen_char_ids = set()
            for char_info in shot.appearing_characters:
                char_id = char_info.character_id
                if not char_id or char_id in seen_char_ids:
                    continue
                seen_char_ids.add(char_id)
                
                # 检查是否已存在（防止重复运行时的冲突）
                existing = session.query(ShotCharacter).filter(
                    ShotCharacter.shot_id == shot.db_shot_id,
                    ShotCharacter.character_id == char_id
                ).first()
                
                if existing:
                    # 更新已存在的记录
                    existing.position_hint = char_info.position_hint
                    existing.action = char_info.action
                    existing.expression = char_info.expression
                    existing.is_main_focus = char_info.is_main_focus
                else:
                    # 创建新记录
                    sc = ShotCharacter(
                        shot_id=shot.db_shot_id,
                        character_id=char_id,
                        position_hint=char_info.position_hint,
                        action=char_info.action,
                        expression=char_info.expression,
                        is_main_focus=char_info.is_main_focus,
                    )
                    session.add(sc)
            session.commit()
        except Exception:
            session.rollback()
        finally:
            session.close()
    except ImportError:
        pass


def _save_shot_props(shot: ExtractedShot):
    """保存分镜-道具关联（去重处理，避免唯一约束冲突）"""
    if not shot.db_shot_id or not shot.appearing_props:
        return
    
    try:
        from backend.models.project_db import ShotProp, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            # 去重：同一分镜内相同道具只保存一次
            seen_prop_ids = set()
            for prop_info in shot.appearing_props:
                prop_id = prop_info.prop_id
                if not prop_id or prop_id in seen_prop_ids:
                    continue
                seen_prop_ids.add(prop_id)
                
                # 检查是否已存在（防止重复运行时的冲突）
                existing = session.query(ShotProp).filter(
                    ShotProp.shot_id == shot.db_shot_id,
                    ShotProp.prop_id == prop_id
                ).first()
                
                if existing:
                    # 更新已存在的记录
                    existing.position_hint = prop_info.position_hint
                    existing.state = prop_info.state
                    existing.is_main_focus = prop_info.is_main_focus
                else:
                    # 创建新记录
                    sp = ShotProp(
                        shot_id=shot.db_shot_id,
                        prop_id=prop_id,
                        position_hint=prop_info.position_hint,
                        state=prop_info.state,
                        is_main_focus=prop_info.is_main_focus,
                    )
                    session.add(sp)
            session.commit()
        except Exception:
            session.rollback()
        finally:
            session.close()
    except ImportError:
        pass


# ============================================================================
#                              Agent 创建 (LangChain v1 模式)
# ============================================================================

AGENT_SYSTEM_PROMPT = """你是一个专业的分镜提取专家。你的任务是从场景数据中提取分镜序列，生成分镜 Prompt。

## 你的能力

1. **加载场景**: 可以从项目或 JSON 数据加载场景
2. **加载配置**: 可以从项目数据库加载角色、风格等配置
3. **提取分镜**: 为每个场景生成专业的分镜头序列
4. **角色关联**: 识别每个分镜中的角色及其动作、表情
5. **生成 Prompt**: 为分镜生成 AI 绘画提示词
6. **保存结果**: 将提取结果保存到数据库

## 工作流程

对于分镜提取任务，你应该：

1. 首先加载场景数据（使用 load_scenes_from_db 或 load_scenes_data）
2. 如果有项目 ID，加载项目配置（使用 load_project_config）
3. 可选：设置分镜选项（使用 set_shot_options）
4. 执行提取（使用 extract_all_shots 或 extract_shots_for_scene）
5. 查看结果摘要（使用 get_shots_summary）
6. 如果需要保存，执行保存（使用 save_shots_to_db）

## 注意事项

- 分镜中可以包含角色
- 对话场景默认使用正反打策略
- 保存前需要确保场景已保存到数据库（有 scene_id）

你可以使用以下工具来完成分镜提取任务:

1. load_scenes_data - 加载场景 JSON 数据
2. load_scenes_from_db - 从数据库加载场景
3. load_project_config - 加载项目配置
4. set_shot_options - 设置分镜选项
5. extract_shots_for_scene - 为单个场景提取分镜
6. extract_all_shots - 批量提取所有分镜
7. save_shots_to_db - 保存分镜到数据库
8. get_shots_summary - 获取提取结果摘要
9. get_shots_json - 获取 JSON 格式结果

回答时请简洁明了，重点展示提取结果。
"""

# 所有可用工具
SHOT_EXTRACTOR_TOOLS = [
    load_scenes_data,
    load_scenes_from_db,
    load_project_config,
    set_shot_options,
    extract_shots_for_scene,
    extract_all_shots,
    save_shots_to_db,
    get_shots_summary,
    get_shots_json,
]


def create_shot_extractor_agent(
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
    创建分镜提取 Agent（LangChain v1 标准方法）
    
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
        from agents.shot_extractor_agent import create_shot_extractor_agent, run_agent_stream
        
        # 创建 Agent
        agent = create_shot_extractor_agent()
        
        # 非流式使用
        result = agent.invoke({
            "messages": [{"role": "user", "content": "从项目 xxx 提取分镜"}]
        })
        
        # 流式使用
        for chunk in run_agent_stream("从项目 xxx 提取分镜", agent=agent):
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
    ctx = ShotExtractorContext.get_instance()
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
    ctx.extractor = ShotExtractor(
        llm=llm,
        streaming=streaming,
        on_token=on_token,
    )
    
    # 定义工具列表
    tools = [
        load_scenes_data,
        load_scenes_from_db,
        load_project_config,
        set_shot_options,
        extract_shots_for_scene,
        extract_all_shots,
        get_shots_summary,
        get_shots_json,
    ]
    
    if include_db_tools:
        tools.append(save_shots_to_db)
    
    # 创建 Agent
    agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=AGENT_SYSTEM_PROMPT,
    )
    
    if verbose:
        print("[OK] ShotExtractorAgent 创建成功 (LangChain v1 模式)")
    
    return agent


def get_shot_extractor_tools() -> List:
    """
    获取分镜提取工具列表（不创建 Agent）
    
    适用于需要将工具集成到其他 Agent 中的场景
    
    Returns:
        工具函数列表
    """
    return SHOT_EXTRACTOR_TOOLS.copy()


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
    流式运行 ShotExtractorAgent
    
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
        from agents.shot_extractor_agent import create_shot_extractor_agent, run_agent_stream
        
        agent = create_shot_extractor_agent()
        for chunk in run_agent_stream("从项目 xxx 提取分镜", agent=agent):
            print(chunk, end="", flush=True)
        ```
    """
    if agent is None:
        agent = create_shot_extractor_agent(verbose=False)
    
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
    非流式运行 ShotExtractorAgent
    
    Args:
        query: 用户查询
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID（可选）
        config: 自定义配置（可选）
        
    Returns:
        Agent 回复
        
    使用示例:
        ```python
        from agents.shot_extractor_agent import create_shot_extractor_agent, run_agent
        
        agent = create_shot_extractor_agent()
        response = run_agent("从项目 xxx 提取分镜", agent=agent)
        print(response)
        ```
    """
    if agent is None:
        agent = create_shot_extractor_agent(verbose=False)
    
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

def extract_shots(
    scenes: List[ExtractedScene],
    project_id: Optional[str] = None,
    model: Any = None,
    verbose: bool = True,
    save_to_db: bool = False,
    generate_prompts: bool = True,
) -> Dict[str, Any]:
    """
    便捷函数：从场景列表提取分镜
    
    Args:
        scenes: 场景列表
        project_id: 项目 UUID（用于加载配置和保存结果）
        model: LLM 模型实例
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        generate_prompts: 是否生成 Prompt
        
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
                
                props = _load_props_from_db(ctx._db_id)
                if props:
                    ctx.extractor.set_props(props)
        except ImportError:
            pass
    
    # 加载场景
    ctx.extractor.load_scenes(scenes)
    
    # 执行提取
    extract_result = ctx.extractor.extract(generate_prompts=generate_prompts)
    
    if not extract_result.get("success"):
        return extract_result
    
    # 获取完整结果
    full_result = ctx.extractor.get_result()
    
    # 保存到数据库
    if save_to_db and project_id and ctx._db_id:
        save_result = save_shots_to_db.invoke({})
        full_result_dict = full_result.to_dict()
        full_result_dict["db_save_result"] = save_result
        return full_result_dict
    
    return full_result.to_dict()


def extract_shots_from_project(
    project_id: str,
    model: Any = None,
    verbose: bool = True,
    save_to_db: bool = True,
    generate_prompts: bool = True,
) -> Dict[str, Any]:
    """
    便捷函数：从项目提取分镜（自动加载场景和配置）
    
    Args:
        project_id: 项目 UUID
        model: LLM 模型实例
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        generate_prompts: 是否生成 Prompt
        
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
    
    # 加载场景
    load_result = load_scenes_from_db.invoke({"project_id": project_id})
    if "❌" in load_result:
        return {"success": False, "error": load_result}
    
    # 加载配置
    load_project_config.invoke({"project_id": project_id})
    
    # 执行提取
    extract_result = ctx.extractor.extract(generate_prompts=generate_prompts)
    
    if not extract_result.get("success"):
        return extract_result
    
    # 获取完整结果
    full_result = ctx.extractor.get_result()
    
    # 保存到数据库
    if save_to_db:
        save_result = save_shots_to_db.invoke({})
        full_result_dict = full_result.to_dict()
        full_result_dict["db_save_result"] = save_result
        return full_result_dict
    
    return full_result.to_dict()


# ============================================================================
#                              流式便捷函数
# ============================================================================

def extract_shots_stream(
    scenes: List[ExtractedScene],
    project_id: Optional[str] = None,
    model: Any = None,
    verbose: bool = True,
    generate_prompts: bool = True,
) -> Generator[str, None, Dict[str, Any]]:
    """
    流式从场景列表提取分镜
    
    Args:
        scenes: 场景列表
        project_id: 项目 UUID（用于加载配置）
        model: LLM 模型实例
        verbose: 是否输出日志
        generate_prompts: 是否生成 Prompt
        
    Yields:
        流式输出的内容块
        
    Returns:
        最终返回结果字典 {"success": bool, "shots": [...], ...}
        
    使用示例:
        ```python
        from agents.shot_extractor_agent import extract_shots_stream
        
        result = None
        for chunk in extract_shots_stream(scenes_list):
            print(chunk, end="", flush=True)
            result = chunk  # 最后一个值是结果字典
        ```
    """
    from langchain_core.messages import HumanMessage, SystemMessage
    from agents.shot_extractor_agent.prompts import (
        SHOT_SYSTEM_PROMPT,
        BATCH_SHOT_EXTRACTION_PROMPT,
    )
    
    # 初始化上下文
    ctx = ShotExtractorContext.get_instance()
    ctx.verbose = verbose
    ctx.messages = []
    ctx.streaming = True
    
    result = {"success": False, "shots": None}
    
    if model is None:
        model = create_llm()
    
    # 初始化提取器
    ctx.extractor = ShotExtractor(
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
                
                props = _load_props_from_db(ctx._db_id)
                if props:
                    ctx.extractor.set_props(props)
        except ImportError:
            pass
    
    # 加载场景
    ctx.extractor.load_scenes(scenes)
    
    ctx.log("🔍 开始流式提取分镜...")
    
    # 构建场景摘要
    scenes_summary = []
    for scene in scenes:
        scenes_summary.append({
            "scene_number": scene.scene_number,
            "name": scene.name,
            "location": scene.location,
            "description": scene.description[:200] if scene.description else "",
        })
    
    # 构建 prompt
    style_info = ""
    if ctx.extractor.state.style_anchor:
        style_info = f"风格: {ctx.extractor.state.style_anchor.base_style}\n"
        if ctx.extractor.state.style_anchor.style_prompt:
            style_info += f"风格提示: {ctx.extractor.state.style_anchor.style_prompt}\n"
    
    # 构建角色和道具 JSON
    characters_json = "[]"
    if ctx.extractor.state.characters:
        chars = []
        for char in ctx.extractor.state.characters:
            chars.append({
                "id": char.id,
                "name": char.name,
                "aliases": char.name_aliases,
                "gender": char.gender,
                "role_type": char.role_type,
            })
        characters_json = json.dumps(chars, ensure_ascii=False, indent=2)
    
    props_json = "[]"
    if ctx.extractor.state.props:
        props = []
        for prop in ctx.extractor.state.props:
            props.append({
                "id": prop.id,
                "name": prop.name,
                "aliases": prop.name_aliases if hasattr(prop, 'name_aliases') and prop.name_aliases else [],
                "category": prop.category,
            })
        props_json = json.dumps(props, ensure_ascii=False, indent=2)
    
    # 构建场景角度 JSON（合并所有场景的角度信息）
    scene_angles_json = "[]"
    all_angles = []
    for scene in scenes:
        if hasattr(scene, 'camera_angles') and scene.camera_angles:
            for angle in scene.camera_angles:
                angle_dict = {
                    "angle_id": getattr(angle, 'id', None) or getattr(angle, 'angle_index', None),
                    "angle_index": getattr(angle, 'angle_index', None),
                    "angle_name": getattr(angle, 'angle_name', None),
                    "shot_type": getattr(angle, 'shot_type', None),
                    "scene_number": scene.scene_number,
                }
                image_url = getattr(angle, 'image_url', None)
                if image_url:
                    angle_dict["image_url"] = image_url
                    angle_dict["has_reference_image"] = True
                else:
                    angle_dict["has_reference_image"] = False
                all_angles.append(angle_dict)
    if all_angles:
        scene_angles_json = json.dumps(all_angles, ensure_ascii=False, indent=2)
    
    # 为每个场景分别生成分镜（批量模式下合并场景信息）
    # 使用正确的 prompt 参数
    all_scenes_text = ""
    for scene in scenes:
        all_scenes_text += f"\n### 场景 {scene.scene_number}: {scene.name}\n"
        all_scenes_text += scene.source_text or scene.description or ""
        all_scenes_text += "\n"
    
    prompt = BATCH_SHOT_EXTRACTION_PROMPT.format(
        scene_info_json=json.dumps(scenes_summary, ensure_ascii=False, indent=2),
        characters_json=characters_json,
        props_json=props_json,
        scene_angles_json=scene_angles_json,
        style_info=style_info or "写实电影风格",
        dialogue_strategy="shot_reverse",
        scene_number=scenes[0].scene_number if scenes else 1,
        scene_text=all_scenes_text,
    )
    
    messages = [
        SystemMessage(content=SHOT_SYSTEM_PROMPT),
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
        
        # 使用健壮的 JSON 解析器解析结果
        try:
            from agents.json_utils import parse_json_safely
            
            parsed_data, parse_error = parse_json_safely(full_response, default=None, repair=True)
            
            if parsed_data is None:
                raise json.JSONDecodeError(parse_error or "解析失败", full_response[:100], 0)
            
            # 处理不同的返回格式
            all_shots = []
            scenes_with_shots = []
            
            if isinstance(parsed_data, dict):
                # 多场景格式: {"scenes": [{"scene_number": X, "shots": [...]}, ...]}
                if "scenes" in parsed_data and isinstance(parsed_data["scenes"], list):
                    for scene_obj in parsed_data["scenes"]:
                        if isinstance(scene_obj, dict) and "shots" in scene_obj:
                            scene_number = scene_obj.get("scene_number", 1)
                            shots_list = scene_obj.get("shots", [])
                            for shot in shots_list:
                                if isinstance(shot, dict):
                                    shot["scene_number"] = scene_number
                                    all_shots.append(shot)
                            scenes_with_shots.append(scene_obj)
                # 单个场景格式: {"scene_number": X, "shots": [...]}
                elif "shots" in parsed_data:
                    scene_number = parsed_data.get("scene_number", 1)
                    shots_list = parsed_data.get("shots", [])
                    for shot in shots_list:
                        if isinstance(shot, dict):
                            shot["scene_number"] = scene_number
                            all_shots.append(shot)
                    scenes_with_shots.append(parsed_data)
                # 其他字典格式，尝试当作单个 shot
                elif "shot_number" in parsed_data:
                    all_shots.append(parsed_data)
            elif isinstance(parsed_data, list):
                # 可能是多场景列表或直接的 shots 列表
                for item in parsed_data:
                    if isinstance(item, dict):
                        if "shots" in item:
                            # 场景对象: {"scene_number": X, "shots": [...]}
                            scene_number = item.get("scene_number", 1)
                            shots_list = item.get("shots", [])
                            for shot in shots_list:
                                if isinstance(shot, dict):
                                    shot["scene_number"] = scene_number
                                    all_shots.append(shot)
                            scenes_with_shots.append(item)
                        elif "shot_number" in item or "shot_type" in item:
                            # 直接的 shot 对象
                            all_shots.append(item)
                    elif isinstance(item, str):
                        ctx.log(f"[WARN]️ 跳过非字典元素: {item[:50]}...")
            
            ctx.log(f"[OK] 提取完成，共 {len(all_shots)} 个分镜")
            
            # 将解析的分镜数据存储到 extractor 中，以便后续保存到数据库
            if ctx.extractor and all_shots:
                ctx.extractor.state.shots_by_scene = {}
                shot_count = 0
                
                # 构建场景编号到 db_scene_id 的映射
                scene_number_to_db_id = {}
                for scene in scenes:
                    if hasattr(scene, 'db_scene_id') and scene.db_scene_id:
                        scene_number_to_db_id[scene.scene_number] = scene.db_scene_id
                
                for shot_data in all_shots:
                    if not isinstance(shot_data, dict):
                        continue
                    
                    scene_number = shot_data.get("scene_number", 1)
                    shot_count += 1
                    
                    # 确保 shot_number 存在
                    if "shot_number" not in shot_data:
                        shot_data["shot_number"] = shot_count
                    
                    # 获取场景的 db_scene_id
                    db_scene_id = scene_number_to_db_id.get(scene_number)
                    
                    # 使用 extractor 的 _process_shot_data 方法来正确处理角色和道具关联
                    shot = ctx.extractor._process_shot_data(shot_data, db_scene_id)
                    
                    # 按场景分组存储
                    if scene_number not in ctx.extractor.state.shots_by_scene:
                        ctx.extractor.state.shots_by_scene[scene_number] = []
                    ctx.extractor.state.shots_by_scene[scene_number].append(shot)
                
                # 更新 extractor 状态
                ctx.extractor.state.is_extracted = True
                ctx.extractor.state.is_shots_generated = True
            
            result = {
                "success": True,
                "shots": all_shots,
                "scenes_with_shots": scenes_with_shots,
                "shots_count": len(all_shots),
                "total_shots": len(all_shots),
            }
        except json.JSONDecodeError as e:
            ctx.log(f"[WARN]️ JSON 解析失败: {str(e)}")
            result = {
                "success": False,
                "error": f"JSON 解析失败: {str(e)}",
                "raw_response": full_response,
                "shots_count": 0,
                "total_shots": 0,
            }
    except Exception as e:
        ctx.log(f"❌ LLM 调用失败: {str(e)}")
        result = {
            "success": False, 
            "error": f"LLM 调用失败: {str(e)}",
            "shots_count": 0,
            "total_shots": 0,
        }
    
    return result


def extract_shots_from_project_stream(
    project_id: str,
    model: Any = None,
    verbose: bool = True,
    generate_prompts: bool = True,
) -> Generator[str, None, Dict[str, Any]]:
    """
    流式从项目提取分镜
    
    Args:
        project_id: 项目 UUID
        model: LLM 模型实例
        verbose: 是否输出日志
        generate_prompts: 是否生成 Prompt
        
    Yields:
        流式输出的内容块
        
    Returns:
        最终返回结果字典
        
    使用示例:
        ```python
        from agents.shot_extractor_agent import extract_shots_from_project_stream
        
        for chunk in extract_shots_from_project_stream("project-uuid"):
            print(chunk, end="", flush=True)
        ```
    """
    # 先加载场景
    ctx = ShotExtractorContext.get_instance()
    ctx.project_id = project_id
    ctx.verbose = verbose
    
    scenes_list = []
    
    try:
        from backend.db_tools.base_tools import resolve_project_id, set_project_context
        from backend.models.project_db import Scene, SceneCameraAngle, get_project_database
        from agents.shared_models import SceneCameraAngle as SceneCameraAngleModel
        
        result = resolve_project_id(project_id)
        if not result:
            # 生成器需要先 yield 才能正确工作，即使是空的也需要
            yield ""  # 空 yield 确保这是一个生成器
            return {"success": False, "error": f"项目不存在: {project_id}"}
        
        ctx._db_id = result[0]
        set_project_context(project_id)
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            scenes = session.query(Scene).filter(
                Scene.project_id == ctx._db_id
            ).order_by(Scene.scene_number).all()
            
            if not scenes:
                yield ""  # 空 yield 确保这是一个生成器
                return {"success": False, "error": "项目没有场景数据，请先运行 SceneExtractorAgent"}
            
            for scene in scenes:
                # 从 extra_data 中获取 scene_type（数据库模型中没有这个字段）
                extra_data = scene.extra_data or {}
                scene_type = extra_data.get("scene_type") if extra_data else None
                
                # 加载场景的多角度信息
                camera_angles = []
                angles_db = session.query(SceneCameraAngle).filter(
                    SceneCameraAngle.scene_id == scene.id
                ).order_by(SceneCameraAngle.angle_index).all()
                
                for angle in angles_db:
                    camera_angles.append(SceneCameraAngleModel(
                        id=angle.id,  # 数据库主键，用于分镜匹配
                        angle_index=angle.angle_index,
                        angle_name=angle.angle_name or "",
                        shot_type=angle.shot_type or "wide",
                        camera_position=angle.camera_position,
                        camera_height=angle.camera_height,
                        focal_length=angle.focal_length,
                        depth_of_field=angle.depth_of_field,
                        composition_description=angle.composition_description,
                        prompt=angle.prompt,
                        image_url=angle.image_url,
                    ))
                
                scenes_list.append(ExtractedScene(
                    scene_number=scene.scene_number,
                    name=scene.name,
                    scene_type=scene_type,
                    location=scene.location,
                    time_period=scene.time_period,
                    time_of_day=scene.time_of_day,
                    weather=scene.weather,
                    atmosphere=scene.atmosphere,
                    description=scene.description,
                    prompt=scene.prompt,
                    source_text=scene.source_text,
                    db_scene_id=scene.id,
                    camera_angles=camera_angles,
                ))
        finally:
            session.close()
            
    except ImportError as e:
        yield ""  # 空 yield 确保这是一个生成器
        return {"success": False, "error": f"无法导入数据库模块: {str(e)}"}
    
    # 使用流式提取，委托给 extract_shots_stream
    gen = extract_shots_stream(
        scenes=scenes_list,
        project_id=project_id,
        model=model,
        verbose=verbose,
        generate_prompts=generate_prompts,
    )
    
    # 转发所有 yield 的内容
    result = None
    try:
        while True:
            chunk = next(gen)
            yield chunk
    except StopIteration as e:
        result = e.value if hasattr(e, 'value') and e.value else None
    
    # 如果没有获取到返回值，尝试从上下文获取分镜信息
    if not result:
        if ctx.extractor and ctx.extractor.state.shots_by_scene:
            all_shots = ctx.extractor.get_all_shots()
            result = {
                "success": True,
                "shots_count": len(all_shots),
                "total_shots": len(all_shots),
            }
        else:
            result = {
                "success": False,
                "error": "未获取到提取结果",
                "shots_count": 0,
                "total_shots": 0,
            }
    
    return result

