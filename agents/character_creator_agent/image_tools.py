# -*- coding: utf-8 -*-
"""
🎨 角色绘图工具

提供角色创建 Agent 使用的图像生成工具:
- 生成角色头像
- 生成角色全身照
- 重新生成图片
- 查询图片状态
"""

import os
import json
import sqlite3
from typing import Optional
from datetime import datetime
from pathlib import Path

from langchain_core.tools import tool

# 导入底层图像生成函数
from agents.image_tools import (
    _generate_image_core,
    _generate_image_edit_core,
    _normalize_size,
    _image_to_data_url,
)


# ============================================================================
# 数据库配置
# ============================================================================

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "novel_analysis.db")
DB_PATH = os.path.abspath(DB_PATH)

# 图片保存目录
IMAGE_OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "output", "character_images")
IMAGE_OUTPUT_DIR = os.path.abspath(IMAGE_OUTPUT_DIR)


def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_output_dir(character_id: int) -> Path:
    """确保角色图片输出目录存在"""
    output_dir = Path(IMAGE_OUTPUT_DIR) / str(character_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


# ============================================================================
# 辅助函数
# ============================================================================

def _get_character_by_id(character_id: int) -> Optional[dict]:
    """根据 ID 获取角色信息"""
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM characters WHERE id = ?", (character_id,))
        row = cursor.fetchone()
        if row:
            return dict(row)
        return None
    finally:
        conn.close()


def _update_character_image(
    character_id: int,
    image_url: str,
    image_path: str,
    image_type: str = "portrait",
    status: str = "completed"
) -> bool:
    """更新角色图片信息到数据库"""
    conn = get_db()
    cursor = conn.cursor()
    try:
        # 更新图片 URL 和状态
        if image_type == "portrait":
            cursor.execute("""
                UPDATE characters 
                SET front_image_url = ?, 
                    image_status = ?,
                    updated_at = ?
                WHERE id = ?
            """, (image_url, status, datetime.now().isoformat(), character_id))
        else:
            # 全身照存到 metadata 或其他字段
            # 这里先只更新 front_image_url 字段
            cursor.execute("""
                UPDATE characters 
                SET image_status = ?,
                    updated_at = ?
                WHERE id = ?
            """, (status, datetime.now().isoformat(), character_id))
        
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        print(f"更新数据库失败: {e}")
        return False
    finally:
        conn.close()


def _build_portrait_prompt(character: dict) -> str:
    """
    根据角色信息构建头像生成提示词
    
    优先使用数据库中的 prompt 字段，如果没有则自动生成
    """
    # 如果数据库中已有提示词，直接使用
    if character.get("prompt"):
        base_prompt = character["prompt"]
    else:
        # 自动生成提示词
        parts = []
        
        # 性别
        gender = character.get("gender", "")
        if gender in ["女性", "female"]:
            parts.append("1 girl")
        elif gender in ["男性", "male"]:
            parts.append("1 boy")
        else:
            parts.append("1 person")
        
        parts.append("solo")
        
        # 年龄段
        age_group = character.get("age_group", "")
        age_map = {
            "儿童": "child",
            "青少年": "teenager", 
            "青年": "young adult",
            "中年": "middle-aged",
            "老年": "elderly"
        }
        if age_group in age_map:
            parts.append(age_map[age_group])
        
        # 性格/语调
        if character.get("tone"):
            parts.append(character["tone"])
        
        base_prompt = ", ".join(parts)
    
    # 添加风格标签
    style = character.get("style", "")
    style_map = {
        "日系动漫风": "anime style, detailed anime art",
        "国风仙侠": "chinese fantasy style, xianxia, ink painting style",
        "写实风格": "realistic, photorealistic, detailed",
        "Q版萌系": "chibi style, cute, kawaii",
        "赛博朋克": "cyberpunk style, neon lights, futuristic",
        "欧美奇幻": "western fantasy style, detailed armor"
    }
    style_tags = style_map.get(style, "anime style, high quality")
    
    # 头像特定的构图提示
    portrait_tags = "portrait, upper body, face focus, looking at viewer, simple background"
    quality_tags = "masterpiece, best quality, highly detailed"
    
    full_prompt = f"{quality_tags}, {style_tags}, {base_prompt}, {portrait_tags}"
    return full_prompt


def _build_full_body_prompt(character: dict) -> str:
    """
    根据角色信息构建全身照生成提示词
    """
    # 获取基础提示词
    if character.get("prompt"):
        base_prompt = character["prompt"]
    else:
        parts = []
        gender = character.get("gender", "")
        if gender in ["女性", "female"]:
            parts.append("1 girl")
        elif gender in ["男性", "male"]:
            parts.append("1 boy")
        else:
            parts.append("1 person")
        parts.append("solo")
        if character.get("tone"):
            parts.append(character["tone"])
        base_prompt = ", ".join(parts)
    
    # 风格标签
    style = character.get("style", "")
    style_map = {
        "日系动漫风": "anime style, detailed anime art",
        "国风仙侠": "chinese fantasy style, xianxia, ink painting style",
        "写实风格": "realistic, photorealistic, detailed",
        "Q版萌系": "chibi style, cute, kawaii",
        "赛博朋克": "cyberpunk style, neon lights, futuristic",
        "欧美奇幻": "western fantasy style, detailed armor"
    }
    style_tags = style_map.get(style, "anime style, high quality")
    
    # 全身照特定的构图提示
    full_body_tags = "full body, standing, dynamic pose, detailed background"
    quality_tags = "masterpiece, best quality, highly detailed"
    
    full_prompt = f"{quality_tags}, {style_tags}, {base_prompt}, {full_body_tags}"
    return full_prompt


# ============================================================================
# LangChain 工具定义
# ============================================================================

@tool
def generate_character_portrait(character_id: int) -> str:
    """
    为指定角色生成头像图片
    
    根据角色的 prompt 和属性自动生成高质量头像。
    生成的图片会自动保存到本地，并更新数据库记录。
    
    Args:
        character_id: 角色ID（使用 get_character_detail 可以查看角色ID）
        
    Returns:
        生成结果，包含图片URL和保存路径
    """
    # 1. 获取角色信息
    character = _get_character_by_id(character_id)
    if not character:
        return json.dumps({
            "success": False,
            "error": f"未找到 ID 为 {character_id} 的角色"
        }, ensure_ascii=False)
    
    character_name = character.get("name", "未知角色")
    
    # 2. 构建提示词
    prompt = _build_portrait_prompt(character)
    
    # 3. 确保输出目录存在
    output_dir = ensure_output_dir(character_id)
    filename_prefix = f"{character_name}_portrait"
    
    # 4. 调用图像生成 API
    result = _generate_image_core(
        prompt=prompt,
        image_size="auto_2K",
        aspect_ratio="3:4",  # 头像使用 3:4 比例
        num_images=1,
        save_to_path=str(output_dir),
        filename_prefix=filename_prefix,
    )
    
    if not result.get("success"):
        return json.dumps({
            "success": False,
            "error": result.get("error", "图像生成失败"),
            "character_name": character_name,
        }, ensure_ascii=False, indent=2)
    
    # 5. 更新数据库
    image_url = result.get("urls", [None])[0]
    image_path = result.get("files", [None])[0] if result.get("files") else None
    
    if image_url:
        _update_character_image(
            character_id=character_id,
            image_url=image_url,
            image_path=image_path or "",
            image_type="portrait",
            status="completed"
        )
    
    return json.dumps({
        "success": True,
        "character_id": character_id,
        "character_name": character_name,
        "image_type": "portrait",
        "image_url": image_url,
        "image_path": image_path,
        "prompt_used": prompt[:100] + "..." if len(prompt) > 100 else prompt,
        "message": f"[OK] 角色「{character_name}」的头像已生成！"
    }, ensure_ascii=False, indent=2)


@tool
def generate_character_full_body(character_id: int) -> str:
    """
    为指定角色生成全身照（基于已有头像进行图生图）
    
    需要先生成头像，然后基于头像生成全身照以保持角色一致性。
    如果没有头像，会提示先生成头像。
    
    Args:
        character_id: 角色ID
        
    Returns:
        生成结果，包含图片URL和保存路径
    """
    # 1. 获取角色信息
    character = _get_character_by_id(character_id)
    if not character:
        return json.dumps({
            "success": False,
            "error": f"未找到 ID 为 {character_id} 的角色"
        }, ensure_ascii=False)
    
    character_name = character.get("name", "未知角色")
    
    # 2. 检查是否已有头像
    output_dir = ensure_output_dir(character_id)
    portrait_files = list(output_dir.glob(f"{character_name}_portrait*.png"))
    if not portrait_files:
        portrait_files = list(output_dir.glob(f"{character_name}_portrait*.jpg"))
    
    # 也可以检查数据库中的 front_image_url
    portrait_url = character.get("front_image_url")
    
    if not portrait_files and not portrait_url:
        return json.dumps({
            "success": False,
            "error": f"角色「{character_name}」还没有头像，请先使用 generate_character_portrait 生成头像",
            "suggestion": "先调用 generate_character_portrait 生成头像，然后再生成全身照"
        }, ensure_ascii=False, indent=2)
    
    # 3. 获取头像路径（优先使用本地文件）
    if portrait_files:
        portrait_path = str(portrait_files[0])
    else:
        portrait_path = portrait_url
    
    # 4. 构建全身照提示词
    prompt = _build_full_body_prompt(character)
    
    # 5. 准备图生图
    filename_prefix = f"{character_name}_fullbody"
    
    # 处理图片输入
    if portrait_path.startswith("http"):
        image_urls = [portrait_path]
    else:
        # 本地文件转 base64
        try:
            image_urls = [_image_to_data_url(portrait_path)]
        except Exception as e:
            return json.dumps({
                "success": False,
                "error": f"读取头像文件失败: {e}"
            }, ensure_ascii=False)
    
    # 6. 调用图生图 API
    result = _generate_image_edit_core(
        prompt=prompt,
        image_urls=image_urls,
        image_size="auto_2K",
        aspect_ratio="9:16",  # 全身照使用 9:16 比例
        num_images=1,
        save_to_path=str(output_dir),
        filename_prefix=filename_prefix,
    )
    
    if not result.get("success"):
        return json.dumps({
            "success": False,
            "error": result.get("error", "图像生成失败"),
            "character_name": character_name,
        }, ensure_ascii=False, indent=2)
    
    # 7. 获取结果
    image_url = result.get("urls", [None])[0]
    image_path = result.get("files", [None])[0] if result.get("files") else None
    
    return json.dumps({
        "success": True,
        "character_id": character_id,
        "character_name": character_name,
        "image_type": "full_body",
        "image_url": image_url,
        "image_path": image_path,
        "reference_image": portrait_path[:50] + "..." if len(portrait_path) > 50 else portrait_path,
        "prompt_used": prompt[:100] + "..." if len(prompt) > 100 else prompt,
        "message": f"[OK] 角色「{character_name}」的全身照已生成！"
    }, ensure_ascii=False, indent=2)


@tool
def regenerate_character_image(
    character_id: int,
    image_type: str = "portrait",
    custom_prompt: str = ""
) -> str:
    """
    重新生成角色图片
    
    可以使用自定义提示词覆盖数据库中的提示词进行重新生成。
    
    Args:
        character_id: 角色ID
        image_type: 图片类型 - "portrait"(头像) 或 "full_body"(全身照)
        custom_prompt: 自定义提示词（可选，留空则使用数据库中的提示词）
        
    Returns:
        生成结果
    """
    # 获取角色信息
    character = _get_character_by_id(character_id)
    if not character:
        return json.dumps({
            "success": False,
            "error": f"未找到 ID 为 {character_id} 的角色"
        }, ensure_ascii=False)
    
    character_name = character.get("name", "未知角色")
    
    # 如果提供了自定义提示词，临时覆盖
    if custom_prompt:
        character["prompt"] = custom_prompt
    
    # 根据类型调用不同的生成函数
    if image_type == "portrait":
        # 直接调用内部逻辑
        prompt = _build_portrait_prompt(character)
        output_dir = ensure_output_dir(character_id)
        
        # 添加时间戳避免覆盖
        timestamp = datetime.now().strftime("%H%M%S")
        filename_prefix = f"{character_name}_portrait_{timestamp}"
        
        result = _generate_image_core(
            prompt=prompt,
            image_size="auto_2K",
            aspect_ratio="3:4",
            num_images=1,
            save_to_path=str(output_dir),
            filename_prefix=filename_prefix,
        )
        
        if result.get("success"):
            image_url = result.get("urls", [None])[0]
            image_path = result.get("files", [None])[0]
            if image_url:
                _update_character_image(
                    character_id=character_id,
                    image_url=image_url,
                    image_path=image_path or "",
                    image_type="portrait",
                    status="completed"
                )
            
            return json.dumps({
                "success": True,
                "character_id": character_id,
                "character_name": character_name,
                "image_type": "portrait",
                "image_url": image_url,
                "image_path": image_path,
                "prompt_used": prompt[:100] + "..." if len(prompt) > 100 else prompt,
                "message": f"[OK] 已重新生成角色「{character_name}」的头像！"
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "success": False,
                "error": result.get("error", "重新生成失败")
            }, ensure_ascii=False)
    
    elif image_type == "full_body":
        # 全身照需要先有头像
        return generate_character_full_body.invoke({"character_id": character_id})
    
    else:
        return json.dumps({
            "success": False,
            "error": f"不支持的图片类型: {image_type}，请使用 'portrait' 或 'full_body'"
        }, ensure_ascii=False)


@tool
def get_character_image_status(character_id: int) -> str:
    """
    获取角色的图片生成状态和URL
    
    Args:
        character_id: 角色ID
        
    Returns:
        角色图片状态信息
    """
    character = _get_character_by_id(character_id)
    if not character:
        return json.dumps({
            "success": False,
            "error": f"未找到 ID 为 {character_id} 的角色"
        }, ensure_ascii=False)
    
    character_name = character.get("name", "未知角色")
    image_status = character.get("image_status", "pending")
    front_image_url = character.get("front_image_url")
    
    # 检查本地文件
    output_dir = Path(IMAGE_OUTPUT_DIR) / str(character_id)
    local_files = []
    if output_dir.exists():
        for f in output_dir.glob("*.png"):
            local_files.append(str(f))
        for f in output_dir.glob("*.jpg"):
            local_files.append(str(f))
    
    status_emoji = {
        "pending": "⏳",
        "processing": "[POLL]",
        "completed": "[OK]",
        "failed": "❌"
    }
    
    return json.dumps({
        "success": True,
        "character_id": character_id,
        "character_name": character_name,
        "image_status": image_status,
        "status_display": f"{status_emoji.get(image_status, '❓')} {image_status}",
        "front_image_url": front_image_url,
        "local_files": local_files,
        "has_portrait": front_image_url is not None or any("portrait" in f for f in local_files),
        "has_full_body": any("fullbody" in f or "full_body" in f for f in local_files),
    }, ensure_ascii=False, indent=2)


@tool
def preview_character_prompt(character_id: int, image_type: str = "portrait") -> str:
    """
    预览角色的绘画提示词（不生成图片）
    
    用于在生成前查看和确认提示词内容。
    
    Args:
        character_id: 角色ID
        image_type: 图片类型 - "portrait"(头像) 或 "full_body"(全身照)
        
    Returns:
        将用于生成的提示词
    """
    character = _get_character_by_id(character_id)
    if not character:
        return json.dumps({
            "success": False,
            "error": f"未找到 ID 为 {character_id} 的角色"
        }, ensure_ascii=False)
    
    character_name = character.get("name", "未知角色")
    
    if image_type == "portrait":
        prompt = _build_portrait_prompt(character)
    elif image_type == "full_body":
        prompt = _build_full_body_prompt(character)
    else:
        return json.dumps({
            "success": False,
            "error": f"不支持的图片类型: {image_type}"
        }, ensure_ascii=False)
    
    return json.dumps({
        "success": True,
        "character_id": character_id,
        "character_name": character_name,
        "image_type": image_type,
        "prompt": prompt,
        "prompt_length": len(prompt),
        "message": f"[LOG] 以上是角色「{character_name}」的 {image_type} 提示词，确认无误后可以开始生成图片。"
    }, ensure_ascii=False, indent=2)


# ============================================================================
# 工具列表
# ============================================================================

CHARACTER_IMAGE_TOOLS = [
    generate_character_portrait,
    generate_character_full_body,
    regenerate_character_image,
    get_character_image_status,
    preview_character_prompt,
]


__all__ = [
    "generate_character_portrait",
    "generate_character_full_body", 
    "regenerate_character_image",
    "get_character_image_status",
    "preview_character_prompt",
    "CHARACTER_IMAGE_TOOLS",
]

