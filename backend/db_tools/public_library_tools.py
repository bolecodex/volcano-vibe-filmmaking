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
    model: str = "seedream-5.0",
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
        model: 生成模型 - seedream-5.0 / seedream-4.5 / seedream-4.0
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
#                              图片编辑工具
# ============================================================================

@tool
def edit_public_character_preview(
    character_id: int,
    edit_instruction: str,
    image_id: str = "",
    model: str = "seedream-5.0",
    size: str = "2K",
) -> str:
    """
    编辑公共角色的预览图 - 支持换衣服、切换角度、改发型、增加首饰等
    
    基于角色现有图片进行编辑修改，生成新的变体图片。
    支持的编辑类型：
    - 换衣服：修改角色的服装样式和颜色
    - 切换角度：改变视角（正面、侧面、背面、俯视、仰视等）
    - 改发型：修改发型、发色
    - 增加首饰：添加项链、耳环、发饰、帽子等配饰
    - 换表情：修改角色表情（微笑、严肃、忧郁等）
    - 换背景：改变背景颜色或场景
    - 风格转换：二次元、写实、油画风等
    
    Args:
        character_id: 角色 ID
        edit_instruction: 编辑指令，描述要如何修改图片
                         例如: 
                         - "换成红色长裙"
                         - "改成侧面角度"
                         - "加上金色耳环和项链"
                         - "改成马尾辫发型"
                         - "换成微笑表情"
                         - "背景改成蓝色"
        image_id: 要编辑的图片 ID（可选，默认使用主图/最新图片）
        model: 生成模型 - seedream-5.0 / seedream-4.5 / seedream-4.0
        size: 图片尺寸 - 2K / 4K
        
    Returns:
        JSON 格式结果，包含编辑后的新图片路径
    """
    from agents.image_tools import _generate_image_edit_core, _normalize_size
    from backend.services.image_worker import download_image_to_local
    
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
        
        # 2. 获取要编辑的源图片
        source_image_path = None
        current_images = character.images or []
        
        if image_id:
            # 按 ID 查找特定图片
            for img in current_images:
                if img.get("id") == image_id:
                    source_image_path = img.get("file_path")
                    break
            if not source_image_path:
                return json.dumps({
                    "success": False,
                    "error": f"未找到图片 ID: {image_id}"
                }, ensure_ascii=False)
        else:
            # 使用主图或预览图
            if character.preview_image_path:
                source_image_path = character.preview_image_path
            elif current_images:
                # 找主图或第一张
                for img in current_images:
                    if img.get("is_primary"):
                        source_image_path = img.get("file_path")
                        break
                if not source_image_path:
                    source_image_path = current_images[0].get("file_path")
        
        if not source_image_path:
            return json.dumps({
                "success": False,
                "error": "角色没有可编辑的图片，请先生成预览图"
            }, ensure_ascii=False)
        
        # 3. 构建编辑提示词
        # 结合角色信息和编辑指令
        base_prompt = character.prompt or character.appearance or ""
        edit_prompt = f"Based on the input image, {edit_instruction}. Keep the character's identity and key features. {base_prompt}"
        
        # 4. 发送"编辑中"通知
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_IMAGE_GENERATING,
            {
                "id": character_id,
                "message": f"正在编辑「{character.name}」的图片: {edit_instruction}...",
                "action": "edit",
            }
        )
        
        # 5. 调用图生图 API
        result = _generate_image_edit_core(
            prompt=edit_prompt,
            image_urls=[source_image_path],
            image_size=_normalize_size(size),
            num_images=1,
            model=model,
        )
        
        if result.get("success") and result.get("urls"):
            image_url = result["urls"][0]
            
            # 6. 下载图片到本地
            storage_path = _get_public_library_storage_path("characters", character_id)
            filename = f"edit_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            local_path = download_image_to_local(
                url=image_url,
                save_dir=storage_path,
                filename=filename,
                generate_thumbnail=True,
            )
            
            if local_path:
                absolute_path = str(local_path)
                
                # 获取缩略图路径
                thumbnail_path = None
                thumb_dir = storage_path / "thumbnails"
                if thumb_dir.exists():
                    for thumb_file in thumb_dir.glob(f"{filename}*"):
                        thumbnail_path = str(thumb_file)
                        break
                
                # 创建新图片记录（编辑生成的不设为主图）
                new_image = {
                    "id": f"edit_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{character_id}",
                    "file_path": absolute_path,
                    "thumbnail_path": thumbnail_path,
                    "prompt_used": edit_instruction[:200],
                    "source_image_id": image_id or "preview",
                    "edit_type": "image_to_image",
                    "model": model,
                    "is_primary": False,
                    "created_at": datetime.now().isoformat(),
                }
                
                # 添加新图片到 images 列表
                current_images.insert(0, new_image)
                character.images = current_images
                character.updated_at = datetime.now()
                session.commit()
                
                # 7. 发送"编辑完成"通知
                broadcast_sync(
                    SSEEvents.PUBLIC_CHARACTER_IMAGE_COMPLETED,
                    {
                        "id": character_id,
                        "image_path": absolute_path,
                        "image_id": new_image["id"],
                        "total_images": len(current_images),
                        "message": f"「{character.name}」的图片编辑完成",
                        "action": "edit",
                    }
                )
                
                return json.dumps({
                    "success": True,
                    "message": f"已完成角色「{character.name}」的图片编辑: {edit_instruction}",
                    "character_id": character_id,
                    "image_id": new_image["id"],
                    "image_path": absolute_path,
                    "total_images": len(current_images),
                    "edit_instruction": edit_instruction,
                    "tip": "编辑后的图片未设为主图，如需设为主图请调用 set_primary_image"
                }, ensure_ascii=False, indent=2)
            else:
                return json.dumps({
                    "success": True,
                    "message": f"图片编辑成功，但下载到本地失败",
                    "character_id": character_id,
                    "image_url": image_url,
                    "edit_instruction": edit_instruction,
                }, ensure_ascii=False, indent=2)
        else:
            error_msg = result.get("error", "图片编辑失败")
            broadcast_sync(
                SSEEvents.PUBLIC_CHARACTER_IMAGE_FAILED,
                {
                    "id": character_id,
                    "error": error_msg,
                    "action": "edit",
                }
            )
            return json.dumps({
                "success": False,
                "error": error_msg,
                "character_id": character_id,
            }, ensure_ascii=False)
            
    except Exception as e:
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_IMAGE_FAILED,
            {
                "id": character_id,
                "error": str(e),
                "action": "edit",
            }
        )
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def set_primary_image(
    character_id: int,
    image_id: str,
) -> str:
    """
    设置角色的主图（头像）
    
    从角色的多张图片中选择一张作为主图显示。
    
    Args:
        character_id: 角色 ID
        image_id: 要设为主图的图片 ID
        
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
        
        current_images = character.images or []
        found = False
        new_primary_path = None
        
        for img in current_images:
            if img.get("id") == image_id:
                img["is_primary"] = True
                new_primary_path = img.get("file_path")
                found = True
            else:
                img["is_primary"] = False
        
        if not found:
            return json.dumps({
                "success": False,
                "error": f"未找到图片 ID: {image_id}"
            }, ensure_ascii=False)
        
        character.images = current_images
        if new_primary_path:
            character.preview_image_path = new_primary_path
        character.updated_at = datetime.now()
        session.commit()
        
        # 发送更新通知
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_UPDATED,
            {
                "id": character_id,
                "fields": ["preview_image_path", "images"],
                "message": f"已更新角色「{character.name}」的主图",
            }
        )
        
        return json.dumps({
            "success": True,
            "message": f"已将图片设为角色「{character.name}」的主图",
            "character_id": character_id,
            "image_id": image_id,
            "preview_image_path": new_primary_path,
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def list_character_images(
    character_id: int,
) -> str:
    """
    列出角色的所有图片
    
    返回角色的所有生成/编辑的图片列表，包括主图和变体图。
    
    Args:
        character_id: 角色 ID
        
    Returns:
        JSON 格式的图片列表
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
        
        images = character.images or []
        
        return json.dumps({
            "success": True,
            "character_id": character_id,
            "character_name": character.name,
            "total_images": len(images),
            "preview_image_path": character.preview_image_path,
            "images": [
                {
                    "id": img.get("id"),
                    "file_path": img.get("file_path"),
                    "thumbnail_path": img.get("thumbnail_path"),
                    "is_primary": img.get("is_primary", False),
                    "prompt_used": img.get("prompt_used", "")[:50] + "..." if len(img.get("prompt_used", "")) > 50 else img.get("prompt_used", ""),
                    "edit_type": img.get("edit_type", "text_to_image"),
                    "model": img.get("model", "unknown"),
                    "created_at": img.get("created_at"),
                }
                for img in images
            ]
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def delete_character_image(
    character_id: int,
    image_id: str,
) -> str:
    """
    删除角色的一张图片
    
    从角色的图片列表中删除指定图片（不能删除主图）。
    
    Args:
        character_id: 角色 ID
        image_id: 要删除的图片 ID
        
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
        
        current_images = character.images or []
        new_images = []
        deleted = False
        
        for img in current_images:
            if img.get("id") == image_id:
                if img.get("is_primary"):
                    return json.dumps({
                        "success": False,
                        "error": "不能删除主图，请先设置其他图片为主图"
                    }, ensure_ascii=False)
                deleted = True
                # TODO: 可以在这里删除本地文件
            else:
                new_images.append(img)
        
        if not deleted:
            return json.dumps({
                "success": False,
                "error": f"未找到图片 ID: {image_id}"
            }, ensure_ascii=False)
        
        character.images = new_images
        character.updated_at = datetime.now()
        session.commit()
        
        return json.dumps({
            "success": True,
            "message": f"已删除角色「{character.name}」的图片",
            "character_id": character_id,
            "deleted_image_id": image_id,
            "remaining_images": len(new_images),
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                     公共道具库图片生成工具
# ============================================================================

@tool
def generate_public_prop_preview(
    prop_id: int,
    custom_prompt: str = "",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "1:1",
) -> str:
    """
    为公共道具生成预览图
    
    使用道具的 prompt 字段生成图片。如果没有 prompt，会尝试根据描述自动构建。
    
    Args:
        prop_id: 道具 ID
        custom_prompt: 自定义提示词（可选，覆盖道具的 prompt）
        model: 生成模型 - seedream-5.0 / seedream-4.5 / seedream-4.0
        size: 图片尺寸 - 2K / 4K / 1K
        aspect_ratio: 宽高比 - 1:1（方形）/ 3:4 / 16:9
    """
    from backend.services.image_worker import generate_image_sync, download_image_to_local
    
    session = get_db_session()
    try:
        from .base_tools import PublicProp
        prop = session.query(PublicProp).filter(PublicProp.id == prop_id).first()
        if not prop:
            return json.dumps({"success": False, "error": f"道具 ID {prop_id} 不存在"}, ensure_ascii=False)
        
        if custom_prompt:
            prompt = custom_prompt
        elif prop.prompt:
            prompt = prop.prompt
        elif prop.description:
            prompt = f"物品道具特写，{prop.description}，纯色背景，高质量，细节精致"
        else:
            return json.dumps({"success": False, "error": "道具没有 prompt 或描述，无法生成图片。请先更新道具信息。"}, ensure_ascii=False)
        
        broadcast_sync(SSEEvents.PUBLIC_PROP_IMAGE_GENERATING, {"id": prop_id, "message": f"正在为「{prop.name}」生成预览图..."})
        
        result = generate_image_sync(prompt=prompt, model=model, size=size, aspect_ratio=aspect_ratio)
        
        if result.get("success") and result.get("urls"):
            image_url = result["urls"][0]
            storage_path = _get_public_library_storage_path("props", prop_id)
            filename = f"preview_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            local_path = download_image_to_local(url=image_url, save_dir=storage_path, filename=filename, generate_thumbnail=True)
            
            if local_path:
                absolute_path = str(local_path)
                thumbnail_path = None
                thumb_dir = storage_path / "thumbnails"
                if thumb_dir.exists():
                    for tf in thumb_dir.glob(f"{filename}*"):
                        thumbnail_path = str(tf)
                        break
                
                new_image = {
                    "id": f"img_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{prop_id}",
                    "file_path": absolute_path,
                    "thumbnail_path": thumbnail_path,
                    "prompt_used": prompt[:200],
                    "model": model,
                    "is_primary": True,
                    "created_at": datetime.now().isoformat(),
                }
                
                current_images = prop.images or []
                for img in current_images:
                    img["is_primary"] = False
                current_images.insert(0, new_image)
                prop.images = current_images
                prop.preview_image_path = absolute_path
                prop.updated_at = datetime.now()
                session.commit()
                
                broadcast_sync(SSEEvents.PUBLIC_PROP_IMAGE_COMPLETED, {"id": prop_id, "image_path": absolute_path, "message": f"「{prop.name}」的预览图已生成"})
                return json.dumps({"success": True, "message": f"已为道具「{prop.name}」生成预览图", "prop_id": prop_id, "image_path": absolute_path}, ensure_ascii=False, indent=2)
            else:
                prop.preview_image_path = image_url
                prop.updated_at = datetime.now()
                session.commit()
                broadcast_sync(SSEEvents.PUBLIC_PROP_IMAGE_COMPLETED, {"id": prop_id, "image_url": image_url, "message": f"「{prop.name}」的预览图已生成（云端）"})
                return json.dumps({"success": True, "message": f"已为道具「{prop.name}」生成预览图（云端链接）", "prop_id": prop_id, "image_url": image_url}, ensure_ascii=False, indent=2)
        else:
            error_msg = result.get("error", "图片生成失败")
            broadcast_sync(SSEEvents.PUBLIC_PROP_IMAGE_FAILED, {"id": prop_id, "error": error_msg})
            return json.dumps({"success": False, "error": error_msg, "prop_id": prop_id}, ensure_ascii=False)
            
    except Exception as e:
        broadcast_sync(SSEEvents.PUBLIC_PROP_IMAGE_FAILED, {"id": prop_id, "error": str(e)})
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                     公共场景库图片生成工具
# ============================================================================

@tool
def generate_public_scene_preview(
    scene_id: int,
    custom_prompt: str = "",
    model: str = "seedream-5.0",
    size: str = "2K",
    aspect_ratio: str = "16:9",
) -> str:
    """
    为公共场景生成预览图
    
    使用场景的 prompt 字段生成图片。如果没有 prompt，会尝试根据描述自动构建。
    
    Args:
        scene_id: 场景 ID
        custom_prompt: 自定义提示词（可选，覆盖场景的 prompt）
        model: 生成模型 - seedream-5.0 / seedream-4.5 / seedream-4.0
        size: 图片尺寸 - 2K / 4K / 1K
        aspect_ratio: 宽高比 - 16:9（宽屏）/ 1:1 / 3:4
    """
    from backend.services.image_worker import generate_image_sync, download_image_to_local
    
    session = get_db_session()
    try:
        from .base_tools import PublicScene
        scene = session.query(PublicScene).filter(PublicScene.id == scene_id).first()
        if not scene:
            return json.dumps({"success": False, "error": f"场景 ID {scene_id} 不存在"}, ensure_ascii=False)
        
        if custom_prompt:
            prompt = custom_prompt
        elif scene.prompt:
            prompt = scene.prompt
        elif scene.description:
            time_desc = f"，{scene.time_of_day}" if scene.time_of_day else ""
            weather_desc = f"，{scene.weather}" if scene.weather else ""
            atm_desc = f"，{scene.atmosphere}" if scene.atmosphere else ""
            prompt = f"场景背景，{scene.description}{time_desc}{weather_desc}{atm_desc}，无人物，高质量，细节精致"
        elif scene.location:
            prompt = f"场景背景，{scene.location}，无人物，高质量，细节精致"
        else:
            return json.dumps({"success": False, "error": "场景没有 prompt 或描述，无法生成图片。请先更新场景信息。"}, ensure_ascii=False)
        
        broadcast_sync(SSEEvents.PUBLIC_SCENE_IMAGE_GENERATING, {"id": scene_id, "message": f"正在为「{scene.name}」生成预览图..."})
        
        result = generate_image_sync(prompt=prompt, model=model, size=size, aspect_ratio=aspect_ratio)
        
        if result.get("success") and result.get("urls"):
            image_url = result["urls"][0]
            storage_path = _get_public_library_storage_path("scenes", scene_id)
            filename = f"preview_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            local_path = download_image_to_local(url=image_url, save_dir=storage_path, filename=filename, generate_thumbnail=True)
            
            if local_path:
                absolute_path = str(local_path)
                thumbnail_path = None
                thumb_dir = storage_path / "thumbnails"
                if thumb_dir.exists():
                    for tf in thumb_dir.glob(f"{filename}*"):
                        thumbnail_path = str(tf)
                        break
                
                new_image = {
                    "id": f"img_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{scene_id}",
                    "file_path": absolute_path,
                    "thumbnail_path": thumbnail_path,
                    "prompt_used": prompt[:200],
                    "model": model,
                    "is_primary": True,
                    "created_at": datetime.now().isoformat(),
                }
                
                current_images = scene.images or []
                for img in current_images:
                    img["is_primary"] = False
                current_images.insert(0, new_image)
                scene.images = current_images
                scene.preview_image_path = absolute_path
                scene.updated_at = datetime.now()
                session.commit()
                
                broadcast_sync(SSEEvents.PUBLIC_SCENE_IMAGE_COMPLETED, {"id": scene_id, "image_path": absolute_path, "message": f"「{scene.name}」的预览图已生成"})
                return json.dumps({"success": True, "message": f"已为场景「{scene.name}」生成预览图", "scene_id": scene_id, "image_path": absolute_path}, ensure_ascii=False, indent=2)
            else:
                scene.preview_image_path = image_url
                scene.updated_at = datetime.now()
                session.commit()
                broadcast_sync(SSEEvents.PUBLIC_SCENE_IMAGE_COMPLETED, {"id": scene_id, "image_url": image_url, "message": f"「{scene.name}」的预览图已生成（云端）"})
                return json.dumps({"success": True, "message": f"已为场景「{scene.name}」生成预览图（云端链接）", "scene_id": scene_id, "image_url": image_url}, ensure_ascii=False, indent=2)
        else:
            error_msg = result.get("error", "图片生成失败")
            broadcast_sync(SSEEvents.PUBLIC_SCENE_IMAGE_FAILED, {"id": scene_id, "error": error_msg})
            return json.dumps({"success": False, "error": error_msg, "scene_id": scene_id}, ensure_ascii=False)
            
    except Exception as e:
        broadcast_sync(SSEEvents.PUBLIC_SCENE_IMAGE_FAILED, {"id": scene_id, "error": str(e)})
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                     公共道具库工具
# ============================================================================

@tool
def list_public_props(
    category: str = "",
    limit: int = 20,
    offset: int = 0,
) -> str:
    """
    列出公共道具库中的道具
    
    Args:
        category: 分类筛选（可选）- weapon/tool/artifact/vehicle/other
        limit: 返回数量限制
        offset: 偏移量
    """
    session = get_db_session()
    try:
        from .base_tools import PublicProp
        query = session.query(PublicProp).filter(PublicProp.is_public == True)
        if category:
            query = query.filter(PublicProp.category == category)
        total = query.count()
        props = query.order_by(PublicProp.id.desc()).offset(offset).limit(limit).all()
        result = {
            "success": True, "total": total, "count": len(props),
            "props": [{"id": p.id, "name": p.name, "category": p.category, "description": (p.description or "")[:100]} for p in props]
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def get_public_prop(prop_id: int) -> str:
    """获取公共道具详情"""
    session = get_db_session()
    try:
        from .base_tools import PublicProp
        prop = session.query(PublicProp).filter(PublicProp.id == prop_id).first()
        if not prop:
            return json.dumps({"success": False, "error": "道具不存在"}, ensure_ascii=False)
        result = {
            "success": True,
            "prop": {"id": prop.id, "name": prop.name, "category": prop.category, "description": prop.description, "significance": prop.significance, "prompt": prop.prompt, "preview_image_path": prop.preview_image_path, "tags": json.loads(prop.tags_json) if prop.tags_json else []}
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def search_public_props(keyword: str, limit: int = 10) -> str:
    """按关键词搜索公共道具"""
    session = get_db_session()
    try:
        from .base_tools import PublicProp
        query = session.query(PublicProp).filter(PublicProp.is_public == True)
        pattern = f"%{keyword}%"
        query = query.filter((PublicProp.name.like(pattern)) | (PublicProp.description.like(pattern)))
        props = query.limit(limit).all()
        result = {"success": True, "keyword": keyword, "count": len(props), "props": [{"id": p.id, "name": p.name, "category": p.category} for p in props]}
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def create_public_prop(
    name: str,
    category: str = "other",
    description: str = "",
    significance: str = "",
    prompt: str = "",
    tags: str = "",
) -> str:
    """
    创建公共道具
    
    Args:
        name: 道具名称（必填）
        category: 分类 - weapon/tool/artifact/vehicle/other
        description: 描述
        significance: 重要性说明
        prompt: 图片生成提示词（中文）
        tags: 标签，逗号分隔
    """
    session = get_db_session()
    try:
        from .base_tools import PublicProp
        tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
        prop = PublicProp(
            name=name, category=category, description=description,
            significance=significance, prompt=prompt,
            tags_json=json.dumps(tag_list, ensure_ascii=False),
            is_builtin=False, is_public=True, usage_count=0,
            created_by="agent", created_at=datetime.utcnow(), updated_at=datetime.utcnow(),
        )
        session.add(prop)
        session.commit()
        session.refresh(prop)
        broadcast_sync("public_prop:created", {"id": prop.id, "name": prop.name})
        return json.dumps({"success": True, "message": f"道具 '{name}' 创建成功", "prop_id": prop.id}, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def update_public_prop(
    prop_id: int,
    name: str = "",
    category: str = "",
    description: str = "",
    significance: str = "",
    prompt: str = "",
    tags: str = "",
) -> str:
    """更新公共道具信息"""
    session = get_db_session()
    try:
        from .base_tools import PublicProp
        prop = session.query(PublicProp).filter(PublicProp.id == prop_id).first()
        if not prop:
            return json.dumps({"success": False, "error": "道具不存在"}, ensure_ascii=False)
        if prop.is_builtin:
            return json.dumps({"success": False, "error": "内置道具不可编辑"}, ensure_ascii=False)
        updates = {"name": name, "category": category, "description": description, "significance": significance, "prompt": prompt}
        for field, value in updates.items():
            if value:
                setattr(prop, field, value)
        if tags:
            prop.tags_json = json.dumps([t.strip() for t in tags.split(",") if t.strip()], ensure_ascii=False)
        prop.updated_at = datetime.utcnow()
        session.commit()
        return json.dumps({"success": True, "message": f"道具 '{prop.name}' 已更新"}, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def delete_public_prop(prop_id: int) -> str:
    """删除公共道具"""
    session = get_db_session()
    try:
        from .base_tools import PublicProp
        prop = session.query(PublicProp).filter(PublicProp.id == prop_id).first()
        if not prop:
            return json.dumps({"success": False, "error": "道具不存在"}, ensure_ascii=False)
        if prop.is_builtin:
            return json.dumps({"success": False, "error": "内置道具不可删除"}, ensure_ascii=False)
        session.delete(prop)
        session.commit()
        return json.dumps({"success": True, "message": f"道具已删除"}, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                     公共场景库工具
# ============================================================================

@tool
def list_public_scenes(
    category: str = "",
    limit: int = 20,
    offset: int = 0,
) -> str:
    """
    列出公共场景库中的场景
    
    Args:
        category: 分类筛选（可选）- indoor/outdoor/urban/nature/fantasy
        limit: 返回数量限制
        offset: 偏移量
    """
    session = get_db_session()
    try:
        from .base_tools import PublicScene
        query = session.query(PublicScene).filter(PublicScene.is_public == True)
        if category:
            query = query.filter(PublicScene.category == category)
        total = query.count()
        scenes = query.order_by(PublicScene.id.desc()).offset(offset).limit(limit).all()
        result = {
            "success": True, "total": total, "count": len(scenes),
            "scenes": [{"id": s.id, "name": s.name, "category": s.category, "location": (s.location or "")[:80]} for s in scenes]
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def get_public_scene(scene_id: int) -> str:
    """获取公共场景详情"""
    session = get_db_session()
    try:
        from .base_tools import PublicScene
        scene = session.query(PublicScene).filter(PublicScene.id == scene_id).first()
        if not scene:
            return json.dumps({"success": False, "error": "场景不存在"}, ensure_ascii=False)
        result = {
            "success": True,
            "scene": {"id": scene.id, "name": scene.name, "category": scene.category, "location": scene.location, "time_of_day": scene.time_of_day, "weather": scene.weather, "atmosphere": scene.atmosphere, "description": scene.description, "prompt": scene.prompt, "preview_image_path": scene.preview_image_path, "tags": json.loads(scene.tags_json) if scene.tags_json else []}
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def search_public_scenes(keyword: str, limit: int = 10) -> str:
    """按关键词搜索公共场景"""
    session = get_db_session()
    try:
        from .base_tools import PublicScene
        query = session.query(PublicScene).filter(PublicScene.is_public == True)
        pattern = f"%{keyword}%"
        query = query.filter((PublicScene.name.like(pattern)) | (PublicScene.description.like(pattern)) | (PublicScene.location.like(pattern)))
        scenes = query.limit(limit).all()
        result = {"success": True, "keyword": keyword, "count": len(scenes), "scenes": [{"id": s.id, "name": s.name, "category": s.category} for s in scenes]}
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def create_public_scene(
    name: str,
    category: str = "other",
    location: str = "",
    time_of_day: str = "",
    weather: str = "",
    atmosphere: str = "",
    description: str = "",
    prompt: str = "",
    tags: str = "",
) -> str:
    """
    创建公共场景
    
    Args:
        name: 场景名称（必填）
        category: 分类 - indoor/outdoor/urban/nature/fantasy
        location: 地点描述
        time_of_day: 时段 - day/night/dawn/dusk
        weather: 天气 - sunny/rainy/snowy/cloudy
        atmosphere: 氛围描述
        description: 详细描述
        prompt: 图片生成提示词（中文）
        tags: 标签，逗号分隔
    """
    session = get_db_session()
    try:
        from .base_tools import PublicScene
        tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
        scene = PublicScene(
            name=name, category=category, location=location,
            time_of_day=time_of_day, weather=weather, atmosphere=atmosphere,
            description=description, prompt=prompt,
            tags_json=json.dumps(tag_list, ensure_ascii=False),
            is_builtin=False, is_public=True, usage_count=0,
            created_by="agent", created_at=datetime.utcnow(), updated_at=datetime.utcnow(),
        )
        session.add(scene)
        session.commit()
        session.refresh(scene)
        broadcast_sync("public_scene:created", {"id": scene.id, "name": scene.name})
        return json.dumps({"success": True, "message": f"场景 '{name}' 创建成功", "scene_id": scene.id}, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def update_public_scene(
    scene_id: int,
    name: str = "",
    category: str = "",
    location: str = "",
    time_of_day: str = "",
    weather: str = "",
    atmosphere: str = "",
    description: str = "",
    prompt: str = "",
    tags: str = "",
) -> str:
    """更新公共场景信息"""
    session = get_db_session()
    try:
        from .base_tools import PublicScene
        scene = session.query(PublicScene).filter(PublicScene.id == scene_id).first()
        if not scene:
            return json.dumps({"success": False, "error": "场景不存在"}, ensure_ascii=False)
        if scene.is_builtin:
            return json.dumps({"success": False, "error": "内置场景不可编辑"}, ensure_ascii=False)
        updates = {"name": name, "category": category, "location": location, "time_of_day": time_of_day, "weather": weather, "atmosphere": atmosphere, "description": description, "prompt": prompt}
        for field, value in updates.items():
            if value:
                setattr(scene, field, value)
        if tags:
            scene.tags_json = json.dumps([t.strip() for t in tags.split(",") if t.strip()], ensure_ascii=False)
        scene.updated_at = datetime.utcnow()
        session.commit()
        return json.dumps({"success": True, "message": f"场景 '{scene.name}' 已更新"}, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@tool
def delete_public_scene(scene_id: int) -> str:
    """删除公共场景"""
    session = get_db_session()
    try:
        from .base_tools import PublicScene
        scene = session.query(PublicScene).filter(PublicScene.id == scene_id).first()
        if not scene:
            return json.dumps({"success": False, "error": "场景不存在"}, ensure_ascii=False)
        if scene.is_builtin:
            return json.dumps({"success": False, "error": "内置场景不可删除"}, ensure_ascii=False)
        session.delete(scene)
        session.commit()
        return json.dumps({"success": True, "message": f"场景已删除"}, ensure_ascii=False)
    except Exception as e:
        session.rollback()
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                              工具列表导出
# ============================================================================

PUBLIC_LIBRARY_TOOLS = [
    # 查询工具
    list_public_characters,
    get_public_character,
    search_public_characters,
    # 创建/编辑工具
    create_public_character,
    update_public_character,
    delete_public_character,
    # 图片生成工具
    generate_public_character_preview,
    # 图片编辑工具（新增）
    edit_public_character_preview,
    set_primary_image,
    list_character_images,
    delete_character_image,
]

PUBLIC_PROP_TOOLS = [
    list_public_props,
    get_public_prop,
    search_public_props,
    create_public_prop,
    update_public_prop,
    delete_public_prop,
    generate_public_prop_preview,
]

PUBLIC_SCENE_TOOLS = [
    list_public_scenes,
    get_public_scene,
    search_public_scenes,
    create_public_scene,
    update_public_scene,
    delete_public_scene,
    generate_public_scene_preview,
]

__all__ = [
    "PUBLIC_LIBRARY_TOOLS",
    "PUBLIC_PROP_TOOLS",
    "PUBLIC_SCENE_TOOLS",
]
