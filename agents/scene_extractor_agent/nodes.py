# -*- coding: utf-8 -*-
"""
🎬 场景提取节点函数

定义 LangGraph 使用的所有节点函数。
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, List

from langchain_core.messages import HumanMessage, SystemMessage
from langsmith import traceable

from core.config import create_llm

from agents.json_utils import parse_json_safely


# ============================================================================
#                              LLM 调用配置
# ============================================================================

# 镜头角度生成的 LLM 调用配置
CAMERA_ANGLE_BASE_TIMEOUT = 120      # 基础超时时间（秒）
CAMERA_ANGLE_TIMEOUT_INCREMENT = 30  # 每次重试增加的超时时间（秒）
CAMERA_ANGLE_MAX_RETRIES = 3         # 最大重试次数
CAMERA_ANGLE_RETRY_DELAYS = [2, 5, 10]  # 指数退避等待时间（秒）

# 并发限制：最多同时进行的 LLM 调用数
MAX_CONCURRENT_LLM_CALLS = 3
_llm_semaphore: asyncio.Semaphore = None
_llm_semaphore_loop: asyncio.AbstractEventLoop = None  # 记录信号量绑定的事件循环


def _get_llm_semaphore() -> asyncio.Semaphore:
    """
    获取 LLM 调用信号量（用于限制并发）
    
    重要：asyncio.Semaphore 会绑定到创建时的事件循环。
    如果在不同的事件循环中使用同一个信号量会报错：
    "Semaphore is bound to a different event loop"
    
    因此需要检查当前事件循环是否与信号量绑定的一致，
    如果不一致则重新创建信号量。
    """
    global _llm_semaphore, _llm_semaphore_loop
    
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        # 没有正在运行的事件循环，返回一个新的信号量
        return asyncio.Semaphore(MAX_CONCURRENT_LLM_CALLS)
    
    # 如果信号量为空，或者绑定的事件循环不是当前的，就重新创建
    if _llm_semaphore is None or _llm_semaphore_loop is not current_loop:
        _llm_semaphore = asyncio.Semaphore(MAX_CONCURRENT_LLM_CALLS)
        _llm_semaphore_loop = current_loop
    
    return _llm_semaphore


def reset_llm_semaphore():
    """重置信号量（用于新的分析任务）"""
    global _llm_semaphore, _llm_semaphore_loop
    _llm_semaphore = None
    _llm_semaphore_loop = None

from .state import (
    ExtractedSceneInfo,
    CameraAngleInfo,
    CameraAngleResult,
    SceneError,
    SceneExtractionState,
    CameraAngleWorkerState,
)
from .prompts import (
    SCENE_EXTRACTION_SYSTEM_PROMPT,
    SCENE_EXTRACTION_USER_PROMPT,
    CAMERA_ANGLE_SYSTEM_PROMPT,
    CAMERA_ANGLE_USER_PROMPT,
    DEFAULT_STYLE_INFO,
)


# ============================================================================
#                              全局 LLM 实例
# ============================================================================

_llm_instance = None


def get_llm():
    """获取 LLM 实例（单例）"""
    global _llm_instance
    if _llm_instance is None:
        _llm_instance = create_llm()
    return _llm_instance


def set_llm(llm):
    """设置 LLM 实例（用于测试或自定义）"""
    global _llm_instance
    _llm_instance = llm


def reset_llm():
    """重置 LLM 实例"""
    global _llm_instance
    _llm_instance = None


# ============================================================================
#                              辅助函数
# ============================================================================

def _get_style_context(style: Dict) -> str:
    """获取风格上下文字符串"""
    if not style:
        return DEFAULT_STYLE_INFO
    
    context = f"风格名称: {style.get('base_style', '自定义风格')}\n"
    
    if style.get("style_description"):
        context += f"style_description: {style['style_description']}\n"
    elif style.get("art_style"):
        context += f"style_description: {style['art_style']}\n"
    elif style.get("style_prompt"):
        context += f"style_description: {style['style_prompt']}\n"
    
    if style.get("style_prompt"):
        context += f"提示词: {style['style_prompt']}\n"
    if style.get("negative_prompt"):
        context += f"负向提示词: {style['negative_prompt']}\n"
    if style.get("lighting_style"):
        context += f"光影风格: {style['lighting_style']}\n"
    
    return context


def _parse_scenes_response(response: str) -> List[ExtractedSceneInfo]:
    """
    解析 LLM 返回的场景列表
    
    增强功能：
    - 支持多种字段名别名（在 ExtractedSceneInfo.from_dict 中处理）
    - 确保场景编号正确递增（即使 LLM 返回的编号不正确）
    - 如果场景名称为空，自动从 source_text 中提取
    """
    result, error = parse_json_safely(response, default=None, repair=True)
    
    if result is None:
        print(f"[WARN]️ 场景解析失败: {error or '无法解析 JSON'}")
        return []
    
    scenes = []
    scenes_data = []
    
    # 处理不同的返回格式
    if isinstance(result, dict):
        scenes_data = result.get("scenes", [])
    elif isinstance(result, list):
        scenes_data = result
    
    for idx, scene_data in enumerate(scenes_data):
        if not isinstance(scene_data, dict):
            continue
        
        scene = ExtractedSceneInfo.from_dict(scene_data)
        
        # 确保场景编号递增（使用索引+1作为正确的编号）
        scene.scene_number = idx + 1
        
        # 如果场景名称仍然为空，生成默认名称
        if not scene.name:
            if scene.location:
                # 使用 location 的前 20 个字符作为名称
                scene.name = scene.location[:20].strip()
            else:
                scene.name = f"场景 {scene.scene_number}"
        
        scenes.append(scene)
    
    return scenes


def _parse_camera_angles_response(
    response: str, 
    scene_id: int
) -> List[CameraAngleInfo]:
    """解析 LLM 返回的镜头角度列表"""
    result, error = parse_json_safely(response, default=None, repair=True)
    
    if result is None:
        return []
    
    angles = []
    angles_data = []
    
    # 处理不同的返回格式
    if isinstance(result, dict):
        angles_data = result.get("angles", result.get("camera_angles", []))
    elif isinstance(result, list):
        angles_data = result
    
    for idx, angle_data in enumerate(angles_data):
        if not isinstance(angle_data, dict):
            continue
        
        # 确保有 angle_index
        if "angle_index" not in angle_data:
            angle_data["angle_index"] = idx
        
        angle = CameraAngleInfo.from_dict(angle_data, scene_id)
        angles.append(angle)
    
    return angles


# ============================================================================
#                              节点函数
# ============================================================================

@traceable(name="load_context_node", run_type="chain")
def load_context_node(state: SceneExtractionState) -> Dict:
    """
    加载项目上下文节点
    
    从数据库加载角色、道具、风格、项目元数据。
    """
    project_id = state.get("project_id")
    
    characters = []
    props = []
    style = {}
    project_meta = {
        "era": "现代",
        "genre": "日常",
        "tone": "温馨",
        "world_setting": "",
    }
    
    if not project_id:
        return {
            "characters": characters,
            "props": props,
            "style": style,
            "project_meta": project_meta,
        }
    
    try:
        from backend.db_tools.base_tools import resolve_project_id, set_project_context
        from backend.models.project_db import (
            Character, Prop, StyleAnchor, StyleTemplate, 
            ProjectMeta, get_project_database
        )
        
        result = resolve_project_id(project_id)
        if not result:
            return {
                "characters": characters,
                "props": props,
                "style": style,
                "project_meta": project_meta,
            }
        
        db_id = result[0]
        set_project_context(project_id)
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            # 加载项目元数据
            meta = session.query(ProjectMeta).filter(
                ProjectMeta.project_id == db_id
            ).first()
            
            if meta:
                project_meta = {
                    "era": meta.era or "现代",
                    "genre": meta.genre or "日常",
                    "tone": meta.tone or "温馨",
                    "world_setting": meta.world_setting or "",
                }
            
            # 加载角色
            chars = session.query(Character).filter(
                Character.project_id == db_id,
                Character.is_visible == True
            ).all()
            
            for char in chars:
                characters.append({
                    "id": char.id,
                    "name": char.name,
                    "aliases": char.name_aliases or [],
                    "gender": char.gender,
                    "role_type": char.role_type,
                    "appearance": char.appearance,
                })
            
            # 加载道具
            props_db = session.query(Prop).filter(
                Prop.project_id == db_id,
                Prop.is_visible == True
            ).all()
            
            for prop in props_db:
                props.append({
                    "id": prop.id,
                    "name": prop.name,
                    "category": prop.category,
                    "description": prop.description,
                })
            
            # 加载风格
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
                    style_description = anchor.art_style or f"{anchor.base_style}风格"
                
                style = {
                    "base_style": anchor.base_style or "",
                    "art_style": anchor.art_style or "",
                    "style_prompt": anchor.style_prompt or "",
                    "style_description": style_description,
                    "negative_prompt": anchor.negative_prompt or "",
                    "lighting_style": anchor.lighting_style or "",
                }
                
        finally:
            session.close()
            
    except ImportError as e:
        print(f"[WARN]️ 无法导入数据库模块: {e}")
    except Exception as e:
        print(f"[WARN]️ 加载上下文失败: {e}")
    
    return {
        "characters": characters,
        "props": props,
        "style": style,
        "project_meta": project_meta,
    }


@traceable(name="extract_scenes_node", run_type="llm")
def extract_scenes_node(state: SceneExtractionState) -> Dict:
    """
    场景提取节点 (Stage 1)
    
    从剧本中提取所有场景的基础信息。
    使用单次 LLM 调用，直接返回 JSON。
    """
    screenplay = state.get("screenplay", "")
    characters = state.get("characters", [])
    props = state.get("props", [])
    style = state.get("style", {})
    project_meta = state.get("project_meta", {})
    
    if not screenplay:
        return {
            "extracted_scenes": [],
            "total_scenes": 0,
            "errors": [SceneError(
                scene_number=0,
                error="剧本内容为空",
                phase="extraction",
            )],
        }
    
    # 构建 Prompt
    characters_json = json.dumps(characters, ensure_ascii=False, indent=2) if characters else "[]"
    props_json = json.dumps(props, ensure_ascii=False, indent=2) if props else "[]"
    style_info = _get_style_context(style)
    
    user_prompt = SCENE_EXTRACTION_USER_PROMPT.format(
        era=project_meta.get("era", "现代"),
        genre=project_meta.get("genre", "日常"),
        tone=project_meta.get("tone", "温馨"),
        world_setting=project_meta.get("world_setting", ""),
        characters_json=characters_json,
        props_json=props_json,
        style_info=style_info,
        screenplay_content=screenplay,
    )
    
    try:
        llm = get_llm()
        
        messages = [
            SystemMessage(content=SCENE_EXTRACTION_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ]
        
        response = llm.invoke(messages)
        response_text = response.content
        
        # 解析场景
        scenes = _parse_scenes_response(response_text)
        
        if not scenes:
            return {
                "extracted_scenes": [],
                "total_scenes": 0,
                "errors": [SceneError(
                    scene_number=0,
                    error="未能解析出场景",
                    phase="extraction",
                )],
            }
        
        return {
            "extracted_scenes": scenes,
            "total_scenes": len(scenes),
        }
        
    except Exception as e:
        return {
            "extracted_scenes": [],
            "total_scenes": 0,
            "errors": [SceneError(
                scene_number=0,
                error=str(e),
                phase="extraction",
            )],
        }


@traceable(name="save_scenes_node", run_type="chain")
def save_scenes_node(state: SceneExtractionState) -> Dict:
    """
    保存场景节点
    
    批量保存场景到数据库，更新 db_scene_id。
    """
    project_id = state.get("project_id")
    scenes = state.get("extracted_scenes", [])
    
    if not project_id or not scenes:
        return {"extracted_scenes": scenes}
    
    try:
        from backend.db_tools.base_tools import resolve_project_id, set_project_context
        from backend.db_tools.scene_tools import clear_project_scenes
        from backend.models.project_db import Scene, get_project_database
        
        result = resolve_project_id(project_id)
        if not result:
            return {"extracted_scenes": scenes}
        
        db_id = result[0]
        set_project_context(project_id)
        
        # 清理旧场景
        try:
            clear_project_scenes.invoke({})
        except:
            pass
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            updated_scenes = []
            
            for scene in scenes:
                # 构建 extra_data
                extra_data = {
                    "scene_type": scene.scene_type,
                    "environment_elements": scene.environment_elements,
                    "spatial_structure": scene.spatial_structure,
                    "lighting_description": scene.lighting_description,
                    "texture_quality": scene.texture_quality,
                    "matched_props": scene.matched_props,
                    "appearing_character_ids": scene.appearing_character_ids,
                }
                
                # 创建场景记录
                db_scene = Scene(
                    project_id=db_id,
                    scene_number=scene.scene_number,
                    name=scene.name,
                    location=scene.location,
                    time_of_day=scene.time_of_day,
                    weather=scene.weather,
                    atmosphere=scene.atmosphere,
                    description=scene.description,
                    source_text=scene.source_text,
                    prompt=scene.prompt,
                    extra_data_json=json.dumps(extra_data, ensure_ascii=False),
                )
                
                session.add(db_scene)
                session.flush()  # 获取 ID
                
                # 更新场景的 db_scene_id
                scene.db_scene_id = db_scene.id
                updated_scenes.append(scene)
            
            session.commit()
            
            return {"extracted_scenes": updated_scenes}
            
        except Exception as e:
            session.rollback()
            print(f"[WARN]️ 保存场景失败: {e}")
            return {"extracted_scenes": scenes}
        finally:
            session.close()
            
    except ImportError as e:
        print(f"[WARN]️ 无法导入数据库模块: {e}")
        return {"extracted_scenes": scenes}


@traceable(name="camera_angle_worker", run_type="llm")
async def camera_angle_worker(state: CameraAngleWorkerState) -> Dict:
    """
    镜头角度生成 Worker 节点（异步版本）
    
    为单个场景生成 3-5 个镜头角度。
    多个 Worker 并行执行，但通过信号量限制并发数。
    
    增强的错误处理：
    - 并发限制（最多同时 3 个 LLM 调用）
    - 动态超时（基础 120 秒，每次重试增加 30 秒）
    - 指数退避重试（2s, 5s, 10s）
    - 最多 3 次重试
    - 解析错误容错
    - 确保返回结构化结果，不抛出异常
    """
    scene = state["scene"]
    style = state.get("style", {})
    
    scene_id = scene.db_scene_id
    scene_number = scene.scene_number
    scene_name = getattr(scene, 'name', f'场景{scene_number}')
    
    # 辅助函数：创建失败结果
    def make_failure_result(error_msg: str) -> Dict:
        return {
            "camera_angle_results": [CameraAngleResult(
                scene_id=scene_id or 0,
                scene_number=scene_number,
                angles=[],
                success=False,
                error=error_msg,
            )],
        }
    
    if scene_id is None:
        return make_failure_result("场景未保存到数据库")
    
    # 获取信号量，限制并发 LLM 调用
    semaphore = _get_llm_semaphore()
    
    async with semaphore:
        try:
            llm = get_llm()
            
            # 构建 Prompt
            style_info = _get_style_context(style)
            
            matched_props = scene.matched_props
            if isinstance(matched_props, list) and matched_props:
                # 防御性编程：确保所有元素都转换为字符串
                matched_props_str = "、".join(str(p) for p in matched_props if p)
                if not matched_props_str:
                    matched_props_str = "无"
            else:
                matched_props_str = str(matched_props) if matched_props else "无"
            
            user_prompt = CAMERA_ANGLE_USER_PROMPT.format(
                scene_id=scene_id,
                scene_name=scene.name,
                scene_type=scene.scene_type,
                location=scene.location,
                time_of_day=scene.time_of_day,
                weather=scene.weather,
                atmosphere=scene.atmosphere,
                environment_elements=scene.environment_elements,
                spatial_structure=scene.spatial_structure,
                lighting_description=scene.lighting_description,
                texture_quality=scene.texture_quality,
                matched_props=matched_props_str,
                style_info=style_info,
            )
            
            messages = [
                SystemMessage(content=CAMERA_ANGLE_SYSTEM_PROMPT),
                HumanMessage(content=user_prompt),
            ]
            
            # 带动态超时和指数退避重试的 LLM 调用
            last_error = None
            response_text = None
            
            for attempt in range(CAMERA_ANGLE_MAX_RETRIES):
                # 动态超时：每次重试增加超时时间
                current_timeout = CAMERA_ANGLE_BASE_TIMEOUT + (attempt * CAMERA_ANGLE_TIMEOUT_INCREMENT)
                
                try:
                    response = await asyncio.wait_for(
                        llm.ainvoke(messages),
                        timeout=current_timeout
                    )
                    response_text = response.content
                    break  # 成功，跳出重试循环
                except asyncio.TimeoutError:
                    last_error = f"LLM 调用超时 ({current_timeout}秒)"
                    if attempt < CAMERA_ANGLE_MAX_RETRIES - 1:
                        retry_delay = CAMERA_ANGLE_RETRY_DELAYS[attempt] if attempt < len(CAMERA_ANGLE_RETRY_DELAYS) else 10
                        print(f"   [WARN]️ 场景 {scene_name} 超时，{retry_delay}秒后重试 ({attempt + 2}/{CAMERA_ANGLE_MAX_RETRIES})...")
                        await asyncio.sleep(retry_delay)  # 指数退避等待
                    continue
                except Exception as e:
                    last_error = str(e)
                    if attempt < CAMERA_ANGLE_MAX_RETRIES - 1:
                        retry_delay = CAMERA_ANGLE_RETRY_DELAYS[attempt] if attempt < len(CAMERA_ANGLE_RETRY_DELAYS) else 10
                        print(f"   [WARN]️ 场景 {scene_name} 失败，{retry_delay}秒后重试 ({attempt + 2}/{CAMERA_ANGLE_MAX_RETRIES}): {e}")
                        await asyncio.sleep(retry_delay)
                    continue
            
            # 如果所有重试都失败
            if response_text is None:
                print(f"   ❌ 场景 {scene_name} 镜头角度生成失败: {last_error}")
                return make_failure_result(last_error or "LLM 调用失败")
            
            # 解析镜头角度（带容错）
            try:
                angles = _parse_camera_angles_response(response_text, scene_id)
            except Exception as parse_error:
                print(f"   ❌ 场景 {scene_name} 镜头角度解析失败: {parse_error}")
                return make_failure_result(f"解析失败: {parse_error}")
            
            # 检查是否解析出有效结果
            if not angles:
                print(f"   [WARN]️ 场景 {scene_name} 未能解析出镜头角度")
                return make_failure_result("未能解析出有效的镜头角度")
            
            result = CameraAngleResult(
                scene_id=scene_id,
                scene_number=scene_number,
                angles=angles,
                success=True,
            )
            
            return {
                "camera_angle_results": [result],
            }
            
        except Exception as e:
            # 兜底异常处理：确保不会抛出未处理的异常导致整个 Graph 中断
            error_msg = f"未预期的错误: {str(e)}"
            print(f"   ❌ 场景 {scene_name} 镜头角度生成异常: {error_msg}")
            return make_failure_result(error_msg)


@traceable(name="aggregate_and_save_node", run_type="chain")
def aggregate_and_save_node(state: SceneExtractionState) -> Dict:
    """
    聚合并保存节点
    
    合并所有 Worker 的结果，批量保存镜头角度到数据库。
    """
    project_id = state.get("project_id")
    camera_angle_results = state.get("camera_angle_results", [])
    extracted_scenes = state.get("extracted_scenes", [])
    errors = state.get("errors", [])
    
    total_angles = 0
    saved_count = 0
    
    # 统计总镜头数
    for result in camera_angle_results:
        if result.success:
            total_angles += len(result.angles)
    
    # 保存到数据库
    if project_id and camera_angle_results:
        try:
            from backend.db_tools.base_tools import set_project_context
            from backend.models.project_db import SceneCameraAngle, get_project_database
            
            set_project_context(project_id)
            
            db = get_project_database()
            session = db.get_session()
            
            try:
                for result in camera_angle_results:
                    if not result.success:
                        continue
                    
                    for angle in result.angles:
                        db_angle = SceneCameraAngle(
                            scene_id=angle.scene_id,
                            angle_index=angle.angle_index,
                            angle_name=angle.angle_name,
                            shot_type=angle.shot_type,
                            camera_position=angle.camera_position,
                            camera_height=angle.camera_height,
                            focal_length=angle.focal_length,
                            shooting_distance=angle.shooting_distance,
                            depth_of_field=angle.depth_of_field,
                            focus_point=angle.focus_point,
                            camera_angle_sentence=angle.camera_angle_sentence,
                            composition_description=angle.composition_description,
                            prompt=angle.prompt,
                        )
                        session.add(db_angle)
                        saved_count += 1
                
                session.commit()
                
            except Exception as e:
                session.rollback()
                print(f"[WARN]️ 保存镜头角度失败: {e}")
            finally:
                session.close()
                
        except ImportError as e:
            print(f"[WARN]️ 无法导入数据库模块: {e}")
    
    # 构建最终结果
    scene_ids = [s.db_scene_id for s in extracted_scenes if s.db_scene_id]
    
    final_result = {
        "success": len(errors) == 0 or len(camera_angle_results) > 0,
        "scene_ids": scene_ids,
        "scenes_count": len(extracted_scenes),
        "total_angles": total_angles,
        "total_camera_angles": total_angles,  # 兼容旧 API
        "saved_count": saved_count,
        "errors": [e.to_dict() for e in errors],
    }
    
    return {
        "total_angles": total_angles,
        "final_result": final_result,
    }


# ============================================================================
#                              导出
# ============================================================================

__all__ = [
    "get_llm",
    "set_llm",
    "reset_llm",
    "load_context_node",
    "extract_scenes_node",
    "save_scenes_node",
    "camera_angle_worker",
    "aggregate_and_save_node",
]

