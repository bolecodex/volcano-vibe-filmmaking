# -*- coding: utf-8 -*-
"""
🎨 图像生成服务

统一的图像生成服务，消除 API 层和工具层的重复代码。

服务职责:
- 单实体图片生成 (generate_single)
- 批量图片生成 (generate_batch)
- 同步执行处理 (内部)
- 提示词自动构建 (内部)
"""

import json
from datetime import datetime
from typing import Optional, Dict, Any, List, Type
from pathlib import Path

from sqlalchemy import and_, exists

from backend.models.project_db import (
    Character, Prop, Scene, Shot, ProjectAsset,
    ShotCharacter, ShotProp, SceneCameraAngle
)
from backend.db_tools.base_tools import (
    get_db_session, get_current_db_id, get_current_project_id,
    set_project_context, now_datetime, generate_uuid
)
from backend.db_tools.asset_tools import create_asset, set_asset_status
from backend.db_tools.queue_tools import create_task, create_batch


# ============================================================================
#                              实体类型配置
# ============================================================================

ENTITY_CONFIG = {
    "character": {
        "model_class": Character,
        "asset_category": "portrait",
        "default_view_type": "front",
        "default_aspect_ratio": "3:4",
        "id_field": "character_id",
        "name_field": "name",
        "prompt_field": "prompt",
        "description_fields": ["appearance"],
    },
    "scene": {
        "model_class": Scene,
        "asset_category": "background",
        "default_view_type": "wide",
        "default_aspect_ratio": "16:9",
        "id_field": "scene_id",
        "name_field": "name",
        "prompt_field": "prompt",
        "description_fields": ["description"],
    },
    "shot": {
        "model_class": Shot,
        "asset_category": "keyframe",
        "default_view_type": "wide",
        "default_aspect_ratio": "16:9",
        "id_field": "shot_id",
        "name_field": "shot_number",
        "prompt_field": "image_prompt",
        "description_fields": ["action_description"],
    },
    "prop": {
        "model_class": Prop,
        "asset_category": "item",
        "default_view_type": "front",
        "default_aspect_ratio": "1:1",
        "id_field": "prop_id",
        "name_field": "name",
        "prompt_field": "prompt",
        "description_fields": ["description"],
    },
}

# 视角提示词映射
VIEW_TYPE_PROMPTS = {
    # 角色视角
    "front": "portrait, upper body, face focus, looking at viewer",
    "side": "side view, profile, looking away",
    "back": "from behind, back view",
    "full_body": "full body, standing, dynamic pose",
    # 道具视角
    "detail": "close-up, detailed",
    # 场景角度
    "wide": "wide shot, panoramic view",
    "left_view": "from left side view, slight left angle perspective",
    "right_view": "from right side view, slight right angle perspective",
    "top_view": "elevated aerial top-down view, bird's eye perspective",
    "depth_focus": "enhanced depth of field, shallow focus on foreground with bokeh background blur",
}


class ImageGenerationService:
    """
    图像生成服务
    
    统一处理所有实体类型的图像生成，支持单个和批量生成。
    """
    
    def __init__(self):
        pass
    
    # ========================================================================
    #                              公开方法
    # ========================================================================
    
    def generate_single(
        self,
        entity_type: str,
        entity_id: int,
        prompt: str = "",
        view_type: str = "",
        model: str = "seedream-4.5",
        size: str = "2K",
        aspect_ratio: str = "",
        sync: bool = False,
        project_id: str = "",
        priority: int = 5,
        extra_params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        统一的单实体图片生成
        
        Args:
            entity_type: 实体类型 (character/scene/shot/prop)
            entity_id: 实体 ID
            prompt: 生成提示词（可选，留空则自动构建）
            view_type: 视角类型（可选，使用默认值）
            model: 模型名称
            size: 尺寸 (2K/4K)
            aspect_ratio: 宽高比（可选，使用默认值）
            sync: 是否同步执行
            project_id: 项目 ID（用于设置上下文）
            priority: 优先级 (1-10)
            extra_params: 额外参数 (style_prompt, time_of_day, weather, camera_angle 等)
        
        Returns:
            生成结果字典
        """
        # 验证实体类型
        config = ENTITY_CONFIG.get(entity_type)
        if not config:
            return {"success": False, "error": f"不支持的实体类型: {entity_type}"}
        
        # 设置项目上下文
        if project_id:
            set_project_context(project_id)
        
        db_id = get_current_db_id()
        if not db_id:
            return {"success": False, "error": "未设置项目上下文"}
        
        # 使用默认值
        if not view_type:
            view_type = config["default_view_type"]
        if not aspect_ratio:
            aspect_ratio = config["default_aspect_ratio"]
        
        extra_params = extra_params or {}
        
        # 获取实体信息并构建提示词
        entity_info = self._get_entity_info(entity_type, entity_id)
        if not entity_info:
            return {"success": False, "error": f"未找到 {entity_type} ID:{entity_id}"}
        
        # 构建完整提示词
        full_prompt = self._build_prompt(
            entity_type=entity_type,
            entity_info=entity_info,
            user_prompt=prompt,
            view_type=view_type,
            extra_params=extra_params,
        )
        
        # 分镜类型：获取关联元素的参考图和描述
        reference_image_urls = []
        if entity_type == "shot":
            ref_materials = self._get_shot_reference_materials(entity_id)
            
            # 收集参考图 URL（按优先级排序：主焦点优先）
            for ref in ref_materials.get("reference_images", []):
                if ref.get("image_url"):
                    reference_image_urls.append(ref["image_url"])
            
            # 将无图元素的描述追加到提示词
            prompt_suffix = ref_materials.get("prompt_suffix", "")
            if prompt_suffix:
                full_prompt = f"{full_prompt}\n\n参考元素描述: {prompt_suffix}"
            
            # 如果有参考图，设置生成模式
            if reference_image_urls:
                extra_params["reference_image_urls"] = reference_image_urls
                # 保留原始 generation_mode 或设置为 reference（根据模型支持情况）
                if not extra_params.get("generation_mode"):
                    extra_params["generation_mode"] = "txt2img"  # 仍然是文生图，但带参考
        
        # 创建 Asset 记录
        asset_result = self._create_asset_record(
            entity_type=entity_type,
            entity_id=entity_id,
            asset_category=config["asset_category"],
            view_type=view_type,
            prompt=full_prompt,
            generation_mode=extra_params.get("generation_mode", "txt2img"),
            model=model,
        )
        
        if not asset_result.get("success"):
            return asset_result
        
        asset_id = asset_result["asset_id"]
        current_project_id = get_current_project_id() or project_id
        
        if sync:
            # 同步执行
            return self._handle_sync_generation(
                prompt=full_prompt,
                model=model,
                size=size,
                aspect_ratio=aspect_ratio,
                asset_id=asset_id,
                entity_type=entity_type,
                entity_id=entity_id,
                project_id=current_project_id,
                reference_image_urls=reference_image_urls if reference_image_urls else None,
            )
        
        # 异步执行 - 创建任务
        return self._create_async_task(
            entity_type=entity_type,
            entity_id=entity_id,
            prompt=full_prompt,
            model=model,
            size=size,
            aspect_ratio=aspect_ratio,
            view_type=view_type,
            asset_id=asset_id,
            project_id=current_project_id,
            priority=priority,
            extra_params=extra_params,
        )
    
    async def generate_single_async(
        self,
        entity_type: str,
        entity_id: int,
        prompt: str = "",
        view_type: str = "",
        model: str = "seedream-4.5",
        size: str = "2K",
        aspect_ratio: str = "",
        sync: bool = False,
        project_id: str = "",
        priority: int = 5,
        extra_params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        异步版本的单实体图片生成
        
        当 sync=True 时，使用 asyncio.to_thread 在线程池中执行同步操作，
        避免阻塞 FastAPI 事件循环。
        
        Args:
            entity_type: 实体类型 (character/scene/shot/prop)
            entity_id: 实体 ID
            prompt: 生成提示词（可选，留空则自动构建）
            view_type: 视角类型（可选，使用默认值）
            model: 模型名称
            size: 尺寸 (2K/4K)
            aspect_ratio: 宽高比（可选，使用默认值）
            sync: 是否同步执行
            project_id: 项目 ID（用于设置上下文）
            priority: 优先级 (1-10)
            extra_params: 额外参数 (style_prompt, time_of_day, weather, camera_angle 等)
        
        Returns:
            生成结果字典
        """
        import asyncio
        
        # 验证实体类型
        config = ENTITY_CONFIG.get(entity_type)
        if not config:
            return {"success": False, "error": f"不支持的实体类型: {entity_type}"}
        
        # 设置项目上下文
        if project_id:
            set_project_context(project_id)
        
        db_id = get_current_db_id()
        if not db_id:
            return {"success": False, "error": "未设置项目上下文"}
        
        # 使用默认值
        if not view_type:
            view_type = config["default_view_type"]
        if not aspect_ratio:
            aspect_ratio = config["default_aspect_ratio"]
        
        extra_params = extra_params or {}
        
        # 获取实体信息并构建提示词
        entity_info = self._get_entity_info(entity_type, entity_id)
        if not entity_info:
            return {"success": False, "error": f"未找到 {entity_type} ID:{entity_id}"}
        
        # 构建完整提示词
        full_prompt = self._build_prompt(
            entity_type=entity_type,
            entity_info=entity_info,
            user_prompt=prompt,
            view_type=view_type,
            extra_params=extra_params,
        )
        
        # 创建 Asset 记录
        asset_result = self._create_asset_record(
            entity_type=entity_type,
            entity_id=entity_id,
            asset_category=config["asset_category"],
            view_type=view_type,
            prompt=full_prompt,
            generation_mode=extra_params.get("generation_mode", "txt2img"),
            model=model,
        )
        
        if not asset_result.get("success"):
            return asset_result
        
        asset_id = asset_result["asset_id"]
        current_project_id = get_current_project_id() or project_id
        
        if sync:
            # 同步执行 - 使用 asyncio.to_thread 避免阻塞事件循环
            return await asyncio.to_thread(
                self._handle_sync_generation,
                prompt=full_prompt,
                model=model,
                size=size,
                aspect_ratio=aspect_ratio,
                asset_id=asset_id,
                entity_type=entity_type,
                entity_id=entity_id,
                project_id=current_project_id,
            )
        
        # 异步执行 - 创建任务（本身不阻塞，返回 task_id）
        return self._create_async_task(
            entity_type=entity_type,
            entity_id=entity_id,
            prompt=full_prompt,
            model=model,
            size=size,
            aspect_ratio=aspect_ratio,
            view_type=view_type,
            asset_id=asset_id,
            project_id=current_project_id,
            priority=priority,
            extra_params=extra_params,
        )
    
    def generate_batch(
        self,
        entity_type: str,
        entity_ids: Optional[List[int]] = None,
        pending_only: bool = True,
        view_type: str = "",
        model: str = "seedream-4.5",
        size: str = "2K",
        aspect_ratio: str = "",
        project_id: str = "",
        priority: int = 5,
        max_count: int = 500,
    ) -> Dict[str, Any]:
        """
        统一的批量图片生成
        
        Args:
            entity_type: 实体类型
            entity_ids: 实体 ID 列表（为空则获取所有待生成实体）
            pending_only: 是否只生成待生成状态的实体
            view_type: 视角类型
            model: 模型名称
            size: 尺寸
            aspect_ratio: 宽高比
            project_id: 项目 ID
            priority: 优先级
            max_count: 最大数量限制
        
        Returns:
            批次创建结果
        """
        # 验证实体类型
        config = ENTITY_CONFIG.get(entity_type)
        if not config:
            return {"success": False, "error": f"不支持的实体类型: {entity_type}"}
        
        # 设置项目上下文
        if project_id:
            set_project_context(project_id)
        
        # 使用默认值
        if not view_type:
            view_type = config["default_view_type"]
        if not aspect_ratio:
            aspect_ratio = config["default_aspect_ratio"]
        
        # 查询待生成的实体
        entities = self._query_pending_entities(
            entity_type=entity_type,
            entity_ids=entity_ids,
            view_type=view_type,
            pending_only=pending_only,
            max_count=max_count,
        )
        
        if not entities:
            return {
                "success": True,
                "batch_id": "",
                "total_count": 0,
                "task_ids": [],
                "message": f"没有需要生成的{self._get_entity_display_name(entity_type)}"
            }
        
        # 构建任务列表
        tasks = []
        for entity in entities:
            task = self._build_batch_task(
                entity_type=entity_type,
                entity=entity,
                config=config,
                view_type=view_type,
                model=model,
                size=size,
                aspect_ratio=aspect_ratio,
            )
            if task:
                tasks.append(task)
        
        if not tasks:
            return {
                "success": True,
                "batch_id": "",
                "total_count": 0,
                "task_ids": [],
                "message": f"没有有效的{self._get_entity_display_name(entity_type)}任务"
            }
        
        # 创建批次
        display_name = self._get_entity_display_name(entity_type)
        batch_name = f"{display_name}批量生成 {datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        current_project_id = get_current_project_id() or project_id
        
        result_str = create_batch.invoke({
            "name": batch_name,
            "batch_type": "image_batch",
            "tasks_json": json.dumps(tasks, ensure_ascii=False),
            "project_id": current_project_id,
            "priority": priority,
        })
        
        result = json.loads(result_str)
        
        if result.get("success"):
            result["message"] = f"批次任务已创建，共 {result.get('total_count', 0)} 个任务"
        
        return result
    
    # ========================================================================
    #                              内部方法 - 实体处理
    # ========================================================================
    
    def _get_entity_info(self, entity_type: str, entity_id: int) -> Optional[Dict[str, Any]]:
        """获取实体信息"""
        config = ENTITY_CONFIG.get(entity_type)
        if not config:
            return None
        
        session = get_db_session()
        try:
            model_class = config["model_class"]
            entity = session.query(model_class).filter(model_class.id == entity_id).first()
            if not entity:
                return None
            
            # 提取通用字段
            info = {"id": entity.id}
            
            # 名称字段
            name_field = config["name_field"]
            info["name"] = getattr(entity, name_field, "")
            
            # 提示词字段
            prompt_field = config["prompt_field"]
            info["prompt"] = getattr(entity, prompt_field, "") or ""
            
            # 描述字段
            for field in config.get("description_fields", []):
                info[field] = getattr(entity, field, "") or ""
            
            # 特殊字段
            if entity_type == "character":
                info["appearance"] = getattr(entity, "appearance", "") or ""
            elif entity_type == "scene":
                info["time_of_day"] = getattr(entity, "time_of_day", "") or ""
                info["weather"] = getattr(entity, "weather", "") or ""
            elif entity_type == "shot":
                info["camera_angle"] = getattr(entity, "camera_angle", "") or ""
                info["action_description"] = getattr(entity, "action_description", "") or ""
            
            return info
        finally:
            session.close()
    
    def _get_entity_display_name(self, entity_type: str) -> str:
        """获取实体类型显示名称"""
        names = {
            "character": "角色",
            "scene": "场景",
            "shot": "分镜",
            "prop": "道具",
        }
        return names.get(entity_type, entity_type)
    
    def _get_shot_reference_materials(self, shot_id: int) -> Dict[str, Any]:
        """
        获取分镜的所有参考素材（角色、道具、场景角度的图片或描述）
        
        Args:
            shot_id: 分镜 ID
            
        Returns:
            {
                "reference_images": [  # 有图片的参考素材
                    {"type": "character", "id": 1, "name": "角色名", "image_url": "..."},
                    {"type": "scene_angle", "id": 5, "name": "主视角", "image_url": "..."},
                    {"type": "prop", "id": 3, "name": "道具名", "image_url": "..."},
                ],
                "text_references": [   # 无图片的素材，使用描述
                    {"type": "character", "id": 2, "name": "角色名", "description": "外貌描述"},
                    {"type": "prop", "id": 4, "name": "道具名", "description": "道具描述"},
                ],
                "prompt_suffix": "参考角色: 角色1外貌; 参考道具: 道具名-描述"
            }
        """
        reference_images = []
        text_references = []
        
        session = get_db_session()
        try:
            # 获取分镜信息
            shot = session.query(Shot).filter(Shot.id == shot_id).first()
            if not shot:
                return {"reference_images": [], "text_references": [], "prompt_suffix": ""}
            
            # 1. 获取关联角色及其图片
            shot_characters = session.query(ShotCharacter).filter(
                ShotCharacter.shot_id == shot_id
            ).order_by(ShotCharacter.is_main_focus.desc()).all()
            
            for sc in shot_characters:
                char = session.query(Character).filter(Character.id == sc.character_id).first()
                if not char:
                    continue
                
                # 查询角色图片
                char_asset = session.query(ProjectAsset).filter(
                    ProjectAsset.owner_type == 'character',
                    ProjectAsset.owner_id == char.id,
                    ProjectAsset.asset_type == 'image',
                    ProjectAsset.view_type == 'front',
                    ProjectAsset.status == 'completed',
                ).order_by(ProjectAsset.updated_at.desc()).first()
                
                if char_asset and char_asset.file_url:
                    reference_images.append({
                        "type": "character",
                        "id": char.id,
                        "name": char.name,
                        "image_url": char_asset.file_url,
                        "is_main_focus": sc.is_main_focus,
                    })
                else:
                    # 无图片，使用外貌描述
                    description = char.appearance or char.prompt or ""
                    if description:
                        text_references.append({
                            "type": "character",
                            "id": char.id,
                            "name": char.name,
                            "description": description,
                            "is_main_focus": sc.is_main_focus,
                        })
            
            # 2. 获取关联道具及其图片
            shot_props = session.query(ShotProp).filter(
                ShotProp.shot_id == shot_id
            ).order_by(ShotProp.is_main_focus.desc()).all()
            
            for sp in shot_props:
                prop = session.query(Prop).filter(Prop.id == sp.prop_id).first()
                if not prop:
                    continue
                
                # 查询道具图片
                prop_asset = session.query(ProjectAsset).filter(
                    ProjectAsset.owner_type == 'prop',
                    ProjectAsset.owner_id == prop.id,
                    ProjectAsset.asset_type == 'image',
                    ProjectAsset.status == 'completed',
                ).order_by(ProjectAsset.updated_at.desc()).first()
                
                if prop_asset and prop_asset.file_url:
                    reference_images.append({
                        "type": "prop",
                        "id": prop.id,
                        "name": prop.name,
                        "image_url": prop_asset.file_url,
                        "is_main_focus": sp.is_main_focus,
                    })
                else:
                    # 无图片，使用描述
                    description = prop.description or prop.prompt or ""
                    if description:
                        text_references.append({
                            "type": "prop",
                            "id": prop.id,
                            "name": prop.name,
                            "description": description,
                            "is_main_focus": sp.is_main_focus,
                        })
            
            # 3. 获取匹配的场景角度图片
            extra_data = shot.extra_data or {}
            matched_scene_angle_id = extra_data.get("matched_scene_angle_id")
            
            if matched_scene_angle_id:
                angle = session.query(SceneCameraAngle).filter(
                    SceneCameraAngle.id == matched_scene_angle_id
                ).first()
                
                if angle:
                    if angle.image_url:
                        reference_images.append({
                            "type": "scene_angle",
                            "id": angle.id,
                            "name": angle.angle_name or f"角度{angle.angle_index}",
                            "image_url": angle.image_url,
                            "is_main_focus": False,
                        })
                    else:
                        # 无图片，使用提示词
                        description = angle.prompt or angle.composition_description or ""
                        if description:
                            text_references.append({
                                "type": "scene_angle",
                                "id": angle.id,
                                "name": angle.angle_name or f"角度{angle.angle_index}",
                                "description": description,
                                "is_main_focus": False,
                            })
            
            # 4. 构建提示词后缀（用于无图片元素的文字描述）
            prompt_parts = []
            for ref in text_references:
                ref_type_name = {"character": "角色", "prop": "道具", "scene_angle": "场景"}.get(ref["type"], ref["type"])
                prompt_parts.append(f"{ref_type_name}[{ref['name']}]: {ref['description'][:100]}")
            
            prompt_suffix = "; ".join(prompt_parts) if prompt_parts else ""
            
            return {
                "reference_images": reference_images,
                "text_references": text_references,
                "prompt_suffix": prompt_suffix,
            }
        finally:
            session.close()
    
    def _query_pending_entities(
        self,
        entity_type: str,
        entity_ids: Optional[List[int]],
        view_type: str,
        pending_only: bool,
        max_count: int,
    ) -> List[Any]:
        """查询待生成的实体列表"""
        config = ENTITY_CONFIG.get(entity_type)
        if not config:
            return []
        
        session = get_db_session()
        try:
            model_class = config["model_class"]
            query = session.query(model_class).filter(model_class.is_visible == True)
            
            # 按项目 ID 筛选（关键：确保只返回当前项目的实体）
            db_id = get_current_db_id()
            if db_id:
                if entity_type == "shot":
                    # Shot 没有直接的 project_id，需要通过 Scene 关联
                    query = query.join(Scene, Shot.scene_id == Scene.id).filter(Scene.project_id == db_id)
                else:
                    # Character, Scene, Prop 直接有 project_id
                    query = query.filter(model_class.project_id == db_id)
            
            # 按 ID 筛选
            if entity_ids:
                query = query.filter(model_class.id.in_(entity_ids))
            
            # 排除已有 completed 素材的实体
            if pending_only:
                completed_exists = exists().where(
                    and_(
                        ProjectAsset.owner_type == entity_type,
                        ProjectAsset.owner_id == model_class.id,
                        ProjectAsset.asset_type == 'image',
                        ProjectAsset.view_type == view_type,
                        ProjectAsset.status == 'completed',
                        ProjectAsset.is_current == True
                    )
                )
                query = query.filter(~completed_exists)
            
            # 排序
            if entity_type == "shot":
                query = query.order_by(model_class.scene_id, model_class.shot_number)
            else:
                query = query.order_by(model_class.id)
            
            return query.limit(max_count).all()
        finally:
            session.close()
    
    # ========================================================================
    #                              内部方法 - 提示词构建
    # ========================================================================
    
    def _build_prompt(
        self,
        entity_type: str,
        entity_info: Dict[str, Any],
        user_prompt: str,
        view_type: str,
        extra_params: Dict[str, Any],
    ) -> str:
        """
        构建完整提示词
        
        优先级: 用户提供 > 实体 prompt 字段 > 自动构建
        """
        # 1. 用户提供的 prompt 优先
        if user_prompt:
            full_prompt = user_prompt
        else:
            # 2. 使用实体的 prompt 字段
            full_prompt = entity_info.get("prompt", "")
            
            if not full_prompt:
                # 3. 自动构建
                full_prompt = self._auto_build_prompt(entity_type, entity_info, view_type)
        
        # 追加额外参数
        if entity_type == "character":
            style_prompt = extra_params.get("style_prompt", "")
            if style_prompt:
                full_prompt = f"{full_prompt}, {style_prompt}"
        
        elif entity_type == "scene":
            time_of_day = extra_params.get("time_of_day", "")
            weather = extra_params.get("weather", "")
            if time_of_day:
                full_prompt = f"{full_prompt}, {time_of_day} time"
            if weather:
                full_prompt = f"{full_prompt}, {weather} weather"
        
        elif entity_type == "shot":
            camera_angle = extra_params.get("camera_angle", "")
            if camera_angle:
                full_prompt = f"{full_prompt}, {camera_angle} shot"
            elif entity_info.get("camera_angle"):
                full_prompt = f"{full_prompt}, {entity_info['camera_angle']} shot"
        
        return full_prompt
    
    def _auto_build_prompt(
        self,
        entity_type: str,
        entity_info: Dict[str, Any],
        view_type: str,
    ) -> str:
        """根据实体类型自动构建提示词"""
        parts = ["masterpiece, best quality, highly detailed"]
        
        if entity_type == "character":
            if entity_info.get("appearance"):
                parts.append(entity_info["appearance"])
            if entity_info.get("name"):
                parts.append(f"character: {entity_info['name']}")
            # 添加视角提示
            view_prompt = VIEW_TYPE_PROMPTS.get(view_type, VIEW_TYPE_PROMPTS["front"])
            parts.append(view_prompt)
        
        elif entity_type == "scene":
            parts.append("background art")
            if entity_info.get("name"):
                parts.append(entity_info["name"])
            if entity_info.get("description"):
                parts.append(entity_info["description"])
        
        elif entity_type == "shot":
            parts = ["A cinematic shot, masterpiece, best quality"]
            if entity_info.get("action_description"):
                parts.append(entity_info["action_description"])
        
        elif entity_type == "prop":
            parts.append("item, object")
            if entity_info.get("name"):
                parts.append(entity_info["name"])
            if entity_info.get("description"):
                parts.append(entity_info["description"])
            view_prompt = VIEW_TYPE_PROMPTS.get(view_type, "front view")
            parts.append(view_prompt)
            parts.append("white background, simple background")
        
        return ", ".join(parts)
    
    # ========================================================================
    #                              内部方法 - Asset 与 Task 创建
    # ========================================================================
    
    def _create_asset_record(
        self,
        entity_type: str,
        entity_id: int,
        asset_category: str,
        view_type: str,
        prompt: str,
        generation_mode: str,
        model: str,
    ) -> Dict[str, Any]:
        """创建 Asset 记录"""
        result_str = create_asset.invoke({
            "owner_type": entity_type,
            "owner_id": entity_id,
            "asset_type": "image",
            "asset_category": asset_category,
            "view_type": view_type,
            "prompt_used": prompt,
            "generation_mode": generation_mode,
            "model_id": model,
        })
        return json.loads(result_str)
    
    def _create_async_task(
        self,
        entity_type: str,
        entity_id: int,
        prompt: str,
        model: str,
        size: str,
        aspect_ratio: str,
        view_type: str,
        asset_id: str,
        project_id: str,
        priority: int,
        extra_params: Dict[str, Any],
    ) -> Dict[str, Any]:
        """创建异步生成任务"""
        input_params = {
            "prompt": prompt,
            "model": model,
            "size": size,
            "aspect_ratio": aspect_ratio,
            "view_type": view_type,
            "asset_id": asset_id,
        }
        
        # 合并额外参数
        task_subtype = extra_params.get("task_subtype", "txt2img")
        if extra_params.get("input_image"):
            input_params["input_image"] = extra_params["input_image"]
            task_subtype = "img2img"
        if extra_params.get("strength"):
            input_params["strength"] = extra_params["strength"]
        
        # 传递参考图 URL 列表（用于分镜生成时融合角色、道具、场景角度图片）
        if extra_params.get("reference_image_urls"):
            input_params["reference_image_urls"] = extra_params["reference_image_urls"]
        
        result_str = create_task.invoke({
            "task_type": "image",
            "task_subtype": task_subtype,
            "priority": priority,
            "project_id": project_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "input_params": json.dumps(input_params, ensure_ascii=False),
        })
        
        result = json.loads(result_str)
        
        if result.get("success"):
            result["asset_id"] = asset_id
            result["status"] = "pending"
        
        return result
    
    def _build_batch_task(
        self,
        entity_type: str,
        entity: Any,
        config: Dict[str, Any],
        view_type: str,
        model: str,
        size: str,
        aspect_ratio: str,
    ) -> Optional[Dict[str, Any]]:
        """为批量生成构建单个任务"""
        # 获取实体信息
        entity_info = {
            "id": entity.id,
            "name": getattr(entity, config["name_field"], ""),
            "prompt": getattr(entity, config["prompt_field"], "") or "",
        }
        for field in config.get("description_fields", []):
            entity_info[field] = getattr(entity, field, "") or ""
        
        # 构建提示词
        prompt = self._build_prompt(
            entity_type=entity_type,
            entity_info=entity_info,
            user_prompt="",
            view_type=view_type,
            extra_params={},
        )
        
        # 创建 Asset 记录
        asset_result = self._create_asset_record(
            entity_type=entity_type,
            entity_id=entity.id,
            asset_category=config["asset_category"],
            view_type=view_type,
            prompt=prompt,
            generation_mode="txt2img",
            model=model,
        )
        
        if not asset_result.get("success"):
            return None
        
        return {
            "entity_type": entity_type,
            "entity_id": entity.id,
            "task_subtype": "txt2img",
            "input_params": {
                "prompt": prompt,
                "model": model,
                "size": size,
                "aspect_ratio": aspect_ratio,
                "view_type": view_type,
                "asset_id": asset_result["asset_id"],
            }
        }
    
    # ========================================================================
    #                              内部方法 - 同步生成
    # ========================================================================
    
    def _handle_sync_generation(
        self,
        prompt: str,
        model: str,
        size: str,
        aspect_ratio: str,
        asset_id: str,
        entity_type: str,
        entity_id: int,
        project_id: str,
        reference_image_urls: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        处理同步生成（消除 API 层的重复代码）
        
        流程:
        1. 调用 generate_image_sync
        2. 下载到本地
        3. 更新 Asset 状态
        4. 返回结果
        
        注意：此函数内部的耗时操作是同步的，调用方应使用
        asyncio.to_thread() 或 run_in_executor() 来避免阻塞事件循环。
        
        Args:
            reference_image_urls: 参考图 URL 列表（用于分镜生成时融合角色、道具图片）
        """
        try:
            from backend.services.image_worker import (
                generate_image_sync,
                get_asset_storage_path,
                download_image_to_local,
            )
            
            # 1. 执行生成（如果有参考图，传递给生成函数）
            extra_kwargs = {}
            if reference_image_urls:
                extra_kwargs["reference_image_urls"] = reference_image_urls
            
            result = generate_image_sync(
                prompt=prompt,
                model=model,
                size=size,
                aspect_ratio=aspect_ratio,
                **extra_kwargs,
            )
            
            if result.get("success"):
                urls = result.get("urls", [])
                files = result.get("files", [])
                
                # 2. 下载到本地
                if urls and project_id and not files:
                    save_dir = get_asset_storage_path(
                        project_id=project_id,
                        owner_type=entity_type,
                        owner_id=entity_id,
                        asset_id=asset_id
                    )
                    local_files = []
                    for idx, url in enumerate(urls):
                        filename = f"{asset_id[:8]}_{idx}" if len(urls) > 1 else asset_id[:8]
                        local_path = download_image_to_local(url, save_dir, filename)
                        if local_path:
                            local_files.append(local_path)
                    if local_files:
                        files = local_files
                        result["files"] = files
                
                # 3. 获取文件格式
                file_format = self._detect_file_format(files)
                
                # 4. 更新 Asset 状态为成功
                set_asset_status.invoke({
                    "asset_id": asset_id,
                    "status": "completed",
                    "file_url": urls[0] if urls else "",
                    "file_path": files[0] if files else "",
                    "file_format": file_format,
                })
                
                result["asset_id"] = asset_id
                return result
            else:
                # 更新 Asset 状态为失败
                set_asset_status.invoke({
                    "asset_id": asset_id,
                    "status": "failed",
                    "error_message": result.get("error", "生成失败"),
                })
                return result
                
        except Exception as e:
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "failed",
                "error_message": str(e),
            })
            return {"success": False, "error": f"同步生成失败: {str(e)}"}
    
    async def handle_sync_generation_async(
        self,
        prompt: str,
        model: str,
        size: str,
        aspect_ratio: str,
        asset_id: str,
        entity_type: str,
        entity_id: int,
        project_id: str,
    ) -> Dict[str, Any]:
        """
        异步包装的同步生成处理
        
        将同步的图片生成和下载操作放到线程池中执行，
        避免阻塞 FastAPI 的事件循环。
        """
        import asyncio
        
        return await asyncio.to_thread(
            self._handle_sync_generation,
            prompt=prompt,
            model=model,
            size=size,
            aspect_ratio=aspect_ratio,
            asset_id=asset_id,
            entity_type=entity_type,
            entity_id=entity_id,
            project_id=project_id,
        )
    
    def _detect_file_format(self, files: List[str]) -> str:
        """检测文件格式"""
        if not files:
            return "png"
        
        file_path = files[0].lower()
        if file_path.endswith(".jpg") or file_path.endswith(".jpeg"):
            return "jpg"
        elif file_path.endswith(".webp"):
            return "webp"
        elif file_path.endswith(".gif"):
            return "gif"
        return "png"


# ============================================================================
#                              全局单例
# ============================================================================

_service_instance: Optional[ImageGenerationService] = None


def get_image_service() -> ImageGenerationService:
    """获取图像生成服务单例"""
    global _service_instance
    if _service_instance is None:
        _service_instance = ImageGenerationService()
    return _service_instance


__all__ = [
    "ImageGenerationService",
    "get_image_service",
    "ENTITY_CONFIG",
    "VIEW_TYPE_PROMPTS",
]

