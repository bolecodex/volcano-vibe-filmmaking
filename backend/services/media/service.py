# -*- coding: utf-8 -*-
"""
统一媒体生成服务

主要职责：
1. 根据 model_id 路由到对应 Provider
2. 处理 SYNC/QUEUE 执行模式
3. 管理 Asset 记录和下载
"""

import json
import uuid
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

from .models import (
    MediaGenerationRequest, MediaGenerationResult,
    TaskStatus, ExecutionMode, MediaType, GeneratedAsset,
    ProviderInfo, ModelInfo,
)
from .registry import get_registry


class MediaGenerationService:
    """
    统一媒体生成服务
    
    主要职责：
    1. 根据 model_id 路由到对应 Provider
    2. 处理 SYNC/QUEUE 执行模式
    3. 管理 Asset 记录和下载
    """
    
    def __init__(self):
        self.registry = get_registry()
    
    def generate(
        self,
        request: MediaGenerationRequest,
    ) -> MediaGenerationResult:
        """
        统一生成入口
        
        Args:
            request: 生成请求（必须包含 model 参数）
        
        Returns:
            MediaGenerationResult
        
        流程：
        1. 查找 Provider
        2. 创建 Asset 记录（如果有 entity 关联）
        3. 根据执行模式：
           - SYNC: 直接调用 Provider，等待结果，下载到本地
           - QUEUE: 创建 Task 入队，由 Worker 异步处理
        """
        # 1. 根据 model_id 查找 Provider
        provider, model_config = self.registry.find_model(request.model)
        
        if not provider:
            return MediaGenerationResult(
                task_id=str(uuid.uuid4()),
                status=TaskStatus.FAILED,
                success=False,
                error_code="MODEL_NOT_FOUND",
                error_message=f"未找到模型: {request.model}",
            )
        
        # 2. 创建 Asset 记录（如果有实体关联）
        asset_id = request.asset_id
        if not asset_id and request.entity_type and request.entity_id:
            asset_id = self._create_asset_record(request, model_config)
        
        # 更新 request 的 asset_id
        if asset_id:
            request.asset_id = asset_id
        
        # 3. 判断执行模式
        if request.execution_mode == ExecutionMode.SYNC:
            # 同步执行：阻塞等待结果
            result = provider.generate(
                request=request,
                wait_for_result=True,
                timeout=600,
            )
            
            # 同步模式：成功后下载到本地，更新 Asset
            if result.success and asset_id:
                self._handle_sync_download(result, request, asset_id)
            elif not result.success and asset_id:
                self._update_asset_failed(asset_id, result.error_message)
            
            return result
        else:
            # 队列执行：创建 Task 入队
            return self._create_queue_task(request, asset_id, model_config)
    
    def _create_asset_record(
        self,
        request: MediaGenerationRequest,
        model_config: Dict[str, Any],
    ) -> Optional[str]:
        """
        创建 Asset 记录
        
        Returns:
            asset_id 或 None
        """
        try:
            from backend.db_tools.asset_tools import create_asset
            from backend.db_tools.base_tools import set_project_context
            
            if request.project_id:
                set_project_context(request.project_id)
            
            # 确定 asset_category
            category_map = {
                "character": "portrait",
                "scene": "background",
                "shot": "keyframe",
                "prop": "item",
            }
            asset_category = category_map.get(request.entity_type, "general")
            
            # 确定 view_type（从 extra_params 获取或根据实体类型使用默认值）
            # 注意：character 列表 API 查询的是 view_type='front'，所以角色默认需要用 'front'
            # 注意：scene/shot 的主图在整个系统中统一使用 view_type='wide'，必须保持一致
            default_view_type_map = {
                "character": "front",
                "scene": "wide",
                "shot": "wide",
                "prop": "front",
            }
            default_view_type = default_view_type_map.get(request.entity_type, "default")
            view_type = request.extra_params.get("view_type", default_view_type)
            
            # 确定生成模式
            mode_str = request.mode if isinstance(request.mode, str) else request.mode.value
            generation_mode = "txt2img"
            if mode_str in ("i2i", "IMAGE_TO_IMAGE"):
                generation_mode = "img2img"
            elif mode_str in ("t2v", "TEXT_TO_VIDEO"):
                generation_mode = "txt2vid"
            elif mode_str in ("i2v", "IMAGE_TO_VIDEO"):
                generation_mode = "img2vid"
            
            # 确定 asset_type
            asset_type = "image"
            if mode_str in ("t2v", "i2v", "TEXT_TO_VIDEO", "IMAGE_TO_VIDEO"):
                asset_type = "video"
            
            result_str = create_asset.invoke({
                "owner_type": request.entity_type,
                "owner_id": request.entity_id,
                "asset_type": asset_type,
                "asset_category": asset_category,
                "view_type": view_type,
                "prompt_used": request.prompt,
                "generation_mode": generation_mode,
                "model_id": request.model,
            })
            
            result = json.loads(result_str)
            if result.get("success"):
                return result.get("asset_id")
            
            return None
        except Exception as e:
            print(f"创建 Asset 记录失败: {e}")
            return None
    
    def _create_queue_task(
        self,
        request: MediaGenerationRequest,
        asset_id: Optional[str],
        model_config: Dict[str, Any],
    ) -> MediaGenerationResult:
        """
        创建队列任务
        
        将任务入队，由 Worker 异步处理
        """
        try:
            from backend.db_tools.queue_tools import create_task
            from backend.db_tools.base_tools import set_project_context
            
            if request.project_id:
                set_project_context(request.project_id)
            
            # 确定 task_type 和 task_subtype
            mode_str = request.mode if isinstance(request.mode, str) else request.mode.value
            
            if mode_str in ("t2v", "i2v", "TEXT_TO_VIDEO", "IMAGE_TO_VIDEO"):
                task_type = "video"
                task_subtype = "txt2vid" if mode_str in ("t2v", "TEXT_TO_VIDEO") else "img2vid"
            else:
                task_type = "image"
                task_subtype = "txt2img" if mode_str in ("t2i", "TEXT_TO_IMAGE") else "img2img"
            
            # 构建 input_params
            input_params = {
                "prompt": request.prompt,
                "model": request.model,
            }
            
            # 检测模型类型
            is_sora2 = request.model.startswith("sora2")
            is_veo = request.model.startswith("veo")
            is_seedance = request.model.startswith("seedance")
            is_video_model = is_sora2 or is_veo or is_seedance
            
            # Veo 不需要的参数列表（duration 保留用于显示）
            veo_skip_params = {"resolution", "generate_audio", "strength", "priority"}
            
            # 根据任务类型和模型类型决定添加哪些参数
            if task_type == "image":
                # 图片模型：添加 size 和 aspect_ratio
                input_params["size"] = request.size
                input_params["aspect_ratio"] = request.aspect_ratio
            elif is_veo:
                # Veo 需要具体的尺寸格式（1600x900），从 aspect_ratio 推导
                # 默认使用 16:9 横屏
                veo_size = "1600x900"  # 默认横屏
                if request.aspect_ratio == "9:16":
                    veo_size = "900x1600"  # 竖屏
                input_params["size"] = veo_size
                # Veo 需要 quality 参数
                if request.extra_params and "quality" in request.extra_params:
                    input_params["quality"] = request.extra_params["quality"]
            elif is_seedance:
                # Seedance 使用 aspect_ratio（不使用 size）
                input_params["aspect_ratio"] = request.aspect_ratio
            # Sora2 不需要 size 和 aspect_ratio，使用 orientation 参数
            
            if asset_id:
                input_params["asset_id"] = asset_id
            
            # img2img 参数
            if request.input_image:
                input_params["input_image"] = request.input_image
            if request.input_images:
                input_params["input_images"] = request.input_images
            
            # Seedance 2.0 多模态参考参数
            if request.reference_videos:
                input_params["reference_videos"] = request.reference_videos
            if request.reference_audios:
                input_params["reference_audios"] = request.reference_audios
            if request.reference_images:
                input_params["reference_images"] = request.reference_images
            if request.web_search:
                input_params["web_search"] = True
            if request.watermark:
                input_params["watermark"] = True
            
            # 视频参数（Veo 不需要 duration 和 resolution）
            if task_type == "video":
                if is_veo:
                    # Veo 模型使用固定的 duration（从配置获取，用于显示）
                    veo_duration = model_config.get("duration", 8)
                    input_params["duration"] = veo_duration
                else:
                    input_params["duration"] = request.duration
                    # Seedance 和其他通用视频模型需要 resolution，Sora2 不需要
                    if not is_sora2:
                        input_params["resolution"] = request.resolution
            
            # 额外参数（包含 Sora2 的 orientation, quality 等）
            if request.extra_params:
                for key, value in request.extra_params.items():
                    # Veo 模型跳过不需要的参数
                    if is_veo and key in veo_skip_params:
                        continue
                    if key not in input_params:
                        input_params[key] = value
            
            # 获取优先级
            priority = request.extra_params.get("priority", 5)
            
            result_str = create_task.invoke({
                "task_type": task_type,
                "task_subtype": task_subtype,
                "priority": priority,
                "project_id": request.project_id or "",
                "entity_type": request.entity_type or "",
                "entity_id": request.entity_id or 0,
                "input_params": json.dumps(input_params, ensure_ascii=False),
            })
            
            result = json.loads(result_str)
            
            if result.get("success"):
                task_id = result.get("task_id", "")
                return MediaGenerationResult(
                    task_id=task_id,
                    status=TaskStatus.PENDING,
                    success=True,
                    provider=ProviderInfo(
                        provider_id=model_config.get("provider_id", ""),
                        provider_name=model_config.get("provider_name", ""),
                    ),
                    model=ModelInfo(
                        model_id=request.model,
                        model_name=model_config.get("model_name", request.model),
                    ),
                )
            else:
                return MediaGenerationResult(
                    task_id="",
                    status=TaskStatus.FAILED,
                    success=False,
                    error_code="QUEUE_ERROR",
                    error_message=result.get("error", "创建任务失败"),
                )
                
        except Exception as e:
            return MediaGenerationResult(
                task_id="",
                status=TaskStatus.FAILED,
                success=False,
                error_code="QUEUE_ERROR",
                error_message=f"创建队列任务失败: {str(e)}",
            )
    
    def _handle_sync_download(
        self,
        result: MediaGenerationResult,
        request: MediaGenerationRequest,
        asset_id: str,
    ):
        """
        同步模式下载到本地并更新 Asset
        """
        try:
            from backend.services.image_worker import (
                get_asset_storage_path,
                download_image_to_local,
            )
            from backend.db_tools.asset_tools import set_asset_status
            from backend.db_tools.base_tools import set_project_context
            
            if request.project_id:
                set_project_context(request.project_id)
            
            # 获取远程 URL
            urls = [asset.url for asset in result.assets if asset.url]
            
            if not urls:
                # 没有 URL，标记失败
                self._update_asset_failed(asset_id, "生成成功但没有返回 URL")
                return
            
            # 下载到本地
            local_files = []
            if request.project_id and request.entity_type and request.entity_id:
                save_dir = get_asset_storage_path(
                    project_id=request.project_id,
                    owner_type=request.entity_type,
                    owner_id=request.entity_id,
                    asset_id=asset_id,
                )
                
                for idx, url in enumerate(urls):
                    filename = f"{asset_id[:8]}_{idx}" if len(urls) > 1 else asset_id[:8]
                    local_path = download_image_to_local(url, save_dir, filename)
                    if local_path:
                        local_files.append(local_path)
            
            # 检测文件格式
            file_format = "png"
            if urls:
                url_lower = urls[0].lower()
                if ".jpg" in url_lower or ".jpeg" in url_lower:
                    file_format = "jpg"
                elif ".webp" in url_lower:
                    file_format = "webp"
                elif ".mp4" in url_lower:
                    file_format = "mp4"
            
            # 更新 Asset 状态
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "completed",
                "file_url": urls[0] if urls else "",
                "file_path": local_files[0] if local_files else "",
                "file_format": file_format,
            })
            
            # 更新 result 中的 local_path
            if local_files and result.assets:
                for i, local_path in enumerate(local_files):
                    if i < len(result.assets):
                        result.assets[i].local_path = local_path
                        
        except Exception as e:
            print(f"下载处理失败: {e}")
            self._update_asset_failed(asset_id, f"下载失败: {str(e)}")
    
    def _update_asset_failed(self, asset_id: str, error_message: str):
        """更新 Asset 状态为失败"""
        try:
            from backend.db_tools.asset_tools import set_asset_status
            
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "failed",
                "error_message": error_message,
            })
        except Exception as e:
            print(f"更新 Asset 失败状态时出错: {e}")
    
    def query_task(self, task_id: str, model: str) -> MediaGenerationResult:
        """
        查询任务状态
        
        Args:
            task_id: 任务 ID（对于异步 API 是 request_id）
            model: 模型 ID（用于确定 Provider）
        
        Returns:
            MediaGenerationResult
        """
        provider, _ = self.registry.find_model(model)
        
        if not provider:
            return MediaGenerationResult(
                task_id=task_id,
                status=TaskStatus.FAILED,
                success=False,
                error_message=f"未找到模型: {model}",
            )
        
        return provider._do_async_query(task_id)
    
    def list_models(self, media_type: str = None) -> Dict[str, Any]:
        """列出所有可用模型"""
        mt = None
        if media_type:
            try:
                mt = MediaType(media_type)
            except ValueError:
                pass
        
        models = self.registry.list_all_models(media_type=mt)
        
        return {
            "success": True,
            "models": models,
            "total": len(models),
        }
    
    def list_providers(self) -> Dict[str, Any]:
        """列出所有供应商"""
        providers = self.registry.list_providers()
        return {
            "success": True,
            "providers": providers,
        }
    
    def get_model_info(self, model_id: str) -> Dict[str, Any]:
        """获取单个模型的详细信息"""
        provider, model_config = self.registry.find_model(model_id)
        
        if not provider or not model_config:
            return {
                "success": False,
                "error": f"未找到模型: {model_id}",
            }
        
        return {
            "success": True,
            "model": {
                "provider_id": provider.provider_id,
                "provider_name": provider.provider_name,
                **model_config
            }
        }


# 全局单例
_service_instance: Optional[MediaGenerationService] = None


def get_media_service() -> MediaGenerationService:
    """获取媒体生成服务单例"""
    global _service_instance
    if _service_instance is None:
        _service_instance = MediaGenerationService()
    return _service_instance
