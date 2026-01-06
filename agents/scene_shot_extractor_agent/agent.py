# -*- coding: utf-8 -*-
"""
🎬 SceneShotExtractorAgent - 场景与分镜头提取 Agent

从小说内容中提取场景和分镜头，并根据风格设定生成绘图提示词。
支持保存到数据库。

使用 create_deep_agent 实现复杂多步骤任务。

使用示例:
    from agents.scene_shot_extractor_agent import create_scene_shot_agent
    
    # 创建 Deep Agent
    agent = create_scene_shot_agent(project_id="your-project-uuid")
    
    # 执行提取任务
    result = agent.invoke({
        "messages": [{"role": "user", "content": "提取文件 novel.md 中的场景和分镜"}]
    })
    
    # 获取回复
    if "messages" in result:
        print(result["messages"][-1].content)

流式输出示例:
    from agents.scene_shot_extractor_agent import create_scene_shot_agent, run_agent_stream
    
    agent = create_scene_shot_agent(streaming=True)
    
    for chunk in run_agent_stream("提取文件 novel.md 的场景和分镜", agent=agent):
        print(chunk, end="", flush=True)

便捷流式函数:
    from agents.scene_shot_extractor_agent import extract_scenes_stream
    
    for chunk in extract_scenes_stream(novel_content="小说内容..."):
        print(chunk, end="", flush=True)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, Generator, List, Optional

from langchain_core.tools import tool

from core.config import LLMConfig, get_llm_config, create_llm

from agents.scene_shot_extractor_agent.extractor import SceneShotExtractor
from agents.scene_shot_extractor_agent.models import (
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    PropInfo,
    ExtractedScene,
    ExtractedShot,
    SceneCameraAngle,
)


# ============================================================================
#                              全局状态（用于工具间共享）
# ============================================================================

class ExtractorContext:
    """提取器上下文，用于在工具间共享状态"""
    
    def __init__(self):
        self.extractor: Optional[SceneShotExtractor] = None
        self.project_id: Optional[str] = None
        self._db_id: Optional[int] = None
        self.auto_save: bool = True
        self.verbose: bool = True
        self.messages: List[str] = []
    
    def log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    def reset(self):
        """重置上下文"""
        self.extractor = None
        self.project_id = None
        self._db_id = None
        self.messages = []


# 全局上下文实例
_context = ExtractorContext()


def get_context() -> ExtractorContext:
    """获取全局上下文"""
    return _context


def init_context(
    project_id: Optional[str] = None,
    llm=None,
    verbose: bool = True,
    auto_save: bool = True,
    streaming: bool = False,
    on_token: Optional[Callable[[str], None]] = None,
) -> ExtractorContext:
    """初始化上下文"""
    ctx = get_context()
    ctx.reset()
    ctx.project_id = project_id
    ctx.auto_save = auto_save
    ctx.verbose = verbose
    
    if llm is None:
        llm = create_llm()
    
    ctx.extractor = SceneShotExtractor(
        llm=llm,
        streaming=streaming,
        on_token=on_token,
    )
    
    return ctx


# ============================================================================
#                              工具定义
# ============================================================================

@tool
def load_novel_content(content: str, source_file: Optional[str] = None) -> str:
    """
    加载小说内容到提取器
    
    Args:
        content: 小说文本内容
        source_file: 源文件路径（可选）
        
    Returns:
        加载结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化，请先调用初始化工具"
    
    result = ctx.extractor.load_content(content, source_file)
    if result.get("success"):
        ctx.log(f"✅ 已加载 {result['content_length']} 字符的内容")
        return f"✅ 成功加载内容，共 {result['content_length']} 字符"
    else:
        return f"❌ 加载失败: {result.get('error')}"


@tool
def load_novel_file(file_path: str) -> str:
    """
    从文件加载小说内容
    
    Args:
        file_path: 小说文件路径
        
    Returns:
        加载结果描述
    """
    path = Path(file_path)
    if not path.exists():
        return f"❌ 文件不存在: {file_path}"
    
    try:
        content = path.read_text(encoding="utf-8")
        return load_novel_content.invoke({"content": content, "source_file": str(path)})
    except Exception as e:
        return f"❌ 读取文件失败: {str(e)}"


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
    
    # 解析项目 ID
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
    negative_prompt: Optional[str] = None,
    lighting_style: Optional[str] = None,
) -> str:
    """
    手动设置提取风格（当不使用项目配置时）
    
    Args:
        base_style: 基础风格名称，如 "动漫"、"写实"、"赛博朋克"
        style_prompt: 风格提示词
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
        negative_prompt=negative_prompt,
        lighting_style=lighting_style,
    )
    ctx.extractor.set_style(style)
    ctx.log(f"✅ 已设置风格: {base_style}")
    return f"✅ 成功设置风格: {base_style}"


@tool
def set_characters(characters_json: str) -> str:
    """
    手动设置角色列表（当不使用项目配置时）
    
    Args:
        characters_json: 角色列表 JSON，格式为 [{"id": 1, "name": "角色名", "appearance": "外貌描述"}, ...]
        
    Returns:
        设置结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    try:
        chars_data = json.loads(characters_json)
        characters = [CharacterInfo.from_dict(c) for c in chars_data]
        ctx.extractor.set_characters(characters)
        ctx.log(f"✅ 已设置 {len(characters)} 个角色")
        return f"✅ 成功设置 {len(characters)} 个角色"
    except json.JSONDecodeError as e:
        return f"❌ JSON 解析失败: {str(e)}"


@tool
def extract_scenes_batch() -> str:
    """
    批量提取场景和分镜（一次完成所有步骤）
    
    适用于较短的内容，效率更高。
    
    Returns:
        提取结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    if not ctx.extractor.state.is_loaded:
        return "❌ 错误：请先加载小说内容"
    
    ctx.log("🔍 开始批量提取场景和分镜...")
    result = ctx.extractor.extract(batch_mode=True)
    
    if result.get("success"):
        msg = f"✅ 提取完成!\n"
        msg += f"- 场景数: {result['scenes_count']}\n"
        msg += f"- 分镜数: {result['total_shots']}\n"
        msg += f"- 处理耗时: {result.get('processing_time_ms', 0)}ms"
        ctx.log(msg)
        return msg
    else:
        return f"❌ 提取失败: {result.get('error')}"


@tool
def extract_scenes_stepwise() -> str:
    """
    分步提取场景和分镜（适用于较长内容，可以逐步调试）
    
    执行步骤: 场景切分 → 场景分析 → 分镜生成 → 提示词生成
    
    Returns:
        提取结果描述
    """
    ctx = get_context()
    if not ctx.extractor:
        return "❌ 错误：提取器未初始化"
    
    if not ctx.extractor.state.is_loaded:
        return "❌ 错误：请先加载小说内容"
    
    ctx.log("🔍 开始分步提取...")
    result = ctx.extractor.extract(batch_mode=False)
    
    if result.get("success"):
        msg = f"✅ 提取完成!\n"
        msg += f"- 场景数: {result['scenes_count']}\n"
        msg += f"- 分镜数: {result['total_shots']}\n"
        msg += f"- 处理耗时: {result.get('processing_time_ms', 0)}ms"
        ctx.log(msg)
        return msg
    else:
        return f"❌ 提取失败: {result.get('error')}"


@tool
def save_extraction_results() -> str:
    """
    将提取结果保存到数据库
    
    需要先设置项目 ID 并完成提取。
    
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
                # 设置全局项目上下文，供 db_tools 使用
                set_project_context(ctx.project_id)
            else:
                return f"❌ 项目不存在: {ctx.project_id}"
        except ImportError:
            return "❌ 无法导入数据库工具"
    else:
        # 确保全局上下文已设置
        try:
            from backend.db_tools.base_tools import set_project_context
            set_project_context(ctx.project_id)
        except ImportError:
            pass
    
    scenes = ctx.extractor.get_scenes()
    if not scenes:
        return "❌ 没有可保存的场景数据"
    
    saved_scenes = 0
    saved_shots = 0
    errors = []
    
    for scene in scenes:
        try:
            result = _save_scene(scene)
            if result.get("success"):
                saved_scenes += 1
                scene.db_scene_id = result.get("scene_id")
                scene.save_status = "saved"
                
                for shot in scene.shots:
                    shot_result = _save_shot(shot, scene.db_scene_id)
                    if shot_result.get("success"):
                        saved_shots += 1
                        shot.db_shot_id = shot_result.get("shot_id")
                        shot.save_status = "saved"
                        _save_shot_characters(shot)
                        _save_shot_props(shot)
                    else:
                        shot.save_status = "error"
                        errors.append(f"分镜 {shot.shot_number}: {shot_result.get('error')}")
                
                _save_scene_characters(scene)
            else:
                scene.save_status = "error"
                errors.append(f"场景 {scene.name}: {result.get('error')}")
        except Exception as e:
            scene.save_status = "error"
            errors.append(f"场景 {scene.name}: {str(e)}")
    
    msg = f"✅ 保存完成!\n- 场景: {saved_scenes}/{len(scenes)}\n- 分镜: {saved_shots}"
    if errors:
        msg += f"\n⚠️ 错误 ({len(errors)} 条):\n- " + "\n- ".join(errors[:5])
    
    ctx.log(msg)
    return msg


@tool
def get_extraction_summary() -> str:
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
def get_extraction_json() -> str:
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
    """从数据库加载项目风格设定（包含详细描述）"""
    try:
        from backend.models.project_db import StyleAnchor, StyleTemplate, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            anchor = session.query(StyleAnchor).filter(
                StyleAnchor.project_id == db_id
            ).first()
            
            if anchor:
                # 获取详细风格描述
                style_description = ""
                
                # 优先从关联的 StyleTemplate 获取详细描述
                if anchor.template_id:
                    template = session.query(StyleTemplate).filter(
                        StyleTemplate.id == anchor.template_id
                    ).first()
                    if template and template.description:
                        style_description = template.description
                
                # 如果没有模板描述，尝试用 art_style 或构建默认描述
                if not style_description:
                    if anchor.art_style:
                        style_description = anchor.art_style
                    elif anchor.base_style:
                        style_description = f"{anchor.base_style}风格"
                
                return StyleAnchorInfo(
                    base_style=anchor.base_style or "",
                    style_prompt=anchor.style_prompt or "",
                    style_description=style_description,  # 添加详细风格描述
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
    """保存单个场景（包括多角度镜头数据）"""
    try:
        from backend.db_tools.scene_tools import create_scene, batch_create_scene_camera_angles
        import re
        import json
        
        result = create_scene.invoke({
            "name": scene.name,
            "scene_number": scene.scene_number,
            "location": scene.location or "",
            "time_period": scene.time_period or "",
            "time_of_day": scene.time_of_day or "",
            "weather": scene.weather or "",
            "atmosphere": scene.atmosphere or "",
            "description": scene.description or "",
            "prompt": scene.prompt or "",
        })
        
        if "创建成功" in result:
            id_match = re.search(r'ID:\s*(\d+)', result)
            if id_match:
                scene_id = int(id_match.group(1))
                
                # 保存多角度镜头数据
                if scene.camera_angles:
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
                        "scene_id": scene_id,
                        "angles_json": json.dumps(angles_data, ensure_ascii=False),
                    })
                
                return {"success": True, "scene_id": scene_id}
            return {"success": True, "scene_id": None}
        
        # 创建失败，返回错误信息
        return {"success": False, "error": result}
        
    except Exception as e:
        return {"success": False, "error": str(e)}


def _save_shot(shot: ExtractedShot, scene_id: int) -> Dict[str, Any]:
    """保存单个分镜"""
    try:
        from backend.db_tools.shot_tools import create_shot
        import re
        
        # 检查 scene_id 是否有效
        if scene_id is None:
            return {"success": False, "error": "scene_id 为空，无法保存分镜"}
        
        result = create_shot.invoke({
            "scene_id": scene_id,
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
        
        # 创建失败，返回错误信息
        return {"success": False, "error": result}
        
    except Exception as e:
        return {"success": False, "error": str(e)}


def _save_scene_characters(scene: ExtractedScene):
    """保存场景-角色关联"""
    if not scene.db_scene_id or not scene.appearing_character_ids:
        return
    
    try:
        from backend.models.project_db import SceneCharacter, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            for char_id in scene.appearing_character_ids:
                sc = SceneCharacter(
                    scene_id=scene.db_scene_id,
                    character_id=char_id,
                )
                session.add(sc)
            session.commit()
        except Exception:
            session.rollback()
        finally:
            session.close()
    except ImportError:
        pass


def _save_shot_characters(shot: ExtractedShot):
    """保存分镜-角色关联"""
    if not shot.db_shot_id or not shot.appearing_characters:
        return
    
    try:
        from backend.models.project_db import ShotCharacter, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            for char_info in shot.appearing_characters:
                sc = ShotCharacter(
                    shot_id=shot.db_shot_id,
                    character_id=char_info.character_id,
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
    """保存分镜-道具关联"""
    if not shot.db_shot_id or not shot.appearing_props:
        return
    
    try:
        from backend.models.project_db import ShotProp, get_project_database
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            for prop_info in shot.appearing_props:
                sp = ShotProp(
                    shot_id=shot.db_shot_id,
                    prop_id=prop_info.prop_id,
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
#                              Deep Agent 创建
# ============================================================================

AGENT_SYSTEM_PROMPT = """你是一个专业的场景与分镜头提取专家。你的任务是从小说内容中提取场景和分镜头，并生成绘画提示词。

## 你的能力

1. **加载内容**: 可以从文件或直接文本加载小说内容
2. **加载配置**: 可以从项目数据库加载角色、风格等配置
3. **提取场景**: 识别场景边界，分析场景信息
4. **生成分镜**: 为每个场景生成分镜头序列
5. **生成提示词**: 根据风格设定生成 AI 绘画提示词
6. **保存结果**: 将提取结果保存到数据库

## 工作流程

对于场景提取任务，你应该：

1. 首先加载小说内容（使用 load_novel_file 或 load_novel_content）
2. 如果有项目 ID，加载项目配置（使用 load_project_config）
3. 如果没有项目配置，可以手动设置风格和角色
4. 执行提取（使用 extract_scenes_batch 或 extract_scenes_stepwise）
5. 查看结果摘要（使用 get_extraction_summary）
6. 如果需要保存，执行保存（使用 save_extraction_results）

## 注意事项

- 批量模式（extract_scenes_batch）适合较短内容，效率高
- 分步模式（extract_scenes_stepwise）适合较长内容，可逐步调试
- 保存前需要确保已设置项目 ID
- 可以使用内置的 todo 工具来规划复杂任务
"""

# 所有可用工具
SCENE_SHOT_TOOLS = [
    load_novel_content,
    load_novel_file,
    load_project_config,
    set_extraction_style,
    set_characters,
    extract_scenes_batch,
    extract_scenes_stepwise,
    save_extraction_results,
    get_extraction_summary,
    get_extraction_json,
]


def create_scene_shot_agent(
    project_id: Optional[str] = None,
    model: Optional[str] = None,
    llm_config: Optional[LLMConfig] = None,
    verbose: bool = True,
    streaming: bool = False,
    on_token: Optional[Callable[[str], None]] = None,
    auto_save: bool = True,
):
    """
    创建场景与分镜头提取 Deep Agent
    
    使用 create_deep_agent 创建，具备:
    - 任务规划（TodoListMiddleware）
    - 文件管理（FilesystemMiddleware）
    - 多步骤执行能力
    
    Args:
        project_id: 项目 UUID（可选）
        model: 模型名称（可选）
        llm_config: LLM 配置对象（可选）
        verbose: 是否输出详细日志
        streaming: 是否启用流式输出
        on_token: 流式输出回调函数
        auto_save: 是否自动保存到数据库
        
    Returns:
        Deep Agent 实例
        
    使用示例:
        agent = create_scene_shot_agent(project_id="xxx")
        result = agent.invoke({
            "messages": [{"role": "user", "content": "提取文件 novel.md 的场景和分镜"}]
        })
    """
    try:
        from deepagents import create_deep_agent
        from deepagents.backends import FilesystemBackend
    except ImportError as e:
        raise ImportError(
            f"需要安装 deepagents 库: {e}\n"
            "请运行: pip install deepagents"
        )
    
    # 配置 LLM
    if llm_config:
        if model:
            llm_config.model = model
        if streaming:
            llm_config.streaming = True
        llm = llm_config.create_llm()
    elif model:
        config = get_llm_config()
        config.model = model
        if streaming:
            config.streaming = True
        llm = config.create_llm()
    else:
        config = get_llm_config()
        if streaming:
            config.streaming = True
        llm = config.create_llm()
    
    # 初始化上下文
    init_context(
        project_id=project_id,
        llm=llm,
        verbose=verbose,
        auto_save=auto_save,
        streaming=streaming,
        on_token=on_token,
    )
    
    # 使用虚拟文件系统后端
    backend = FilesystemBackend(virtual_mode=True)
    
    agent = create_deep_agent(
        model=llm,
        tools=SCENE_SHOT_TOOLS,
        system_prompt=AGENT_SYSTEM_PROMPT,
        backend=backend,
    )
    
    return agent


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
    流式运行 SceneShotExtractorAgent
    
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
        from agents.scene_shot_extractor_agent import create_scene_shot_agent, run_agent_stream
        
        agent = create_scene_shot_agent(streaming=True)
        for chunk in run_agent_stream("提取文件 novel.md 的场景和分镜", agent=agent):
            print(chunk, end="", flush=True)
        ```
    """
    if agent is None:
        agent = create_scene_shot_agent(verbose=False, streaming=True)
    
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
    非流式运行 SceneShotExtractorAgent
    
    Args:
        query: 用户查询
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID（可选）
        config: 自定义配置（可选）
        
    Returns:
        Agent 回复
        
    使用示例:
        ```python
        from agents.scene_shot_extractor_agent import create_scene_shot_agent, run_agent
        
        agent = create_scene_shot_agent()
        response = run_agent("提取文件 novel.md 的场景和分镜", agent=agent)
        print(response)
        ```
    """
    if agent is None:
        agent = create_scene_shot_agent(verbose=False)
    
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


def extract_scenes_stream(
    novel_content: str,
    project_id: Optional[str] = None,
    model: Any = None,
    batch_mode: bool = True,
    verbose: bool = True,
) -> Generator[str, None, None]:
    """
    流式便捷函数：提取小说内容的场景和分镜
    
    直接使用 SceneShotExtractor 的流式输出，而非 Agent 流式输出。
    
    Args:
        novel_content: 小说内容
        project_id: 项目 UUID（用于加载角色、风格等配置）
        model: LLM 模型实例
        batch_mode: 是否使用批量模式（一次提取所有场景和分镜）
        verbose: 是否输出日志
        
    Yields:
        流式输出的内容块（LLM 生成的 token）
        
    使用示例:
        ```python
        from agents.scene_shot_extractor_agent import extract_scenes_stream
        
        for chunk in extract_scenes_stream(novel_content="小说内容..."):
            print(chunk, end="", flush=True)
        ```
    """
    from core.config import create_llm
    
    if model is None:
        model = create_llm()
    
    # 收集流式输出的内容
    collected_content = []
    
    def on_token(token: str):
        collected_content.append(token)
    
    # 初始化上下文
    ctx = init_context(
        project_id=project_id,
        llm=model,
        verbose=verbose,
        streaming=True,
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
                
                # 加载角色
                characters = _load_characters_from_db(ctx._db_id)
                if characters:
                    ctx.extractor.set_characters(characters)
                
                # 加载风格
                style = _load_style_from_db(ctx._db_id)
                if style:
                    ctx.extractor.set_style(style)
                
                # 加载项目元数据
                meta = _load_project_meta_from_db(ctx._db_id)
                if meta:
                    ctx.extractor.set_project_meta(meta)
                
                # 加载道具
                props = _load_props_from_db(ctx._db_id)
                if props:
                    ctx.extractor.set_props(props)
        except ImportError:
            pass
    
    # 加载内容
    ctx.extractor.load_content(novel_content)
    
    # 使用生成器分块输出
    # 由于原始 extractor 使用回调而非生成器，我们需要在子线程中运行
    import threading
    import queue
    
    token_queue: queue.Queue = queue.Queue()
    done_event = threading.Event()
    
    def streaming_callback(token: str):
        token_queue.put(token)
    
    # 重新设置回调
    ctx.extractor.on_token = streaming_callback
    
    def run_extraction():
        try:
            ctx.extractor.extract(batch_mode=batch_mode)
        finally:
            done_event.set()
    
    # 启动提取线程
    thread = threading.Thread(target=run_extraction)
    thread.start()
    
    # 流式输出 tokens
    while not done_event.is_set() or not token_queue.empty():
        try:
            token = token_queue.get(timeout=0.1)
            yield token
        except queue.Empty:
            continue
    
    thread.join()
    
    # 输出结果摘要
    if verbose:
        result = ctx.extractor.get_result()
        if result.success:
            yield f"\n\n---\n✅ 提取完成: {result.metadata.total_scenes} 个场景, {result.metadata.total_shots} 个分镜"


def extract_scenes_from_file_stream(
    file_path: str,
    project_id: Optional[str] = None,
    model: Any = None,
    batch_mode: bool = True,
    verbose: bool = True,
) -> Generator[str, None, None]:
    """
    流式便捷函数：从文件提取场景和分镜
    
    Args:
        file_path: 小说文件路径
        project_id: 项目 UUID
        model: LLM 模型实例
        batch_mode: 是否使用批量模式
        verbose: 是否输出日志
        
    Yields:
        流式输出的内容块
        
    使用示例:
        ```python
        from agents.scene_shot_extractor_agent import extract_scenes_from_file_stream
        
        for chunk in extract_scenes_from_file_stream("novel.md"):
            print(chunk, end="", flush=True)
        ```
    """
    path = Path(file_path)
    if not path.exists():
        yield f"❌ 文件不存在: {file_path}"
        return
    
    try:
        content = path.read_text(encoding="utf-8")
        if verbose:
            yield f"📖 已加载文件: {file_path} ({len(content)} 字符)\n"
        
        for chunk in extract_scenes_stream(
            novel_content=content,
            project_id=project_id,
            model=model,
            batch_mode=batch_mode,
            verbose=verbose,
        ):
            yield chunk
    except Exception as e:
        yield f"❌ 读取文件失败: {str(e)}"


# ============================================================================
#                              非流式便捷函数
# ============================================================================

def extract_scenes(
    novel_content: str,
    project_id: Optional[str] = None,
    model: Any = None,
    batch_mode: bool = True,
    verbose: bool = True,
    save_to_db: bool = False,
    streaming: bool = False,
    on_token: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """
    便捷函数：提取小说内容的场景和分镜
    
    Args:
        novel_content: 小说内容
        project_id: 项目 UUID（用于加载配置和保存结果）
        model: LLM 模型实例
        batch_mode: 是否使用批量模式
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        streaming: 是否启用流式输出
        on_token: 流式输出时的 token 回调函数
        
    Returns:
        提取结果字典
        
    使用示例:
        ```python
        from agents.scene_shot_extractor_agent import extract_scenes
        
        result = extract_scenes(novel_content="小说内容...")
        print(result["formatted_output"])
        ```
    """
    from core.config import create_llm
    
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
                
                # 加载配置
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
    
    # 加载内容
    ctx.extractor.load_content(novel_content)
    
    # 执行提取
    extract_result = ctx.extractor.extract(batch_mode=batch_mode)
    
    if not extract_result.get("success"):
        return extract_result
    
    # 获取完整结果
    full_result = ctx.extractor.get_result()
    
    # 保存到数据库
    if save_to_db and project_id and ctx._db_id:
        save_result = save_extraction_results.invoke({})
        full_result_dict = full_result.to_dict()
        full_result_dict["db_save_result"] = save_result
        return full_result_dict
    
    return full_result.to_dict()


def extract_scenes_from_file(
    file_path: str,
    project_id: Optional[str] = None,
    model: Any = None,
    batch_mode: bool = True,
    verbose: bool = True,
    save_to_db: bool = False,
) -> Dict[str, Any]:
    """
    便捷函数：从文件提取场景和分镜
    
    Args:
        file_path: 小说文件路径
        project_id: 项目 UUID
        model: LLM 模型实例
        batch_mode: 是否使用批量模式
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        
    Returns:
        提取结果字典
        
    使用示例:
        ```python
        from agents.scene_shot_extractor_agent import extract_scenes_from_file
        
        result = extract_scenes_from_file("novel.md")
        print(result["formatted_output"])
        ```
    """
    path = Path(file_path)
    if not path.exists():
        return {"success": False, "error": f"文件不存在: {file_path}"}
    
    try:
        content = path.read_text(encoding="utf-8")
        result = extract_scenes(
            novel_content=content,
            project_id=project_id,
            model=model,
            batch_mode=batch_mode,
            verbose=verbose,
            save_to_db=save_to_db,
        )
        result["source_file"] = str(path)
        return result
    except Exception as e:
        return {"success": False, "error": f"读取文件失败: {str(e)}"}
