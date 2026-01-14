# -*- coding: utf-8 -*-
"""
🎭 公共角色库工具

为 PublicCharacterCreatorAgent 提供公共角色的 CRUD 和图片生成能力。

工具列表:
- list_public_characters: 列出公共角色
- get_public_character: 获取角色详情
- create_public_character: 创建公共角色
- update_public_character: 更新公共角色
- delete_public_character: 删除公共角色
- generate_public_character_preview: 生成角色预览图
- search_public_characters: 搜索公共角色
"""

import json
from typing import Optional, List
from datetime import datetime

from langchain_core.tools import tool

from .base_tools import get_db_session, PublicCharacter
from backend.services.notification_service import broadcast_sync
from backend.services.message_registry import SSEEvents


# ============================================================================
#                              查询工具
# ============================================================================

@tool
def list_public_characters(
    category: str = "",
    limit: int = 20,
    offset: int = 0,
) -> str:
    """
    列出公共角色库中的角色
    
    Args:
        category: 分类筛选（可选）- 如 "原创", "古风", "现代", "奇幻"
        limit: 返回数量限制，默认 20
        offset: 偏移量，用于分页
        
    Returns:
        JSON 格式的角色列表
    """
    session = get_db_session()
    try:
        query = session.query(PublicCharacter).filter(
            PublicCharacter.is_public == True
        )
        
        if category:
            query = query.filter(PublicCharacter.category == category)
        
        total = query.count()
        characters = query.order_by(
            PublicCharacter.usage_count.desc(),
            PublicCharacter.created_at.desc()
        ).offset(offset).limit(limit).all()
        
        result = {
            "success": True,
            "total": total,
            "characters": [
                {
                    "id": c.id,
                    "name": c.name,
                    "gender": c.gender,
                    "category": c.category,
                    "personality": c.personality[:50] + "..." if c.personality and len(c.personality) > 50 else c.personality,
                    "preview_image": c.preview_image_path,
                    "usage_count": c.usage_count,
                    "has_prompt": bool(c.prompt),
                }
                for c in characters
            ]
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def get_public_character(character_id: int) -> str:
    """
    获取公共角色的详细信息
    
    Args:
        character_id: 角色 ID
        
    Returns:
        JSON 格式的角色详情
    """
    session = get_db_session()
    try:
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            return json.dumps({
                "success": False,
                "error": f"角色 ID {character_id} 不存在"
            }, ensure_ascii=False)
        
        # 解析 tags
        tags = []
        if character.tags_json:
            try:
                tags = json.loads(character.tags_json)
            except:
                pass
        
        result = {
            "success": True,
            "character": {
                "id": character.id,
                "name": character.name,
                "gender": character.gender,
                "age": character.age,
                "personality": character.personality,
                "appearance": character.appearance,
                "background": character.background,
                "abilities": character.abilities,
                "prompt": character.prompt,
                "voice_description": character.voice_description,
                "category": character.category,
                "tags": tags,
                "preview_image": character.preview_image_path,
                "usage_count": character.usage_count,
                "is_builtin": character.is_builtin,
                "created_at": character.created_at.isoformat() if character.created_at else None,
            }
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def search_public_characters(
    keyword: str,
    limit: int = 10,
) -> str:
    """
    搜索公共角色
    
    Args:
        keyword: 搜索关键词（匹配名称、性格、外貌、背景）
        limit: 返回数量限制
        
    Returns:
        JSON 格式的搜索结果
    """
    session = get_db_session()
    try:
        query = session.query(PublicCharacter).filter(
            PublicCharacter.is_public == True
        )
        
        # 简单的 LIKE 搜索
        search_pattern = f"%{keyword}%"
        query = query.filter(
            (PublicCharacter.name.like(search_pattern)) |
            (PublicCharacter.personality.like(search_pattern)) |
            (PublicCharacter.appearance.like(search_pattern)) |
            (PublicCharacter.background.like(search_pattern))
        )
        
        characters = query.limit(limit).all()
        
        result = {
            "success": True,
            "keyword": keyword,
            "count": len(characters),
            "characters": [
                {
                    "id": c.id,
                    "name": c.name,
                    "gender": c.gender,
                    "category": c.category,
                    "preview_image": c.preview_image_path,
                }
                for c in characters
            ]
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                              创建/更新工具
# ============================================================================

@tool
def create_public_character(
    name: str,
    gender: str = "unknown",
    age: str = "",
    personality: str = "",
    appearance: str = "",
    background: str = "",
    abilities: str = "",
    prompt: str = "",
    voice_description: str = "",
    category: str = "原创",
    tags: str = "",
) -> str:
    """
    创建公共角色
    
    在公共角色库中创建新角色，支持后续导入到任何项目。
    
    重要：prompt 字段是用于图片生成的核心描述，应该包含角色的视觉特征。
    如果用户提供了外貌描述但没有 prompt，应该基于外貌生成 prompt。
    
    Args:
        name: 角色名称（必填）
        gender: 性别 - male/female/unknown
        age: 年龄描述，如 "25岁", "中年", "少女"
        personality: 性格特点
        appearance: 外貌描述（详细的视觉特征）
        background: 背景故事
        abilities: 能力/技能
        prompt: 图片生成提示词（英文，用于 AI 生图）
        voice_description: 声音描述
        category: 分类 - 原创/古风/现代/奇幻/科幻/其他
        tags: 标签，逗号分隔，如 "剑客,武侠,侠义"
        
    Returns:
        JSON 格式结果，包含创建的角色 ID
    """
    session = get_db_session()
    try:
        # 解析标签
        tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
        
        # 创建角色
        character = PublicCharacter(
            name=name,
            gender=gender,
            age=age,
            personality=personality,
            appearance=appearance,
            background=background,
            abilities=abilities,
            prompt=prompt,
            voice_description=voice_description,
            category=category,
            tags_json=json.dumps(tag_list, ensure_ascii=False),
            is_public=True,
            is_builtin=False,
            usage_count=0,
            created_by="agent",
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        
        session.add(character)
        session.commit()
        session.refresh(character)
        
        # 发送 SSE 通知
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_CREATED,
            {
                "id": character.id,
                "name": character.name,
                "category": character.category,
                "message": f"角色「{character.name}」已添加到公共库",
            }
        )
        
        result = {
            "success": True,
            "message": f"已创建公共角色「{character.name}」",
            "character_id": character.id,
            "character": {
                "id": character.id,
                "name": character.name,
                "category": character.category,
                "has_prompt": bool(prompt),
            },
            "next_step": "如果需要生成预览图，请调用 generate_public_character_preview 工具"
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def update_public_character(
    character_id: int,
    name: str = "",
    gender: str = "",
    age: str = "",
    personality: str = "",
    appearance: str = "",
    background: str = "",
    abilities: str = "",
    prompt: str = "",
    voice_description: str = "",
    category: str = "",
    tags: str = "",
) -> str:
    """
    更新公共角色信息
    
    只更新提供的非空字段。
    
    Args:
        character_id: 角色 ID（必填）
        name: 角色名称
        gender: 性别
        age: 年龄描述
        personality: 性格特点
        appearance: 外貌描述
        background: 背景故事
        abilities: 能力/技能
        prompt: 图片生成提示词
        voice_description: 声音描述
        category: 分类
        tags: 标签，逗号分隔
        
    Returns:
        JSON 格式结果
    """
    session = get_db_session()
    try:
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            return json.dumps({
                "success": False,
                "error": f"角色 ID {character_id} 不存在"
            }, ensure_ascii=False)
        
        # 记录更新的字段
        updated_fields = []
        
        if name:
            character.name = name
            updated_fields.append("name")
        if gender:
            character.gender = gender
            updated_fields.append("gender")
        if age:
            character.age = age
            updated_fields.append("age")
        if personality:
            character.personality = personality
            updated_fields.append("personality")
        if appearance:
            character.appearance = appearance
            updated_fields.append("appearance")
        if background:
            character.background = background
            updated_fields.append("background")
        if abilities:
            character.abilities = abilities
            updated_fields.append("abilities")
        if prompt:
            character.prompt = prompt
            updated_fields.append("prompt")
        if voice_description:
            character.voice_description = voice_description
            updated_fields.append("voice_description")
        if category:
            character.category = category
            updated_fields.append("category")
        if tags:
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            character.tags_json = json.dumps(tag_list, ensure_ascii=False)
            updated_fields.append("tags")
        
        if not updated_fields:
            return json.dumps({
                "success": False,
                "error": "没有提供要更新的字段"
            }, ensure_ascii=False)
        
        character.updated_at = datetime.now()
        session.commit()
        
        # 发送 SSE 通知
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_UPDATED,
            {
                "id": character.id,
                "fields": updated_fields,
                "message": f"角色「{character.name}」已更新",
            }
        )
        
        result = {
            "success": True,
            "message": f"已更新角色「{character.name}」的 {len(updated_fields)} 个字段",
            "updated_fields": updated_fields,
            "character_id": character.id,
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def delete_public_character(character_id: int) -> str:
    """
    删除公共角色
    
    注意：只能删除用户创建的角色（is_builtin=False）
    
    Args:
        character_id: 角色 ID
        
    Returns:
        JSON 格式结果
    """
    session = get_db_session()
    try:
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            return json.dumps({
                "success": False,
                "error": f"角色 ID {character_id} 不存在"
            }, ensure_ascii=False)
        
        if character.is_builtin:
            return json.dumps({
                "success": False,
                "error": "内置角色不能删除"
            }, ensure_ascii=False)
        
        name = character.name
        session.delete(character)
        session.commit()
        
        # 发送 SSE 通知
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_DELETED,
            {
                "id": character_id,
                "message": f"角色「{name}」已从公共库删除",
            }
        )
        
        result = {
            "success": True,
            "message": f"已删除角色「{name}」",
            "character_id": character_id,
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                              图片生成工具
# ============================================================================

def _get_public_library_storage_path(entity_type: str, entity_id: int) -> "Path":
    """
    获取公共库资源的本地存储路径
    
    路径结构: {output_root}/public_library/{entity_type}/{entity_id}/
    
    Args:
        entity_type: 实体类型 (characters/props/scenes)
        entity_id: 实体 ID
        
    Returns:
        存储目录的 Path 对象
    """
    from pathlib import Path
    from backend.services.path_service import get_output_root
    
    output_root = get_output_root()
    storage_path = output_root / "public_library" / entity_type / str(entity_id)
    storage_path.mkdir(parents=True, exist_ok=True)
    return storage_path


@tool
def generate_public_character_preview(
    character_id: int,
    custom_prompt: str = "",
    model: str = "seedream-4.5",
    size: str = "2K",
    aspect_ratio: str = "3:4",
) -> str:
    """
    为公共角色生成预览图
    
    使用角色的 prompt 字段生成图片。如果没有 prompt，会尝试根据外貌描述自动构建。
    图片会下载到本地存储，并保存本地路径。
    
    Args:
        character_id: 角色 ID
        custom_prompt: 自定义提示词（可选，会覆盖角色的 prompt）
        model: 生成模型 - seedream-4.5 / seedream-4.0
        size: 图片尺寸 - 2K / 4K / 1K
        aspect_ratio: 宽高比 - 3:4（头像）/ 9:16（全身）/ 1:1（方形）
        
    Returns:
        JSON 格式结果，包含生成的本地图片路径
    """
    from backend.services.image_worker import generate_image_sync, download_image_to_local
    
    session = get_db_session()
    try:
        # 1. 获取角色信息
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            return json.dumps({
                "success": False,
                "error": f"角色 ID {character_id} 不存在"
            }, ensure_ascii=False)
        
        # 2. 构建提示词
        if custom_prompt:
            prompt = custom_prompt
        elif character.prompt:
            prompt = character.prompt
        elif character.appearance:
            # 基于外貌描述构建简单提示词
            prompt = f"character portrait, {character.appearance}, high quality, detailed"
        else:
            return json.dumps({
                "success": False,
                "error": "角色没有 prompt 或外貌描述，无法生成图片。请先更新角色信息。"
            }, ensure_ascii=False)
        
        # 3. 发送"生成中"通知
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_IMAGE_GENERATING,
            {
                "id": character_id,
                "message": f"正在为「{character.name}」生成预览图...",
            }
        )
        
        # 4. 调用图片生成
        result = generate_image_sync(
            prompt=prompt,
            model=model,
            size=size,
            aspect_ratio=aspect_ratio,
        )
        
        if result.get("success") and result.get("urls"):
            image_url = result["urls"][0]
            
            # 5. 下载图片到本地
            storage_path = _get_public_library_storage_path("characters", character_id)
            filename = f"preview_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            local_path = download_image_to_local(
                url=image_url,
                save_dir=storage_path,
                filename=filename,
                generate_thumbnail=True,
            )
            
            if local_path:
                # 6. 保存绝对路径到数据库（前端通过 /api/files/serve 访问）
                absolute_path = str(local_path)
                
                # 获取缩略图路径
                thumbnail_path = None
                thumb_dir = storage_path / "thumbnails"
                if thumb_dir.exists():
                    for thumb_file in thumb_dir.glob(f"{filename}*"):
                        thumbnail_path = str(thumb_file)
                        break
                
                # 创建新图片记录
                new_image = {
                    "id": f"img_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{character_id}",
                    "file_path": absolute_path,
                    "thumbnail_path": thumbnail_path,
                    "prompt_used": prompt[:200] if len(prompt) > 200 else prompt,
                    "model": model,
                    "is_primary": True,  # 新生成的图片默认设为主图
                    "created_at": datetime.now().isoformat(),
                }
                
                # 更新 images_json：将之前的主图取消主图状态，添加新图片
                current_images = character.images or []
                for img in current_images:
                    img["is_primary"] = False  # 取消之前的主图
                current_images.insert(0, new_image)  # 新图片放在最前面
                character.images = current_images
                
                # 同时更新 preview_image_path 为当前主图
                character.preview_image_path = absolute_path
                character.updated_at = datetime.now()
                session.commit()
                
                # 7. 发送"生成完成"通知
                broadcast_sync(
                    SSEEvents.PUBLIC_CHARACTER_IMAGE_COMPLETED,
                    {
                        "id": character_id,
                        "image_path": absolute_path,
                        "image_id": new_image["id"],
                        "total_images": len(current_images),
                        "message": f"「{character.name}」的预览图已生成",
                    }
                )
                
                return json.dumps({
                    "success": True,
                    "message": f"已为角色「{character.name}」生成预览图",
                    "character_id": character_id,
                    "image_id": new_image["id"],
                    "image_path": absolute_path,
                    "total_images": len(current_images),
                    "prompt_used": prompt[:100] + "..." if len(prompt) > 100 else prompt,
                }, ensure_ascii=False, indent=2)
            else:
                # 下载失败，回退到使用 URL
                character.preview_image_path = image_url
                character.updated_at = datetime.now()
                session.commit()
                
                broadcast_sync(
                    SSEEvents.PUBLIC_CHARACTER_IMAGE_COMPLETED,
                    {
                        "id": character_id,
                        "image_url": image_url,
                        "message": f"「{character.name}」的预览图已生成（云端）",
                    }
                )
                
                return json.dumps({
                    "success": True,
                    "message": f"已为角色「{character.name}」生成预览图（下载到本地失败，使用云端链接）",
                    "character_id": character_id,
                    "image_url": image_url,
                    "prompt_used": prompt[:100] + "..." if len(prompt) > 100 else prompt,
                }, ensure_ascii=False, indent=2)
            
        else:
            # 7. 发送"生成失败"通知
            error_msg = result.get("error", "图片生成失败")
            broadcast_sync(
                SSEEvents.PUBLIC_CHARACTER_IMAGE_FAILED,
                {
                    "id": character_id,
                    "error": error_msg,
                }
            )
            
            return json.dumps({
                "success": False,
                "error": error_msg,
                "character_id": character_id,
            }, ensure_ascii=False)
            
    except Exception as e:
        # 发送失败通知
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_IMAGE_FAILED,
            {
                "id": character_id,
                "error": str(e),
            }
        )
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                              工具列表导出
# ============================================================================

PUBLIC_LIBRARY_TOOLS = [
    list_public_characters,
    get_public_character,
    search_public_characters,
    create_public_character,
    update_public_character,
    delete_public_character,
    generate_public_character_preview,
]

__all__ = [
    "list_public_characters",
    "get_public_character",
    "search_public_characters",
    "create_public_character",
    "update_public_character",
    "delete_public_character",
    "generate_public_character_preview",
    "PUBLIC_LIBRARY_TOOLS",
]
