# -*- coding: utf-8 -*-
"""
[TOOL] ShotVideoWorker - 分镜视频生成子Agent

无状态的工作者，负责单个分镜的视频生成。
自己查数据库获取素材，智能匹配场景图和角色图，生成视频。

用法:
    from agents.seedance_video_agent.worker import run_shot_video_worker
    
    result = run_shot_video_worker(project_id="xxx", shot_id=1)
    # result = {"shot_id": 1, "video_url": "...", "status": "success"}
"""

import json
from typing import Dict, Any, Optional, List

from langchain_core.tools import tool

# 视频生成工具
from .tools import (
    seedance_lite_reference_to_video_sync,
    seedance_image_to_video_sync,
    seedance_fast_image_to_video_sync,
)


# ============================================================================
# 图片 URL 处理辅助函数
# ============================================================================

def _convert_to_data_uri(url: str) -> str:
    """
    将图片 URL 转换为可供 FAL.ai 使用的格式
    
    FAL.ai API 要求图片必须是以下格式之一：
    1. 公开可访问的 HTTP/HTTPS URL
    2. Base64 Data URI (data:image/xxx;base64,...)
    
    如果输入是本地文件路径，会自动转换为 Base64 Data URI。
    
    Args:
        url: 图片 URL 或本地文件路径
        
    Returns:
        可供 API 使用的 URL 或 Data URI
    """
    import os
    import base64
    import mimetypes
    from pathlib import Path
    
    # 如果已经是 HTTP URL 或 Data URI，直接返回
    if url.startswith(('http://', 'https://', 'data:')):
        return url
    
    # 检查是否是本地文件
    file_path = Path(url)
    if not file_path.exists():
        print(f"  [WARN]️ 文件不存在: {url}")
        return url  # 返回原始值，让上层处理错误
    
    # 读取文件并转换为 Base64
    try:
        # 获取 MIME 类型
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if not mime_type:
            # 根据扩展名猜测
            ext = file_path.suffix.lower()
            mime_map = {
                '.png': 'image/png',
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
                '.gif': 'image/gif',
                '.webp': 'image/webp',
            }
            mime_type = mime_map.get(ext, 'image/png')
        
        # 读取并编码
        with open(file_path, 'rb') as f:
            image_data = f.read()
        
        base64_data = base64.b64encode(image_data).decode('utf-8')
        data_uri = f"data:{mime_type};base64,{base64_data}"
        
        # 打印转换信息（文件名，不含完整路径）
        print(f"  📦 已转换为 Base64: {file_path.name} ({len(image_data) / 1024:.1f}KB)")
        
        return data_uri
        
    except Exception as e:
        print(f"  [WARN]️ 转换 Base64 失败: {e}")
        return url


def _convert_urls_to_data_uri(urls: List[str]) -> List[str]:
    """批量转换 URL 列表"""
    return [_convert_to_data_uri(url) for url in urls]


# ============================================================================
# 数据库查询工具（子Agent专用）
# ============================================================================

def _get_shot_info(shot_id: int, project_id: str) -> Optional[Dict]:
    """获取分镜详细信息"""
    from backend.db_tools.base_tools import (
        get_db_session, set_project_context, Shot, Scene
    )
    
    set_project_context(project_id)
    session = get_db_session()
    
    try:
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        if not shot:
            return None
        
        # 获取关联场景
        scene = session.query(Scene).filter(Scene.id == shot.scene_id).first()
        
        return {
            "id": shot.id,
            "shot_number": shot.shot_number,
            "shot_type": shot.shot_type,
            "camera_angle": shot.camera_angle,
            "camera_movement": shot.camera_movement,
            "action_description": shot.action_description or "",
            "dialogue": shot.dialogue or "",
            "dialogue_speaker": shot.dialogue_speaker or "",
            "image_prompt": shot.image_prompt or "",
            "video_prompt": shot.video_prompt or "",
            "duration_seconds": shot.duration_seconds or 5.0,
            "scene_id": shot.scene_id,
            "scene_name": scene.name if scene else "",
            "scene_description": scene.description if scene else "",
            "scene_atmosphere": scene.atmosphere if scene else "",
        }
    finally:
        session.close()


def _get_scene_images(scene_id: int, project_id: str) -> List[Dict]:
    """获取场景的所有图片（从 scene_camera_angles 表）"""
    from backend.db_tools.base_tools import (
        get_db_session, set_project_context, Scene, SceneCameraAngle
    )
    
    set_project_context(project_id)
    session = get_db_session()
    
    images = []
    try:
        # 获取场景基本信息
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        scene_name = scene.name if scene else "未知场景"
        scene_desc = scene.description if scene else ""
        
        # 获取场景的多角度镜头图片
        angles = session.query(SceneCameraAngle).filter(
            SceneCameraAngle.scene_id == scene_id
        ).all()
        
        for angle in angles:
            if angle.image_url:
                images.append({
                    "url": angle.image_url,
                    "type": "camera_angle",
                    "angle_name": angle.angle_name,
                    "shot_type": angle.shot_type,
                    "description": angle.composition_description or angle.angle_name or scene_desc,
                })
        
        return images
    finally:
        session.close()


def _get_shot_character_images(shot_id: int, project_id: str) -> List[Dict]:
    """获取分镜关联角色的所有图片
    
    获取顺序（优先级递减）:
    1. 从 project_shot_characters 获取显式关联角色
    2. 从分镜的 dialogue_speaker 匹配角色
    3. 从分镜的 action_description 智能匹配角色名
    
    图片从 project_assets 表获取（owner_type='character'）。
    """
    from backend.db_tools.base_tools import (
        get_db_session, set_project_context, Character, ShotCharacter, Shot, ProjectAsset
    )
    
    set_project_context(project_id)
    session = get_db_session()
    
    images = []
    try:
        # 获取当前项目的数据库ID
        from backend.db_tools.base_tools import get_current_db_id
        project_db_id = get_current_db_id()
        
        if not project_db_id:
            return images
        
        # 先获取分镜信息和所有项目角色（供后续匹配使用）
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        all_characters = session.query(Character).filter(
            Character.project_id == project_db_id,
            Character.is_visible == True
        ).all()
        
        character_ids = []
        
        # 方式1: 从 project_shot_characters 获取显式关联角色
        shot_chars = session.query(ShotCharacter).filter(
            ShotCharacter.shot_id == shot_id
        ).all()
        character_ids = [sc.character_id for sc in shot_chars]
        
        # 方式2: 如果没有关联，尝试从 dialogue_speaker 匹配
        if not character_ids and shot and shot.dialogue_speaker:
            speaker = shot.dialogue_speaker.strip()
            for char in all_characters:
                if char.name and (speaker in char.name or char.name in speaker):
                    character_ids.append(char.id)
                    break
        
        # 方式3: 如果仍没有关联，从 action_description 智能匹配角色名
        if not character_ids and shot and shot.action_description:
            action_text = shot.action_description
            matched_chars = []
            for char in all_characters:
                if char.name and char.name in action_text:
                    # 记录匹配位置，靠前的角色可能更重要
                    pos = action_text.find(char.name)
                    matched_chars.append((pos, char.id, char.name))
            
            # 按出现位置排序，取前2个角色
            matched_chars.sort(key=lambda x: x[0])
            character_ids = [c[1] for c in matched_chars[:2]]
            
            if matched_chars:
                char_names = [c[2] for c in matched_chars[:2]]
                print(f"  🎭 从描述中匹配到角色: {', '.join(char_names)}")
        
        # 获取角色信息和图片
        for char_id in character_ids:
            char = session.query(Character).filter(Character.id == char_id).first()
            if not char:
                continue
            
            # 从 project_assets 获取角色图片
            assets = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == "character",
                ProjectAsset.owner_id == char_id,
                ProjectAsset.asset_type == "image",
                ProjectAsset.is_current == True  # 只获取当前版本
            ).order_by(ProjectAsset.created_at.desc()).all()
            
            for asset in assets:
                url = asset.file_url or asset.file_path
                if url:
                    images.append({
                        "url": url,
                        "type": "character",
                        "character_id": char.id,
                        "character_name": char.name,
                        "description": char.appearance or char.name,
                        "view_type": asset.view_type,
                    })
        
        return images
    finally:
        session.close()


def _get_project_style(project_id: str) -> Optional[Dict]:
    """
    获取项目级风格锚点
    
    Returns:
        {
            "base_style": "anime" | "realistic" | ...,
            "style_prompt": "风格提示词",
            "negative_prompt": "负向提示词",
            "lighting_style": "光影风格",
            "color_palette": "色彩方案",
        }
    """
    from backend.db_tools.base_tools import (
        get_db_session, set_project_context, StyleAnchor
    )
    
    set_project_context(project_id)
    session = get_db_session()
    
    try:
        # 获取当前项目的数据库ID
        from backend.db_tools.base_tools import get_current_db_id
        project_db_id = get_current_db_id()
        
        if not project_db_id:
            return None
        
        style = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == project_db_id
        ).first()
        
        if not style:
            return None
        
        return {
            "base_style": style.base_style or "",
            "style_prompt": style.style_prompt or "",
            "negative_prompt": style.negative_prompt or "",
            "lighting_style": style.lighting_style or "",
            "color_palette": style.color_palette or "",
        }
    finally:
        session.close()


# ============================================================================
# 智能匹配逻辑
# ============================================================================

def _select_best_images(
    shot_info: Dict,
    scene_images: List[Dict],
    character_images: List[Dict],
    max_images: int = 2
) -> List[str]:
    """
    智能选择最合适的参考图片
    
    策略：
    1. 优先选择与分镜 shot_type 匹配的场景角度图
    2. 如果分镜有对话，优先选择说话角色的图片
    3. 兜底：选第一张场景图
    """
    selected_urls = []
    
    shot_type = shot_info.get("shot_type", "")
    speaker = shot_info.get("dialogue_speaker", "")
    
    # 1. 优先匹配场景角度
    for img in scene_images:
        if img.get("type") == "camera_angle":
            if img.get("shot_type") == shot_type:
                selected_urls.append(img["url"])
                break
    
    # 2. 如果没有匹配的角度，选第一张场景图
    if not selected_urls and scene_images:
        selected_urls.append(scene_images[0]["url"])
    
    # 3. 选择角色图（优先说话人）
    if speaker and character_images:
        for img in character_images:
            if speaker in img.get("character_name", ""):
                selected_urls.append(img["url"])
                break
    
    # 4. 如果还没满，补充其他角色图
    if len(selected_urls) < max_images and character_images:
        for img in character_images:
            if img["url"] not in selected_urls:
                selected_urls.append(img["url"])
                if len(selected_urls) >= max_images:
                    break
    
    return selected_urls[:max_images]


def _build_video_prompt(
    shot_info: Dict,
    project_style: Optional[Dict] = None
) -> str:
    """
    构建视频生成提示词
    
    会融合项目级风格和分镜信息
    """
    # 优先使用预设的 video_prompt
    if shot_info.get("video_prompt"):
        base_prompt = shot_info["video_prompt"]
    else:
        # 否则根据动作描述构建
        parts = []
        
        if shot_info.get("action_description"):
            parts.append(shot_info["action_description"])
        
        if shot_info.get("dialogue"):
            speaker = shot_info.get("dialogue_speaker", "character")
            parts.append(f"{speaker} says: {shot_info['dialogue']}")
        
        if shot_info.get("camera_movement"):
            parts.append(f"Camera: {shot_info['camera_movement']}")
        
        if shot_info.get("scene_atmosphere"):
            parts.append(f"Atmosphere: {shot_info['scene_atmosphere']}")
        
        base_prompt = ", ".join(parts) if parts else "Natural movement"
    
    # 融合项目风格
    style_parts = [base_prompt]
    
    if project_style:
        # 添加风格提示词
        if project_style.get("style_prompt"):
            style_parts.append(project_style["style_prompt"])
        
        # 添加光影风格
        if project_style.get("lighting_style"):
            style_parts.append(f"lighting: {project_style['lighting_style']}")
        
        # 添加基础风格描述
        if project_style.get("base_style"):
            style_map = {
                "anime": "anime style, cel shading, vibrant colors",
                "realistic": "photorealistic, high detail, natural lighting",
                "comic": "comic book style, bold lines, dynamic colors",
                "watercolor": "watercolor painting style, soft edges, flowing colors",
                "3d": "3D render, smooth surfaces, volumetric lighting",
            }
            style_desc = style_map.get(project_style["base_style"], "")
            if style_desc:
                style_parts.append(style_desc)
    else:
        # 没有项目风格时使用默认质量描述
        style_parts.append("cinematic quality, smooth motion, natural lighting")
    
    return ", ".join(style_parts)


# ============================================================================
# 主函数：执行分镜视频生成
# ============================================================================

def run_shot_video_worker(
    project_id: str,
    shot_id: int,
    video_model: str = "reference",  # reference | image | fast
    timeout: int = 300,
) -> Dict[str, Any]:
    """
    执行单个分镜的视频生成（无状态）
    
    工作流程：
    1. 查询分镜详情
    2. 获取场景图片和角色图片
    3. 智能匹配最佳参考图
    4. 调用视频生成 API
    5. 返回精简结果
    
    Args:
        project_id: 项目 UUID
        shot_id: 分镜 ID
        video_model: 视频生成模型
            - "reference": 多参考图模式 (seedance_lite_reference)
            - "image": 单图模式 (seedance_image_to_video)
            - "fast": 快速模式 (seedance_fast_image_to_video)
        timeout: 超时时间（秒）
    
    Returns:
        {
            "shot_id": int,
            "status": "success" | "failed",
            "video_url": str | None,
            "error": str | None,
        }
    """
    result = {
        "shot_id": shot_id,
        "status": "failed",
        "video_url": None,
        "error": None,
    }
    
    try:
        # Step 1: 获取分镜信息
        shot_info = _get_shot_info(shot_id, project_id)
        if not shot_info:
            result["error"] = f"分镜 {shot_id} 不存在"
            return result
        
        print(f"  [QUEUE] 分镜 #{shot_id}: {shot_info.get('action_description', '')[:50]}...")
        
        # Step 2: 获取素材图片
        scene_images = _get_scene_images(shot_info["scene_id"], project_id)
        character_images = _get_shot_character_images(shot_id, project_id)
        
        print(f"  [IMG] 素材: {len(scene_images)} 张场景图, {len(character_images)} 张角色图")
        
        # Step 2.5: 获取项目风格
        project_style = _get_project_style(project_id)
        if project_style and project_style.get("base_style"):
            print(f"  🎨 项目风格: {project_style['base_style']}")
        
        # Step 3: 智能选择参考图
        reference_urls = _select_best_images(
            shot_info, scene_images, character_images,
            max_images=2 if video_model == "reference" else 1
        )
        
        if not reference_urls:
            result["error"] = "没有可用的参考图片"
            return result
        
        print(f"  [OK] 选中参考图: {len(reference_urls)} 张")
        
        # Step 3.5: 将本地文件路径转换为 Base64 Data URI
        # FAL.ai 需要公开 HTTP URL 或 Base64 Data URI，本地路径无法访问
        reference_urls = _convert_urls_to_data_uri(reference_urls)
        
        # Step 4: 构建视频提示词（融合项目风格）
        video_prompt = _build_video_prompt(shot_info, project_style)
        print(f"  [LOG] 提示词: {video_prompt[:60]}...")
        
        # Step 5: 调用视频生成
        print(f"  🎬 开始生成视频...")
        
        if video_model == "reference" and len(reference_urls) >= 1:
            # 多参考图模式
            video_result = seedance_lite_reference_to_video_sync.invoke({
                "prompt": video_prompt,
                "reference_image_urls": reference_urls,
                "timeout": timeout,
            })
        elif video_model == "fast":
            # 快速模式
            video_result = seedance_fast_image_to_video_sync.invoke({
                "image_url": reference_urls[0],
                "prompt": video_prompt,
                "timeout": timeout,
            })
        else:
            # 单图模式（默认）
            video_result = seedance_image_to_video_sync.invoke({
                "image_url": reference_urls[0],
                "prompt": video_prompt,
                "timeout": timeout,
            })
        
        # 解析结果
        video_data = json.loads(video_result)
        
        if video_data.get("success"):
            result["status"] = "success"
            result["video_url"] = video_data.get("video_url")
            print(f"  [OK] 视频生成成功!")
        else:
            result["error"] = video_data.get("error", "视频生成失败")
            print(f"  ❌ 视频生成失败: {result['error']}")
        
        return result
        
    except Exception as e:
        result["error"] = str(e)
        print(f"  ❌ 异常: {e}")
        return result


# ============================================================================
# 包工头调用的工具（封装为 LangChain Tool）
# ============================================================================

@tool
def dispatch_shot_video(
    project_id: str,
    shot_id: int,
    video_model: str = "reference",
) -> str:
    """
    派发单个分镜的视频生成任务
    
    这是包工头 Agent 调用的工具，会启动子 Agent 执行实际工作。
    子 Agent 会自己查询数据库获取素材，生成视频后返回结果。
    
    Args:
        project_id: 项目 UUID
        shot_id: 分镜 ID
        video_model: 视频模型 - "reference"(多参考图) / "image"(单图) / "fast"(快速)
    
    Returns:
        JSON 格式结果，包含 shot_id, status, video_url
    """
    result = run_shot_video_worker(
        project_id=project_id,
        shot_id=shot_id,
        video_model=video_model,
    )
    return json.dumps(result, ensure_ascii=False)


# ============================================================================
# 导出
# ============================================================================

__all__ = [
    "run_shot_video_worker",
    "dispatch_shot_video",
]
