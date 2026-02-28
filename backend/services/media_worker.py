# -*- coding: utf-8 -*-
"""
🎬 统一媒体任务 Worker

根据 task_type 派发到不同的处理逻辑，支持 image/video/audio 等媒体类型。

架构设计:
┌─────────────────────────────────────────────────────────────┐
│                       MediaWorker                            │
│  - 轮询 TaskQueue（支持多种 task_type）                       │
│  - 根据 task_type 派发到对应的 TaskHandler                    │
│  - 统一的任务生命周期管理                                      │
└─────────────────────────┬───────────────────────────────────┘
                          │
        ┌─────────────────┼─────────────────┐
        ↓                 ↓                 ↓
┌───────────────┐ ┌───────────────┐ ┌───────────────┐
│ ImageHandler  │ │ VideoHandler  │ │ AudioHandler  │
│  处理 image   │ │  处理 video   │ │  处理 audio   │
└───────────────┘ └───────────────┘ └───────────────┘

特性：
- 支持多种任务类型并行处理
- 可插拔的任务处理器架构
- 通过 ProviderRegistry 路由到正确的 Provider
- 统一的错误处理和重试机制
- SSE 事件推送
- 自动下载素材到本地
"""

import json
import time
import threading
import queue
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Dict, Any, Callable, List, Type
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from enum import Enum

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _get_project_root() -> Path:
    """
    获取项目根目录（用于存储素材）
    
    支持以下优先级:
    1. 环境变量 OUTPUT_DIR 的父目录
    2. 打包环境: 当前工作目录
    3. 开发环境: 项目根目录
    """
    import sys
    import os
    
    output_dir = os.environ.get('OUTPUT_DIR')
    if output_dir:
        return Path(output_dir).parent
    
    is_frozen = getattr(sys, 'frozen', False)
    if is_frozen:
        return Path.cwd()
    else:
        return Path(__file__).parent.parent.parent


# 项目根目录（动态获取，支持打包环境）
PROJECT_ROOT = _get_project_root()

# 导入数据库工具
# 使用 _raw 版本的轮询函数避免被 Phoenix 追踪（减少噪音日志）
from backend.db_tools.queue_tools import (
    fetch_next_task_raw,
    list_tasks_raw,
    update_task_status,  # 保留 @tool 版本，因为这些调用较少且有价值
    get_task,
    recover_stale_tasks,
)
from backend.db_tools.asset_tools import set_asset_status
from backend.services.notification_service import broadcast_sync


class TaskType(str, Enum):
    """任务类型"""
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"


# ============================================================================
#                              任务处理器基类
# ============================================================================

class BaseTaskHandler(ABC):
    """
    任务处理器抽象基类
    
    每种任务类型需要实现一个对应的 Handler
    """
    
    @property
    @abstractmethod
    def task_type(self) -> TaskType:
        """处理的任务类型"""
        pass
    
    @property
    def handler_name(self) -> str:
        """处理器名称"""
        return f"{self.task_type.value.capitalize()}Handler"
    
    @abstractmethod
    def execute(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        执行任务
        
        Args:
            task: 任务数据
            input_params: 输入参数
        
        Returns:
            执行结果 {"success": True/False, "urls": [...], "files": [...], ...}
        """
        pass
    
    def on_success(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        result: Dict[str, Any]
    ):
        """
        任务成功后的回调（可选重写）
        
        用于处理下载、更新关联状态等后续操作
        """
        pass
    
    def on_failure(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        error: str
    ):
        """任务失败后的回调（可选重写）"""
        pass


# ============================================================================
#                              图片任务处理器
# ============================================================================

class ImageTaskHandler(BaseTaskHandler):
    """
    图片生成任务处理器
    
    通过 ProviderRegistry 路由到对应的图片 Provider (Fal Image 等)
    
    支持两种 API 类型：
    - SYNC: 同步 API，直接返回结果
    - ASYNC: 异步 API，提交后轮询等待结果
    """
    
    # 默认超时配置（秒）
    DEFAULT_TIMEOUT = 300  # 5 分钟
    DEFAULT_POLL_INTERVAL = 2  # 2 秒轮询一次
    
    @property
    def task_type(self) -> TaskType:
        return TaskType.IMAGE
    
    def execute(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行图片生成"""
        from backend.services.media.registry import get_registry
        from backend.services.media.models import (
            MediaGenerationRequest,
            GenerationMode,
            ExecutionMode,
            ApiType,
        )
        
        task_id = task.get("id", "")[:8]
        task_subtype = task.get("task_subtype", "txt2img")
        
        # 提取参数
        prompt = input_params.get("prompt", "")
        model = input_params.get("model", "seedream-5.0")
        aspect_ratio = input_params.get("aspect_ratio", "1:1")
        size = input_params.get("size", "2K")
        
        # [LOG] 打印请求日志
        logger.info(f"[IMG] [{task_id}] 图片任务开始执行")
        logger.info(f"   ├─ 模式: {task_subtype}")
        logger.info(f"   ├─ 模型: {model}")
        logger.info(f"   ├─ 尺寸: {size}")
        logger.info(f"   ├─ 比例: {aspect_ratio}")
        logger.info(f"   └─ Prompt: {prompt[:100]}{'...' if len(prompt) > 100 else ''}")
        
        # 获取 Provider
        registry = get_registry()
        provider, model_config = registry.find_model(model)
        
        if not provider:
            logger.error(f"[IMG] [{task_id}] 未找到图片模型: {model}")
            return {
                "success": False,
                "error": f"未找到图片模型: {model}"
            }
        
        logger.info(f"   ├─ Provider: {provider.provider_name}")
        logger.info(f"   └─ API类型: {provider.api_type.value if hasattr(provider.api_type, 'value') else provider.api_type}")
        
        # 获取超时配置
        timeout = input_params.get("timeout", self.DEFAULT_TIMEOUT)
        poll_interval = input_params.get("poll_interval", self.DEFAULT_POLL_INTERVAL)
        
        # 构建请求
        mode = GenerationMode.TEXT_TO_IMAGE if task_subtype == "txt2img" else GenerationMode.IMAGE_TO_IMAGE
        
        # 处理图生图的输入图片
        input_image = None
        input_images = []  # 使用空列表而非 None，避免 Pydantic 验证错误
        
        # [LOG] 调试日志：打印完整的 input_params 中的图片相关参数
        logger.info(f"[IMG] [{task_id}] input_params 中的图片参数:")
        logger.info(f"   ├─ task_subtype: {task_subtype}")
        logger.info(f"   ├─ input_images: {input_params.get('input_images', 'NOT_FOUND')}")
        logger.info(f"   ├─ image_urls: {input_params.get('image_urls', 'NOT_FOUND')}")
        logger.info(f"   └─ input_image: {input_params.get('input_image', 'NOT_FOUND')}")
        
        if task_subtype == "img2img":
            # 兼容多种参数名: input_images (列表) / image_urls (列表) / input_image (单个)
            image_urls = input_params.get("input_images", [])
            if not image_urls:
                image_urls = input_params.get("image_urls", [])
            if not image_urls:
                input_image_param = input_params.get("input_image", "")
                if input_image_param:
                    image_urls = [input_image_param]
            
            if isinstance(image_urls, str):
                image_urls = [image_urls]
            
            if image_urls:
                input_image = image_urls[0]
                input_images = image_urls
                logger.info(f"   [ATTACH] 输入图片数: {len(image_urls)}")
                for i, url in enumerate(image_urls[:3]):
                    logger.info(f"   [ATTACH] 图片[{i}]: {url[:80]}...")
            else:
                logger.warning(f"   [WARN]️ img2img 模式但没有找到输入图片！")
        else:
            logger.info(f"   [INFO] 非 img2img 模式，跳过图片提取")
        
        # 合并 extra_params
        # 1. 先获取显式的 extra_params
        extra_params = input_params.get("extra_params", {})
        if isinstance(extra_params, str):
            try:
                extra_params = json.loads(extra_params)
            except:
                extra_params = {}
        
        # 2. 将 input_params 中未被明确使用的参数也放入 extra_params
        # 这样像 orientation, quality 这种扁平化存储的参数也能传递下去
        known_params = {
            "prompt", "model", "input_image", "input_images", 
            "aspect_ratio", "duration", "resolution", "generate_audio",
            "asset_id", "extra_params", "task_subtype", "timeout", "poll_interval"
        }
        
        for k, v in input_params.items():
            if k not in known_params and k not in extra_params:
                extra_params[k] = v
        
        # 添加额外参数
        extra_params["size"] = size
        extra_params["num_images"] = input_params.get("num_images", 1)
        extra_params["max_images"] = input_params.get("max_images", 1)
        
        request = MediaGenerationRequest(
            prompt=prompt,
            model=model,
            mode=mode,
            input_image=input_image,
            input_images=input_images,
            aspect_ratio=aspect_ratio,
            size=size,
            execution_mode=ExecutionMode.SYNC,  # Worker 内部使用同步模式
            wait_for_result=True,
            project_id=task.get("project_id"),
            entity_type=task.get("entity_type"),
            entity_id=task.get("entity_id"),
            asset_id=input_params.get("asset_id"),
            extra_params=extra_params,
        )
        
        # 根据 API 类型选择处理方式
        if provider.api_type == ApiType.ASYNC:
            # 异步 API：使用带进度回调的轮询
            logger.info(f"[IMG] [{task_id}] 使用异步模式，超时: {timeout}s，轮询间隔: {poll_interval}s")
            return self._execute_async(
                task=task,
                provider=provider,
                request=request,
                timeout=timeout,
                poll_interval=poll_interval,
            )
        else:
            # 同步 API：直接调用
            logger.info(f"[IMG] [{task_id}] 使用同步模式")
            return self._execute_sync(task, provider, request)
    
    def _execute_sync(
        self,
        task: Dict[str, Any],
        provider,
        request,
    ) -> Dict[str, Any]:
        """同步执行"""
        task_id = task.get("id", "")[:8]
        start_time = time.time()
        
        logger.info(f"[IMG] [{task_id}] 发起同步请求到 {provider.provider_name}...")
        
        result = provider.generate(
            request=request,
            wait_for_result=True,
            timeout=300,
        )
        
        elapsed = round(time.time() - start_time, 2)
        
        if result.success:
            urls = [asset.url for asset in result.assets if asset.url]
            logger.info(f"[IMG] [{task_id}] 同步请求成功 (耗时 {elapsed}s)")
            logger.info(f"   ├─ 生成数量: {len(urls)}")
            for i, url in enumerate(urls[:3]):
                logger.info(f"   {'└' if i == len(urls)-1 or i == 2 else '├'}─ URL[{i}]: {url[:80]}...")
            if len(urls) > 3:
                logger.info(f"   └─ ... 还有 {len(urls)-3} 个")
            
            return {
                "success": True,
                "urls": urls,
                "request_id": result.request_id,
                "elapsed_seconds": result.elapsed_seconds or elapsed,
            }
        else:
            logger.error(f"[IMG] [{task_id}] 同步请求失败 (耗时 {elapsed}s)")
            logger.error(f"   ├─ 错误码: {result.error_code or 'N/A'}")
            logger.error(f"   └─ 错误信息: {result.error_message or '未知错误'}")
            
            return {
                "success": False,
                "error": result.error_message or "图片生成失败",
                "error_code": result.error_code,
            }
    
    def _execute_async(
        self,
        task: Dict[str, Any],
        provider,
        request,
        timeout: int,
        poll_interval: int,
    ) -> Dict[str, Any]:
        """
        异步执行（带进度回调的轮询）
        
        1. 提交任务获取 request_id
        2. 循环轮询状态，推送进度事件
        3. 完成或超时后返回
        """
        from backend.services.media.models import TaskStatus
        
        task_id = task.get("id", "")
        task_id_short = task_id[:8]
        
        # 1. 提交任务
        logger.info(f"[IMG] [{task_id_short}] 提交异步请求到 {provider.provider_name}...")
        submit_result = provider._do_async_submit(request)
        
        if not submit_result.success:
            logger.error(f"[IMG] [{task_id_short}] 提交失败")
            logger.error(f"   ├─ 错误码: {submit_result.error_code or 'N/A'}")
            logger.error(f"   └─ 错误信息: {submit_result.error_message or '未知错误'}")
            return {
                "success": False,
                "error": submit_result.error_message or "提交任务失败",
                "error_code": submit_result.error_code,
            }
        
        request_id = submit_result.request_id
        logger.info(f"[IMG] [{task_id_short}] 任务已提交成功")
        logger.info(f"   └─ Request ID: {request_id}")
        
        # ⭐ 如果 submit 已直接返回完成结果（同步 API），直接使用，跳过轮询
        if submit_result.status in (TaskStatus.COMPLETED, TaskStatus.GENERATED) and submit_result.assets:
            urls = [asset.url for asset in submit_result.assets if asset.url]
            logger.info(f"[IMG] [{task_id_short}] 同步 API 直接返回结果，跳过轮询")
            logger.info(f"   ├─ 生成数量: {len(urls)}")
            for i, url in enumerate(urls[:3]):
                logger.info(f"   {'└' if i == len(urls)-1 or i == 2 else '├'}─ URL[{i}]: {url[:80]}...")
            return {
                "success": True,
                "urls": urls,
                "request_id": request_id,
                "elapsed_seconds": 0,
            }
        
        # ⭐ 立即保存 request_id，以便服务重启时能恢复查询
        try:
            update_task_status.invoke({
                "task_id": task_id,
                "status": "running",
                "output_result": json.dumps({
                    "request_id": request_id,
                    "model": request.model,
                    "submitted_at": datetime.utcnow().isoformat(),
                }, ensure_ascii=False)
            })
        except Exception as e:
            logger.warning(f"保存 request_id 失败: {e}")
        
        # 广播提交成功事件
        broadcast_sync("image_submitted", {
            "task_id": task_id,
            "request_id": request_id,
            "model": request.model,
            "timestamp": datetime.utcnow().isoformat(),
        })
        
        # 2. 轮询等待
        start_time = time.time()
        last_progress = None
        poll_count = 0
        
        logger.info(f"[IMG] [{task_id_short}] 开始轮询任务状态...")
        
        while time.time() - start_time < timeout:
            poll_count += 1
            try:
                query_result = provider._do_async_query(request_id)
                elapsed = round(time.time() - start_time, 1)
                status_str = query_result.status.value if hasattr(query_result.status, 'value') else str(query_result.status)
                
                # 检查状态
                if query_result.status in (TaskStatus.COMPLETED, TaskStatus.GENERATED):
                    # 成功完成
                    urls = [asset.url for asset in query_result.assets if asset.url]
                    logger.info(f"[IMG] [{task_id_short}] 异步任务完成 (轮询 {poll_count} 次, 耗时 {elapsed}s)")
                    logger.info(f"   ├─ 状态: {status_str}")
                    logger.info(f"   ├─ 生成数量: {len(urls)}")
                    for i, url in enumerate(urls[:3]):
                        logger.info(f"   {'└' if i == len(urls)-1 or i == 2 else '├'}─ URL[{i}]: {url[:80]}...")
                    if len(urls) > 3:
                        logger.info(f"   └─ ... 还有 {len(urls)-3} 个")
                    
                    return {
                        "success": True,
                        "urls": urls,
                        "request_id": request_id,
                        "elapsed_seconds": elapsed,
                    }
                
                elif query_result.status == TaskStatus.FAILED:
                    # 失败
                    logger.error(f"[IMG] [{task_id_short}] 异步任务失败 (轮询 {poll_count} 次, 耗时 {elapsed}s)")
                    logger.error(f"   ├─ 错误码: {query_result.error_code or 'N/A'}")
                    logger.error(f"   └─ 错误信息: {query_result.error_message or '未知错误'}")
                    return {
                        "success": False,
                        "error": query_result.error_message or "图片生成失败",
                        "error_code": query_result.error_code or "GENERATION_FAILED",
                    }
                
                else:
                    # 仍在处理中，推送进度事件
                    progress = query_result.progress
                    if progress != last_progress:
                        last_progress = progress
                        logger.info(f"[IMG] [{task_id_short}] 轮询 #{poll_count}: 状态={status_str}, 进度={progress}, 已耗时 {elapsed}s")
                        broadcast_sync("image_progress", {
                            "task_id": task_id,
                            "request_id": request_id,
                            "progress": progress,
                            "elapsed_seconds": elapsed,
                            "status": status_str,
                            "timestamp": datetime.utcnow().isoformat(),
                        })
                
            except Exception as e:
                logger.warning(f"[WARN]️ [{task_id_short}] 轮询 #{poll_count} 查询状态失败: {e}")
            
            # 等待下次轮询
            time.sleep(poll_interval)
        
        # 超时
        elapsed = round(time.time() - start_time, 1)
        logger.error(f"[IMG] [{task_id_short}] 异步任务超时 (轮询 {poll_count} 次, 耗时 {elapsed}s)")
        logger.error(f"   └─ 超时阈值: {timeout}s")
        return {
            "success": False,
            "error": f"图片生成超时 ({elapsed}秒)",
            "error_code": "TIMEOUT",
            "request_id": request_id,
        }
    
    def on_success(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        result: Dict[str, Any]
    ):
        """图片生成成功后的处理 - 使用下载队列"""
        task_id_short = task.get("id", "")[:8]
        entity_type = task.get("entity_type")
        
        # ⭐ 如果是公共库图片，使用专门的处理逻辑
        if entity_type == "public_character":
            self._update_public_character_image(task, input_params, result)
            return
        if entity_type == "public_prop":
            self._update_public_entity_image(task, input_params, result, "prop")
            return
        if entity_type == "public_scene":
            self._update_public_entity_image(task, input_params, result, "scene")
            return
        
        asset_id = input_params.get("asset_id")
        if not asset_id:
            return
        
        urls = result.get("urls", [])
        
        # 从 URL 推断文件格式
        file_format = "png"
        if urls:
            url_lower = urls[0].lower()
            if ".jpg" in url_lower or ".jpeg" in url_lower:
                file_format = "jpg"
            elif ".webp" in url_lower:
                file_format = "webp"
        
        try:
            # 更新 Asset 状态为 "generated"（等待下载）
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "generated",  # 图片生成后进入下载队列
                "file_url": urls[0] if urls else "",
                "file_format": file_format,
            })
            
            # 创建下载任务
            camera_angle_id = input_params.get("camera_angle_id")
            if urls:
                self._create_download_task(task, input_params, urls[0], asset_id, camera_angle_id)
            
            # ⭐ 如果是场景角度图，同步更新 scene_camera_angles 表的状态为 generating（等待下载）
            entity_type = task.get("entity_type")
            if camera_angle_id and entity_type == "scene" and urls:
                self._update_camera_angle_status(
                    camera_angle_id=camera_angle_id,
                    image_url=urls[0],
                    project_id=task.get("project_id", ""),
                    task_id_short=task_id_short,
                )
        except Exception as e:
            logger.error(f"[IMG] [{task_id_short}] 更新图片素材状态失败: {e}")
    
    def _update_camera_angle_status(
        self,
        camera_angle_id: int,
        image_url: str,
        project_id: str,
        task_id_short: str,
    ):
        """
        更新场景角度图的状态
        
        Args:
            camera_angle_id: 角度 ID
            image_url: 生成的图片 URL
            project_id: 项目 ID（用于 SSE 广播）
            task_id_short: 任务 ID 短码（用于日志）
        """
        try:
            from backend.db_tools.base_tools import get_db_session
            from backend.models.project_db import SceneCameraAngle
            from backend.services.notification_service import broadcast_sync
            
            session = get_db_session()
            try:
                angle = session.query(SceneCameraAngle).filter(
                    SceneCameraAngle.id == camera_angle_id
                ).first()
                
                if angle:
                    angle.image_url = image_url
                    angle.status = 'completed'
                    session.commit()
                    logger.info(f"[PHOTO] [{task_id_short}] 更新角度图状态: {angle.angle_name} -> completed")
                    
                    # 发送 SSE 通知前端
                    broadcast_sync(
                        "scene:angle_completed",
                        {
                            "scene_id": angle.scene_id,
                            "angle_id": angle.id,
                            "angle_index": angle.angle_index,
                            "angle_name": angle.angle_name,
                            "image_url": image_url,
                        },
                        project_id=project_id
                    )
                else:
                    logger.warning(f"[PHOTO] [{task_id_short}] 未找到角度 ID: {camera_angle_id}")
            finally:
                session.close()
        except Exception as e:
            logger.error(f"[PHOTO] [{task_id_short}] 更新角度图状态失败: {e}")
    
    def _update_public_character_image(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        result: Dict[str, Any]
    ):
        """
        更新公共角色的图片（任务成功后的回调）
        
        处理流程：
        1. 获取生成结果中的图片 URL
        2. 下载图片到本地（公共角色存储目录）
        3. 更新 public_characters 表的 images 和 preview_image_path
        4. 发送 SSE 通知前端刷新
        """
        from backend.db_tools.base_tools import get_db_session
        from backend.models.project_db import PublicCharacter
        from backend.services.message_registry import SSEEvents
        from backend.services.notification_service import broadcast_sync
        from backend.services.image_worker import download_image_to_local
        from pathlib import Path
        from datetime import datetime
        
        task_id_short = task.get("id", "")[:8]
        entity_id = task.get("entity_id")
        task_subtype = task.get("task_subtype", "txt2img")
        
        try:
            image_url = result.get("urls", [None])[0]
            if not image_url:
                logger.warning(f"[WARN]️ [{task_id_short}] 公共角色 {entity_id} 生成结果没有图片 URL")
                return
            
            # 下载图片到本地
            save_path = input_params.get("save_path", "")
            filename_prefix = input_params.get("filename_prefix", "preview")
            
            local_path = None
            if save_path:
                storage_path = Path(save_path)
                filename = f"{filename_prefix}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
                
                local_path = download_image_to_local(
                    url=image_url,
                    save_dir=storage_path,
                    filename=filename,
                    generate_thumbnail=True,
                )
                logger.info(f"[DL] [{task_id_short}] 公共角色图片已下载: {local_path}")
            
            # 更新数据库
            session = get_db_session()
            try:
                character = session.query(PublicCharacter).filter(
                    PublicCharacter.id == entity_id
                ).first()
                
                if not character:
                    logger.warning(f"[WARN]️ [{task_id_short}] 公共角色 {entity_id} 不存在")
                    return
                
                absolute_path = str(local_path) if local_path else image_url
                
                # 获取缩略图路径
                thumbnail_path = None
                if local_path and save_path:
                    storage_path = Path(save_path)
                    thumb_dir = storage_path / "thumbnails"
                    if thumb_dir.exists():
                        for thumb_file in thumb_dir.glob(f"{filename}*"):
                            thumbnail_path = str(thumb_file)
                            break
                
                # 确定图片 ID 前缀
                id_prefix = "edit" if task_subtype == "img2img" else "img"
                
                # 创建新图片记录
                new_image = {
                    "id": f"{id_prefix}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{entity_id}",
                    "file_path": absolute_path,
                    "thumbnail_path": thumbnail_path,
                    "prompt_used": input_params.get("prompt", "")[:200],
                    "model": input_params.get("model", "seedream-5.0"),
                    "is_primary": True,
                    "created_at": datetime.utcnow().isoformat(),
                }
                
                # 如果是改图，记录源图片 ID
                source_image_id = input_params.get("source_image_id")
                if source_image_id:
                    new_image["source_image_id"] = source_image_id
                
                # 更新 images_json
                current_images = character.images or []
                for img in current_images:
                    img["is_primary"] = False
                current_images.insert(0, new_image)
                character.images = current_images
                
                character.preview_image_path = absolute_path
                character.updated_at = datetime.utcnow()
                session.commit()
                
                character_name = input_params.get("character_name", character.name)
                
                # ⭐ 发送 SSE 通知前端刷新
                sse_payload = {
                    "id": entity_id,
                    "image_path": absolute_path,
                    "image_id": new_image["id"],
                    "total_images": len(current_images),
                    "message": f"「{character_name}」的预览图已生成",
                }
                logger.info(f"[SSE] [{task_id_short}] 发送 SSE 事件: {SSEEvents.PUBLIC_CHARACTER_IMAGE_COMPLETED}")
                logger.info(f"   └─ payload: {sse_payload}")
                broadcast_sync(
                    SSEEvents.PUBLIC_CHARACTER_IMAGE_COMPLETED,
                    sse_payload
                )
                
                logger.info(f"[OK] [{task_id_short}] 公共角色 {character_name} ({entity_id}) 图片更新成功")
                
            finally:
                session.close()
                
        except Exception as e:
            logger.error(f"❌ [{task_id_short}] 更新公共角色图片失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
    
    def _update_public_entity_image(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        result: Dict[str, Any],
        entity_type_name: str,  # "prop" or "scene"
    ):
        """
        更新公共道具/场景的图片（任务成功后的回调）
        
        通用处理：下载图片 → 更新数据库 → SSE 通知
        """
        from backend.db_tools.base_tools import get_db_session
        from backend.models.project_db import PublicProp, PublicScene
        from backend.services.message_registry import SSEEvents
        from backend.services.notification_service import broadcast_sync
        from backend.services.image_worker import download_image_to_local
        from pathlib import Path
        from datetime import datetime
        
        task_id_short = task.get("id", "")[:8]
        entity_id = task.get("entity_id")
        label = "道具" if entity_type_name == "prop" else "场景"
        Model = PublicProp if entity_type_name == "prop" else PublicScene
        sse_completed = SSEEvents.PUBLIC_PROP_IMAGE_COMPLETED if entity_type_name == "prop" else SSEEvents.PUBLIC_SCENE_IMAGE_COMPLETED
        
        try:
            image_url = result.get("urls", [None])[0]
            if not image_url:
                logger.warning(f"[WARN] [{task_id_short}] 公共{label} {entity_id} 生成结果没有图片 URL")
                return
            
            save_path = input_params.get("save_path", "")
            filename_prefix = input_params.get("filename_prefix", "preview")
            
            local_path = None
            if save_path:
                storage_path = Path(save_path)
                filename = f"{filename_prefix}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
                local_path = download_image_to_local(
                    url=image_url,
                    save_dir=storage_path,
                    filename=filename,
                    generate_thumbnail=True,
                )
                logger.info(f"[DL] [{task_id_short}] 公共{label}图片已下载: {local_path}")
            
            session = get_db_session()
            try:
                entity = session.query(Model).filter(Model.id == entity_id).first()
                if not entity:
                    logger.warning(f"[WARN] [{task_id_short}] 公共{label} {entity_id} 不存在")
                    return
                
                absolute_path = str(local_path) if local_path else image_url
                
                thumbnail_path = None
                if local_path and save_path:
                    thumb_dir = Path(save_path) / "thumbnails"
                    if thumb_dir.exists():
                        for tf in thumb_dir.glob(f"{filename}*"):
                            thumbnail_path = str(tf)
                            break
                
                new_image = {
                    "id": f"img_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{entity_id}",
                    "file_path": absolute_path,
                    "thumbnail_path": thumbnail_path,
                    "prompt_used": input_params.get("prompt", "")[:200],
                    "model": input_params.get("model", "seedream-5.0"),
                    "is_primary": True,
                    "created_at": datetime.utcnow().isoformat(),
                }
                
                current_images = entity.images or []
                for img in current_images:
                    img["is_primary"] = False
                current_images.insert(0, new_image)
                entity.images = current_images
                
                entity.preview_image_path = absolute_path
                entity.updated_at = datetime.utcnow()
                session.commit()
                
                entity_name = input_params.get("character_name", entity.name)
                
                sse_payload = {
                    "id": entity_id,
                    "image_path": absolute_path,
                    "image_id": new_image["id"],
                    "total_images": len(current_images),
                    "message": f"「{entity_name}」的预览图已生成",
                }
                broadcast_sync(sse_completed, sse_payload)
                logger.info(f"[OK] [{task_id_short}] 公共{label} {entity_name} ({entity_id}) 图片更新成功")
                
            finally:
                session.close()
                
        except Exception as e:
            logger.error(f"❌ [{task_id_short}] 更新公共{label}图片失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
    
    def _create_download_task(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        url: str,
        asset_id: str,
        camera_angle_id: Optional[int] = None
    ):
        """创建下载任务"""
        try:
            from backend.db_tools.download_tools import create_download_task
            
            # 构建参数，camera_angle_id 只有在有效值时才传递
            params = {
                "url": url,
                "media_type": "image",
                "project_id": task.get("project_id") or "",
                "entity_type": task.get("entity_type") or "",
                "entity_id": task.get("entity_id") or 0,
                "asset_id": asset_id,
            }
            # camera_angle_id 只有在有效值时才传递（避免 None 导致 Pydantic 验证失败）
            if camera_angle_id is not None and camera_angle_id > 0:
                params["camera_angle_id"] = camera_angle_id
            
            create_download_task.invoke(params)
            logger.info(f"[IMG] 已创建图片下载任务: {asset_id[:8]}")
        except Exception as e:
            logger.error(f"[IMG] 创建图片下载任务失败: {e}")
    
    def on_failure(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        error: str
    ):
        """图片生成失败后的处理"""
        task_id_short = task.get("id", "")[:8]
        asset_id = input_params.get("asset_id")
        camera_angle_id = input_params.get("camera_angle_id")
        entity_type = task.get("entity_type")
        project_id = task.get("project_id", "")
        
        # 更新 Asset 状态为 failed
        if asset_id:
            try:
                set_asset_status.invoke({
                    "asset_id": asset_id,
                    "status": "failed",
                    "error_message": error,
                })
                logger.info(f"[IMG] [{task_id_short}] Asset 状态已更新为 failed")
            except Exception as e:
                logger.error(f"[IMG] [{task_id_short}] 更新 Asset 状态失败: {e}")
        
        # ⭐ 如果是场景角度图，更新角度图状态为 failed
        if camera_angle_id and entity_type == "scene":
            self._update_camera_angle_failed(
                camera_angle_id=camera_angle_id,
                error=error,
                project_id=project_id,
                task_id_short=task_id_short,
            )
        
        # ⭐ 如果是公共角色图片，发送失败通知
        if entity_type == "public_character":
            self._notify_public_character_failed(task, input_params, error)
    
    def _notify_public_character_failed(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        error: str
    ):
        """
        公共角色图片生成失败的通知
        
        发送 SSE 通知前端显示错误
        """
        from backend.services.message_registry import SSEEvents
        from backend.services.notification_service import broadcast_sync
        
        task_id_short = task.get("id", "")[:8]
        entity_id = task.get("entity_id")
        character_name = input_params.get("character_name", f"角色 {entity_id}")
        
        # 发送 SSE 通知
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_IMAGE_FAILED,
            {
                "id": entity_id,
                "error": error,
                "message": f"「{character_name}」的图片生成失败: {error}",
            }
        )
        
        logger.warning(f"[WARN]️ [{task_id_short}] 公共角色 {character_name} ({entity_id}) 图片生成失败: {error}")
    
    def _update_camera_angle_failed(
        self,
        camera_angle_id: int,
        error: str,
        project_id: str,
        task_id_short: str,
    ):
        """
        更新场景角度图的状态为失败
        
        Args:
            camera_angle_id: 角度 ID
            error: 错误信息
            project_id: 项目 ID（用于 SSE 广播）
            task_id_short: 任务 ID 短码（用于日志）
        """
        try:
            from backend.db_tools.base_tools import get_db_session
            from backend.models.project_db import SceneCameraAngle
            from backend.services.notification_service import broadcast_sync
            
            session = get_db_session()
            try:
                angle = session.query(SceneCameraAngle).filter(
                    SceneCameraAngle.id == camera_angle_id
                ).first()
                
                if angle:
                    angle.status = 'failed'
                    session.commit()
                    logger.info(f"[PHOTO] [{task_id_short}] 更新角度图状态: {angle.angle_name} -> failed")
                    
                    # 发送 SSE 通知前端
                    broadcast_sync(
                        "scene:angle_failed",
                        {
                            "scene_id": angle.scene_id,
                            "angle_id": angle.id,
                            "angle_index": angle.angle_index,
                            "angle_name": angle.angle_name,
                            "error": error,
                        },
                        project_id=project_id
                    )
                else:
                    logger.warning(f"[PHOTO] [{task_id_short}] 未找到角度 ID: {camera_angle_id}")
            finally:
                session.close()
        except Exception as e:
            logger.error(f"[PHOTO] [{task_id_short}] 更新角度图失败状态失败: {e}")


# ============================================================================
#                              视频任务处理器
# ============================================================================

class VideoTaskHandler(BaseTaskHandler):
    """
    视频生成任务处理器
    
    通过 ProviderRegistry 路由到对应的视频 Provider（Seedance/Sora2 等）
    
    支持两种 API 类型：
    - SYNC: 同步 API，直接返回结果
    - ASYNC: 异步 API，提交后轮询等待结果
    
    对于 ASYNC API，会使用带进度回调的轮询机制。
    """
    
    # 默认超时配置（秒）
    DEFAULT_TIMEOUT = 1800  # 30 分钟，视频生成通常需要较长时间
    DEFAULT_POLL_INTERVAL = 5  # 5 秒轮询一次
    
    @property
    def task_type(self) -> TaskType:
        return TaskType.VIDEO
    
    def execute(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行视频生成"""
        from backend.services.media.registry import get_registry
        from backend.services.media.models import (
            MediaGenerationRequest,
            GenerationMode,
            ExecutionMode,
            ApiType,
        )
        
        task_id = task.get("id", "")[:8]
        registry = get_registry()
        model = input_params.get("model", "")
        
        # [LOG] 打印请求日志
        logger.info(f"🎬 [{task_id}] 视频任务开始执行")
        logger.info(f"   ├─ 模型: {model}")
        
        # 查找 Provider
        provider, model_config = registry.find_model(model)
        if not provider:
            logger.error(f"🎬 [{task_id}] 未找到视频模型: {model}")
            return {
                "success": False,
                "error": f"未找到视频模型: {model}"
            }
        
        logger.info(f"   ├─ Provider: {provider.provider_name}")
        logger.info(f"   ├─ API类型: {provider.api_type.value if hasattr(provider.api_type, 'value') else provider.api_type}")
        
        # 获取超时配置
        timeout = input_params.get("timeout", self.DEFAULT_TIMEOUT)
        poll_interval = input_params.get("poll_interval", self.DEFAULT_POLL_INTERVAL)
        
        # 构建请求
        task_subtype = task.get("task_subtype", "txt2vid")
        mode = GenerationMode.TEXT_TO_VIDEO if task_subtype == "txt2vid" else GenerationMode.IMAGE_TO_VIDEO
        
        # 合并 extra_params
        # 1. 先获取显式的 extra_params
        extra_params = input_params.get("extra_params", {})
        if isinstance(extra_params, str):
            try:
                extra_params = json.loads(extra_params)
            except:
                extra_params = {}
        
        # 2. 将 input_params 中未被明确使用的参数也放入 extra_params
        # 这样像 orientation, quality 这种扁平化存储的参数也能传递下去
        known_params = {
            "prompt", "model", "input_image", "input_images", 
            "aspect_ratio", "duration", "resolution", "generate_audio",
            "asset_id", "extra_params", "task_subtype", "timeout", "poll_interval"
        }
        
        for k, v in input_params.items():
            if k not in known_params and k not in extra_params:
                extra_params[k] = v
        
        request = MediaGenerationRequest(
            prompt=input_params.get("prompt", ""),
            model=model,
            mode=mode,
            input_image=input_params.get("input_image"),
            aspect_ratio=input_params.get("aspect_ratio", "16:9"),
            duration=input_params.get("duration", "5"),
            resolution=input_params.get("resolution", "720p"),
            generate_audio=input_params.get("generate_audio", True),
            execution_mode=ExecutionMode.SYNC,  # Worker 内部使用同步模式
            wait_for_result=True,
            project_id=task.get("project_id"),
            entity_type=task.get("entity_type"),
            entity_id=task.get("entity_id"),
            asset_id=input_params.get("asset_id"),
            extra_params=extra_params,
        )
        
        # [LOG] 打印请求详情
        prompt = input_params.get("prompt", "")
        logger.info(f"   ├─ 模式: {task_subtype} ({mode.value if hasattr(mode, 'value') else mode})")
        logger.info(f"   ├─ 比例: {request.aspect_ratio}")
        logger.info(f"   ├─ 时长: {request.duration}")
        logger.info(f"   ├─ 分辨率: {request.resolution}")
        if request.input_image:
            logger.info(f"   ├─ 输入图片: {request.input_image[:60]}...")
        if extra_params:
            logger.info(f"   ├─ 额外参数: {json.dumps(extra_params, ensure_ascii=False)[:100]}")
        logger.info(f"   └─ Prompt: {prompt[:100]}{'...' if len(prompt) > 100 else ''}")
        
        # 根据 API 类型选择处理方式
        if provider.api_type == ApiType.ASYNC:
            # 异步 API：使用带进度回调的轮询
            logger.info(f"🎬 [{task_id}] 使用异步模式，超时: {timeout}s，轮询间隔: {poll_interval}s")
            return self._execute_async(
                task=task,
                provider=provider,
                request=request,
                timeout=timeout,
                poll_interval=poll_interval,
            )
        else:
            # 同步 API：直接调用
            logger.info(f"🎬 [{task_id}] 使用同步模式")
            return self._execute_sync(task, provider, request)
    
    def _execute_sync(
        self,
        task: Dict[str, Any],
        provider,
        request,
    ) -> Dict[str, Any]:
        """同步执行"""
        task_id = task.get("id", "")[:8]
        start_time = time.time()
        
        logger.info(f"🎬 [{task_id}] 发起同步请求到 {provider.provider_name}...")
        
        result = provider.generate(
            request=request,
            wait_for_result=True,
            timeout=600,
        )
        
        elapsed = round(time.time() - start_time, 2)
        
        if result.success:
            urls = [asset.url for asset in result.assets if asset.url]
            logger.info(f"🎬 [{task_id}] 同步请求成功 (耗时 {elapsed}s)")
            logger.info(f"   ├─ Request ID: {result.request_id[:24] if result.request_id else 'N/A'}...")
            logger.info(f"   ├─ 生成数量: {len(urls)}")
            for i, url in enumerate(urls[:2]):
                logger.info(f"   {'└' if i == len(urls)-1 or i == 1 else '├'}─ URL[{i}]: {url[:80]}...")
            if len(urls) > 2:
                logger.info(f"   └─ ... 还有 {len(urls)-2} 个")
            
            return {
                "success": True,
                "urls": urls,
                "request_id": result.request_id,
                "elapsed_seconds": result.elapsed_seconds or elapsed,
            }
        else:
            logger.error(f"🎬 [{task_id}] 同步请求失败 (耗时 {elapsed}s)")
            logger.error(f"   ├─ 错误码: {result.error_code or 'N/A'}")
            logger.error(f"   └─ 错误信息: {result.error_message or '未知错误'}")
            
            return {
                "success": False,
                "error": result.error_message or "视频生成失败",
                "error_code": result.error_code,
            }
    
    def _execute_async(
        self,
        task: Dict[str, Any],
        provider,
        request,
        timeout: int,
        poll_interval: int,
    ) -> Dict[str, Any]:
        """
        异步执行（带进度回调的轮询）
        
        1. 提交任务获取 request_id
        2. 循环轮询状态，推送进度事件
        3. 完成或超时后返回
        """
        from backend.services.media.models import TaskStatus
        
        task_id = task.get("id", "")
        task_id_short = task_id[:8]
        
        # 1. 提交任务
        logger.info(f"🎬 [{task_id_short}] 提交异步请求到 {provider.provider_name}...")
        submit_result = provider._do_async_submit(request)
        
        if not submit_result.success:
            logger.error(f"🎬 [{task_id_short}] 提交失败")
            logger.error(f"   ├─ 错误码: {submit_result.error_code or 'N/A'}")
            logger.error(f"   └─ 错误信息: {submit_result.error_message or '未知错误'}")
            return {
                "success": False,
                "error": submit_result.error_message or "提交任务失败",
                "error_code": submit_result.error_code,
            }
        
        request_id = submit_result.request_id
        logger.info(f"🎬 [{task_id_short}] 任务已提交成功")
        logger.info(f"   └─ Request ID: {request_id}")
        
        # ⭐ 立即保存 request_id，以便服务重启时能恢复查询
        try:
            update_task_status.invoke({
                "task_id": task_id,
                "status": "running",
                "output_result": json.dumps({
                    "request_id": request_id,
                    "model": request.model,
                    "submitted_at": datetime.utcnow().isoformat(),
                }, ensure_ascii=False)
            })
        except Exception as e:
            logger.warning(f"保存 request_id 失败: {e}")
        
        # 广播提交成功事件
        broadcast_sync("video_submitted", {
            "task_id": task_id,
            "request_id": request_id,
            "model": request.model,
            "timestamp": datetime.utcnow().isoformat(),
        })
        
        # 2. 轮询等待
        start_time = time.time()
        last_progress = None
        poll_count = 0
        
        logger.info(f"🎬 [{task_id_short}] 开始轮询任务状态...")
        
        while time.time() - start_time < timeout:
            poll_count += 1
            try:
                query_result = provider._do_async_query(request_id)
                elapsed = round(time.time() - start_time, 1)
                status_str = query_result.status.value if hasattr(query_result.status, 'value') else str(query_result.status)
                
                # 检查状态
                if query_result.status in (TaskStatus.COMPLETED, TaskStatus.GENERATED):
                    # 成功完成
                    urls = [asset.url for asset in query_result.assets if asset.url]
                    logger.info(f"🎬 [{task_id_short}] 异步任务完成 (轮询 {poll_count} 次, 耗时 {elapsed}s)")
                    logger.info(f"   ├─ 状态: {status_str}")
                    logger.info(f"   ├─ 生成数量: {len(urls)}")
                    for i, url in enumerate(urls[:2]):
                        logger.info(f"   {'└' if i == len(urls)-1 or i == 1 else '├'}─ URL[{i}]: {url[:80]}...")
                    if len(urls) > 2:
                        logger.info(f"   └─ ... 还有 {len(urls)-2} 个")
                    
                    return {
                        "success": True,
                        "urls": urls,
                        "request_id": request_id,
                        "elapsed_seconds": elapsed,
                    }
                
                elif query_result.status == TaskStatus.FAILED:
                    # 失败
                    logger.error(f"🎬 [{task_id_short}] 异步任务失败 (轮询 {poll_count} 次, 耗时 {elapsed}s)")
                    logger.error(f"   ├─ 错误码: {query_result.error_code or 'N/A'}")
                    logger.error(f"   └─ 错误信息: {query_result.error_message or '未知错误'}")
                    return {
                        "success": False,
                        "error": query_result.error_message or "视频生成失败",
                        "error_code": query_result.error_code or "GENERATION_FAILED",
                    }
                
                else:
                    # 仍在处理中，推送进度事件
                    progress = query_result.progress
                    if progress != last_progress:
                        last_progress = progress
                        logger.info(f"🎬 [{task_id_short}] 轮询 #{poll_count}: 状态={status_str}, 进度={progress}%, 已耗时 {elapsed}s")
                        broadcast_sync("video_progress", {
                            "task_id": task_id,
                            "request_id": request_id,
                            "progress": progress,
                            "elapsed_seconds": elapsed,
                            "status": status_str,
                            "timestamp": datetime.utcnow().isoformat(),
                        })
                
            except Exception as e:
                logger.warning(f"[WARN]️ [{task_id_short}] 轮询 #{poll_count} 查询状态失败: {e}")
            
            # 等待下次轮询
            time.sleep(poll_interval)
        
        # 超时
        elapsed = round(time.time() - start_time, 1)
        logger.error(f"🎬 [{task_id_short}] 异步任务超时 (轮询 {poll_count} 次, 耗时 {elapsed}s)")
        logger.error(f"   └─ 超时阈值: {timeout}s")
        return {
            "success": False,
            "error": f"视频生成超时 ({elapsed}秒)",
            "error_code": "TIMEOUT",
            "request_id": request_id,
        }
    
    def on_success(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        result: Dict[str, Any]
    ):
        """视频生成成功后处理"""
        asset_id = input_params.get("asset_id")
        if not asset_id:
            return
        
        urls = result.get("urls", [])
        
        try:
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "generated",  # 视频生成后进入下载队列
                "file_url": urls[0] if urls else "",
                "file_format": "mp4",
            })
            
            # 创建下载任务
            if urls:
                self._create_download_task(task, input_params, urls[0], asset_id)
        except Exception as e:
            logger.error(f"更新视频素材状态失败: {e}")
    
    def _create_download_task(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        url: str,
        asset_id: str
    ):
        """创建下载任务"""
        try:
            from backend.db_tools.download_tools import create_download_task
            
            create_download_task.invoke({
                "url": url,
                "media_type": "video",
                "project_id": task.get("project_id") or "",
                "entity_type": task.get("entity_type") or "",
                "entity_id": task.get("entity_id") or 0,
                "asset_id": asset_id,
            })
            logger.info(f"[DL] 已创建视频下载任务: {asset_id[:8]}")
        except Exception as e:
            logger.error(f"创建下载任务失败: {e}")


# ============================================================================
#                              音频任务处理器
# ============================================================================

class AudioTaskHandler(BaseTaskHandler):
    """
    音频生成任务处理器
    
    预留接口，后续可接入 TTS、音效生成等
    """
    
    @property
    def task_type(self) -> TaskType:
        return TaskType.AUDIO
    
    def execute(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行音频生成"""
        # TODO: 实现音频生成逻辑
        return {
            "success": False,
            "error": "音频生成功能暂未实现"
        }


# ============================================================================
#                              统一媒体 Worker
# ============================================================================

class MediaWorker:
    """
    统一媒体任务 Worker
    
    消费 TaskQueue 中的所有媒体任务，根据 task_type 派发到对应的 Handler。
    """
    
    # 默认支持的任务类型
    DEFAULT_TASK_TYPES = ["image", "video"]
    
    def __init__(
        self,
        max_workers: int = 6,
        poll_interval: float = 2.0,
        batch_size: int = 6,
        task_types: List[str] = None,
    ):
        """
        初始化 Worker
        
        Args:
            max_workers: 最大并发工作线程数
            poll_interval: 轮询间隔（秒）
            batch_size: 每次获取的任务数量
            task_types: 要处理的任务类型列表，默认 ["image", "video"]
        """
        self.max_workers = max_workers
        self.poll_interval = poll_interval
        self.batch_size = batch_size
        self.task_types = task_types or self.DEFAULT_TASK_TYPES
        
        self._running = False
        self._executor: Optional[ThreadPoolExecutor] = None
        self._poll_thread: Optional[threading.Thread] = None
        
        # 任务处理器注册表
        self._handlers: Dict[str, BaseTaskHandler] = {}
        
        # 活跃任务追踪
        self._active_tasks: Dict[str, Dict[str, Any]] = {}
        self._active_lock = threading.Lock()
        
        # SSE 事件订阅者
        self._subscribers: Dict[str, queue.Queue] = {}
        self._subscriber_lock = threading.Lock()
        
        # 注册默认处理器
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        """注册默认任务处理器"""
        self.register_handler(ImageTaskHandler())
        self.register_handler(VideoTaskHandler())
        self.register_handler(AudioTaskHandler())
    
    def register_handler(self, handler: BaseTaskHandler):
        """
        注册任务处理器
        
        Args:
            handler: 任务处理器实例
        """
        self._handlers[handler.task_type.value] = handler
        logger.info(f"[LOG] 注册任务处理器: {handler.handler_name}")
    
    def get_handler(self, task_type: str) -> Optional[BaseTaskHandler]:
        """获取任务处理器"""
        return self._handlers.get(task_type)
    
    def start(self):
        """启动 Worker"""
        if self._running:
            logger.warning("MediaWorker 已在运行中")
            return
        
        # 恢复中断的任务
        self._recover_interrupted_tasks()
        
        self._running = True
        self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()
        
        types_str = ", ".join(self.task_types)
        logger.info(f"[START] MediaWorker 已启动 (并发数: {self.max_workers}, 任务类型: [{types_str}])")
    
    def stop(self, wait: bool = True):
        """
        停止 Worker
        
        Args:
            wait: 是否等待当前任务完成
        """
        self._running = False
        
        if self._executor:
            self._executor.shutdown(wait=wait)
            self._executor = None
        
        logger.info("[STOP] MediaWorker 已停止")
    
    def is_running(self) -> bool:
        """是否正在运行"""
        return self._running
    
    def get_active_tasks(self) -> List[Dict[str, Any]]:
        """获取当前活跃任务"""
        with self._active_lock:
            return list(self._active_tasks.values())
    
    def get_stats(self) -> Dict[str, Any]:
        """获取 Worker 统计信息"""
        with self._active_lock:
            active_by_type = {}
            for task in self._active_tasks.values():
                task_type = task.get("task_type", "unknown")
                active_by_type[task_type] = active_by_type.get(task_type, 0) + 1
        
        return {
            "running": self._running,
            "max_workers": self.max_workers,
            "task_types": self.task_types,
            "active_tasks_count": len(self._active_tasks),
            "active_by_type": active_by_type,
            "registered_handlers": list(self._handlers.keys()),
        }
    
    def _recover_interrupted_tasks(self):
        """
        恢复服务重启前被中断的任务
        
        流程：
        1. 获取所有 running 状态的任务
        2. 检查任务是否有 request_id（已提交到云端）
        3. 如果有 request_id，查询云端状态：
           - 云端已完成 -> 直接获取结果并更新状态
           - 云端进行中 -> 恢复轮询同步
           - 云端失败/不存在 -> 重置为 pending 重新执行
        4. 如果没有 request_id，说明任务未提交成功，重置为 pending
        """
        from backend.db_tools.queue_tools import list_tasks
        from backend.services.media.registry import get_registry
        from backend.services.media.models import TaskStatus
        
        logger.info("[RECOVER] 开始检查中断的任务...")
        
        for task_type in self.task_types:
            try:
                # 获取所有 running 状态的任务（使用 _raw 版本避免被追踪）
                result = list_tasks_raw(status="running", task_type=task_type, limit=100)
                
                if not result.get("success"):
                    continue
                
                running_tasks = result.get("tasks", [])
                if not running_tasks:
                    continue
                
                logger.info(f"[RECOVER] 发现 {len(running_tasks)} 个中断的 {task_type} 任务，开始检查云端状态...")
                
                recovered_count = 0
                synced_count = 0
                reset_count = 0
                
                for task in running_tasks:
                    task_id = task.get("id", "")
                    task_id_short = task_id[:8]
                    
                    # 解析 output_result 获取 request_id
                    output_result = task.get("output_result", "")
                    request_id = None
                    if output_result:
                        try:
                            output_data = json.loads(output_result) if isinstance(output_result, str) else output_result
                            request_id = output_data.get("request_id")
                        except:
                            pass
                    
                    if not request_id:
                        # 没有 request_id，说明任务未成功提交，重置为 pending
                        logger.info(f"   [{task_id_short}] 无 request_id，重置为 pending")
                        self._reset_task_to_pending(task_id)
                        reset_count += 1
                        continue
                    
                    # 有 request_id，查询云端状态
                    logger.info(f"   [{task_id_short}] 查询云端状态 (request_id: {request_id[:16]}...)")
                    
                    # 获取模型和 Provider
                    input_params = task.get("input_params", {})
                    if isinstance(input_params, str):
                        try:
                            input_params = json.loads(input_params)
                        except:
                            input_params = {}
                    
                    model = input_params.get("model", "")
                    registry = get_registry()
                    provider, _ = registry.find_model(model)
                    
                    if not provider:
                        logger.warning(f"   [{task_id_short}] 找不到 Provider for model={model}，重置为 pending")
                        self._reset_task_to_pending(task_id)
                        reset_count += 1
                        continue
                    
                    # 查询云端状态
                    try:
                        query_result = provider._do_async_query(request_id)
                        
                        if query_result.status in (TaskStatus.COMPLETED, TaskStatus.GENERATED):
                            # 云端已完成，直接获取结果
                            urls = [asset.url for asset in query_result.assets if asset.url]
                            logger.info(f"   [{task_id_short}] [OK] 云端已完成，获取到 {len(urls)} 个资源")
                            
                            # 构建结果
                            result_data = {
                                "success": True,
                                "urls": urls,
                                "request_id": request_id,
                                "recovered": True,
                            }
                            
                            # 调用 on_success 回调（创建下载任务等）
                            # 这是修复启动恢复时下载任务丢失的关键
                            handler = self._handlers.get(task_type)
                            if handler and urls:
                                try:
                                    handler.on_success(task, input_params, result_data)
                                    logger.info(f"   [{task_id_short}] 已触发 on_success 回调（创建下载任务）")
                                except Exception as e:
                                    logger.error(f"   [{task_id_short}] on_success 回调失败: {e}")
                            
                            # 更新任务状态为完成
                            update_task_status.invoke({
                                "task_id": task_id,
                                "status": "completed",
                                "output_result": json.dumps(result_data, ensure_ascii=False)
                            })
                            
                            recovered_count += 1
                            
                        elif query_result.status == TaskStatus.FAILED:
                            # 云端失败，重置为 pending 重试
                            error_msg = query_result.error_message or "云端任务失败"
                            logger.warning(f"   [{task_id_short}] ❌ 云端失败: {error_msg}，重置为 pending")
                            self._reset_task_to_pending(task_id)
                            reset_count += 1
                            
                        else:
                            # 云端仍在进行中，提交到执行器继续轮询
                            logger.info(f"   [{task_id_short}] [POLL] 云端进行中，恢复轮询同步")
                            
                            # 创建恢复任务提交到执行器
                            if self._executor:
                                self._executor.submit(
                                    self._resume_polling_task,
                                    task,
                                    request_id,
                                    provider
                                )
                            synced_count += 1
                            
                    except Exception as e:
                        # 查询失败（可能云端任务已过期），重置为 pending
                        logger.warning(f"   [{task_id_short}] [WARN]️ 查询云端失败: {e}，重置为 pending")
                        self._reset_task_to_pending(task_id)
                        reset_count += 1
                
                # 汇总日志
                if recovered_count + synced_count + reset_count > 0:
                    logger.info(f"[RECOVER] {task_type} 任务恢复完成: "
                               f"直接恢复={recovered_count}, 继续同步={synced_count}, 重置重试={reset_count}")
                
            except Exception as e:
                logger.error(f"❌ 恢复 {task_type} 中断任务时出错: {e}")
    
    def _reset_task_to_pending(self, task_id: str):
        """将任务重置为 pending 状态"""
        try:
            update_task_status.invoke({
                "task_id": task_id,
                "status": "pending"
            })
        except Exception as e:
            logger.error(f"重置任务状态失败: {e}")
    
    def _resume_polling_task(
        self,
        task: Dict[str, Any],
        request_id: str,
        provider
    ):
        """
        恢复轮询已提交的云端任务
        
        此方法在单独的线程中运行，继续轮询云端任务状态直到完成或超时
        """
        from backend.services.media.models import TaskStatus
        
        task_id = task.get("id", "")
        task_id_short = task_id[:8]
        task_type = task.get("task_type", "")
        
        logger.info(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        logger.info(f"[POLL] 恢复轮询任务: {task_id_short}")
        logger.info(f"   └─ Request ID: {request_id[:16]}...")
        
        # 解析输入参数
        input_params = task.get("input_params", {})
        if isinstance(input_params, str):
            try:
                input_params = json.loads(input_params)
            except:
                input_params = {}
        
        # 记录活跃任务
        with self._active_lock:
            self._active_tasks[task_id] = {
                "task_id": task_id,
                "task_type": task_type,
                "status": "running",
                "started_at": datetime.utcnow().isoformat(),
                "resumed": True,
                **task
            }
        
        # 获取 Handler
        handler = self.get_handler(task_type)
        
        # 轮询配置
        timeout = input_params.get("timeout", 1800)  # 30 分钟
        poll_interval = input_params.get("poll_interval", 5)
        
        start_time = time.time()
        poll_count = 0
        last_progress = None
        
        try:
            while time.time() - start_time < timeout:
                poll_count += 1
                try:
                    query_result = provider._do_async_query(request_id)
                    elapsed = round(time.time() - start_time, 1)
                    status_str = query_result.status.value if hasattr(query_result.status, 'value') else str(query_result.status)
                    
                    if query_result.status in (TaskStatus.COMPLETED, TaskStatus.GENERATED):
                        # 成功完成
                        urls = [asset.url for asset in query_result.assets if asset.url]
                        logger.info(f"[POLL] [{task_id_short}] 恢复任务完成 (轮询 {poll_count} 次, 耗时 {elapsed}s)")
                        logger.info(f"   └─ 生成数量: {len(urls)}")
                        
                        result = {
                            "success": True,
                            "urls": urls,
                            "request_id": request_id,
                            "elapsed_seconds": elapsed,
                            "resumed": True,
                        }
                        
                        # 回调处理
                        if handler:
                            handler.on_success(task, input_params, result)
                        
                        # 更新任务状态
                        update_task_status.invoke({
                            "task_id": task_id,
                            "status": "completed",
                            "output_result": json.dumps(result, ensure_ascii=False)
                        })
                        
                        # 广播完成事件
                        self._broadcast_event({
                            "type": "task_completed",
                            "task_id": task_id,
                            "task_type": task_type,
                            "entity_type": task.get("entity_type"),
                            "entity_id": task.get("entity_id"),
                            "asset_id": input_params.get("asset_id"),
                            "result": result,
                            "resumed": True,
                            "timestamp": datetime.utcnow().isoformat()
                        })
                        
                        return
                    
                    elif query_result.status == TaskStatus.FAILED:
                        # 失败
                        error_msg = query_result.error_message or "生成失败"
                        logger.error(f"[POLL] [{task_id_short}] 恢复任务失败: {error_msg}")
                        
                        if handler:
                            handler.on_failure(task, input_params, error_msg)
                        
                        update_task_status.invoke({
                            "task_id": task_id,
                            "status": "failed",
                            "error_message": error_msg
                        })
                        
                        # 更新 Asset 状态
                        asset_id = input_params.get("asset_id")
                        if asset_id:
                            set_asset_status.invoke({
                                "asset_id": asset_id,
                                "status": "failed",
                                "error_message": error_msg
                            })
                        
                        return
                    
                    else:
                        # 仍在处理中
                        progress = query_result.progress
                        if progress != last_progress:
                            last_progress = progress
                            logger.info(f"[POLL] [{task_id_short}] 轮询 #{poll_count}: 状态={status_str}, 进度={progress}, 已耗时 {elapsed}s")
                    
                except Exception as e:
                    logger.warning(f"[WARN]️ [{task_id_short}] 轮询 #{poll_count} 查询状态失败: {e}")
                
                time.sleep(poll_interval)
            
            # 超时
            elapsed = round(time.time() - start_time, 1)
            error_msg = f"恢复任务超时 ({elapsed}秒)"
            logger.error(f"[POLL] [{task_id_short}] {error_msg}")
            
            update_task_status.invoke({
                "task_id": task_id,
                "status": "failed",
                "error_message": error_msg
            })
            
        except Exception as e:
            logger.exception(f"[POLL] [{task_id_short}] 恢复任务异常: {e}")
            update_task_status.invoke({
                "task_id": task_id,
                "status": "failed",
                "error_message": str(e)
            })
        
        finally:
            with self._active_lock:
                self._active_tasks.pop(task_id, None)
            logger.info(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    
    def _poll_loop(self):
        """轮询循环，获取并分发任务"""
        logger.info("[QUEUE] 开始轮询任务队列...")
        
        while self._running:
            try:
                # 轮询所有任务类型
                for task_type in self.task_types:
                    self._poll_task_type(task_type)
                
            except Exception as e:
                logger.error(f"❌ 轮询任务失败: {e}")
            
            time.sleep(self.poll_interval)
    
    def _poll_task_type(self, task_type: str):
        """轮询单个任务类型"""
        try:
            # 使用 _raw 版本避免被 Phoenix 追踪（每2秒轮询一次会产生大量噪音）
            result = fetch_next_task_raw(task_type=task_type, limit=self.batch_size)
            
            if result.get("success") and result.get("tasks"):
                tasks = result["tasks"]
                logger.info(f"[DL] 获取到 {len(tasks)} 个 {task_type} 任务")
                
                for task in tasks:
                    if self._running and self._executor:
                        self._executor.submit(self._process_task, task)
        except Exception as e:
            logger.error(f"❌ 轮询 {task_type} 任务失败: {e}")
    
    def _process_task(self, task: Dict[str, Any]):
        """
        处理单个任务
        
        Args:
            task: 任务数据
        """
        task_id = task["id"]
        task_id_short = task_id[:8]
        task_type = task.get("task_type", "unknown")
        task_subtype = task.get("task_subtype", "")
        entity_type = task.get("entity_type", "")
        entity_id = task.get("entity_id", "")
        project_id = task.get("project_id", "")[:8] if task.get("project_id") else ""
        
        logger.info(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        logger.info(f"[QUEUE] 开始处理任务: {task_id_short}")
        logger.info(f"   ├─ 类型: {task_type}/{task_subtype}")
        logger.info(f"   ├─ 实体: {entity_type}#{entity_id}")
        logger.info(f"   └─ 项目: {project_id}...")
        
        try:
            # 记录活跃任务
            with self._active_lock:
                self._active_tasks[task_id] = {
                    "task_id": task_id,
                    "task_type": task_type,
                    "status": "running",
                    "started_at": datetime.utcnow().isoformat(),
                    **task
                }
            
            # 更新状态为运行中
            update_task_status.invoke({
                "task_id": task_id,
                "status": "running"
            })
            
            # 解析输入参数（提前解析以便更新资产状态）
            input_params = task.get("input_params", {})
            if isinstance(input_params, str):
                input_params = json.loads(input_params)
            
            # [LOG] 打印输入参数摘要
            logger.debug(f"[QUEUE] [{task_id_short}] 输入参数: {json.dumps(input_params, ensure_ascii=False)[:500]}")
            
            # ⭐ 更新资产状态为 generating（任务开始执行时）
            asset_id = input_params.get("asset_id")
            if asset_id:
                try:
                    set_asset_status.invoke({
                        "asset_id": asset_id,
                        "status": "generating"
                    })
                except Exception as e:
                    logger.warning(f"更新资产状态为 generating 失败: {e}")
            
            # 广播开始事件
            self._broadcast_event({
                "type": "task_started",
                "task_id": task_id,
                "task_type": task_type,
                "entity_type": task.get("entity_type"),
                "entity_id": task.get("entity_id"),
                "timestamp": datetime.utcnow().isoformat()
            })
            
            # 获取处理器
            handler = self.get_handler(task_type)
            if not handler:
                raise ValueError(f"未找到任务类型 {task_type} 的处理器")
            
            # 执行任务
            result = handler.execute(task, input_params)
            
            if result.get("success"):
                # 任务成功
                logger.info(f"[OK] [{task_id_short}] 任务处理成功 ({task_type}/{task_subtype})")
                
                # 回调处理
                handler.on_success(task, input_params, result)
                
                # 更新任务状态
                update_task_status.invoke({
                    "task_id": task_id,
                    "status": "completed",
                    "output_result": json.dumps(result, ensure_ascii=False)
                })
                
                # 广播成功事件
                self._broadcast_event({
                    "type": "task_completed",
                    "task_id": task_id,
                    "task_type": task_type,
                    "entity_type": task.get("entity_type"),
                    "entity_id": task.get("entity_id"),
                    "asset_id": input_params.get("asset_id"),
                    "result": result,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                # ⭐ 广播 asset:generated 事件到前端（前端监听此事件更新界面）
                entity_type = task.get("entity_type")
                entity_id = task.get("entity_id")
                asset_id = input_params.get("asset_id")
                if entity_type and entity_id:
                    broadcast_sync(
                        "asset:generated",
                        {
                            "entity_type": entity_type,
                            "entity_id": int(entity_id) if entity_id else None,
                            "asset_id": asset_id,
                            "asset_type": task_type,  # image 或 video
                            "image_url": result.get("urls", [None])[0] if result.get("urls") else None,
                            "image_path": result.get("files", [None])[0] if result.get("files") else None,
                            "view_type": input_params.get("view_type", "wide"),
                            "generation_mode": task.get("task_subtype", "txt2img"),
                        },
                        project_id=task.get("project_id")
                    )
            else:
                # 任务失败
                error = result.get("error", "未知错误")
                error_code = result.get("error_code", "")
                logger.error(f"❌ [{task_id_short}] 任务处理失败 ({task_type}/{task_subtype})")
                logger.error(f"   ├─ 错误码: {error_code or 'N/A'}")
                logger.error(f"   └─ 错误信息: {error}")
                
                # 回调处理
                handler.on_failure(task, input_params, error)
                
                # 更新任务状态
                update_task_status.invoke({
                    "task_id": task_id,
                    "status": "failed",
                    "error_message": error
                })
                
                # 更新 Asset 状态
                asset_id = input_params.get("asset_id")
                if asset_id:
                    set_asset_status.invoke({
                        "asset_id": asset_id,
                        "status": "failed",
                        "error_message": error
                    })
                
                # 广播失败事件
                self._broadcast_event({
                    "type": "task_failed",
                    "task_id": task_id,
                    "task_type": task_type,
                    "entity_type": task.get("entity_type"),
                    "entity_id": task.get("entity_id"),
                    "error": error,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                # ⭐ 广播 asset:failed 事件到前端
                entity_type = task.get("entity_type")
                entity_id = task.get("entity_id")
                if entity_type and entity_id:
                    broadcast_sync(
                        "asset:failed",
                        {
                            "entity_type": entity_type,
                            "entity_id": int(entity_id) if entity_id else None,
                            "asset_id": input_params.get("asset_id"),
                            "asset_type": task_type,  # image 或 video
                            "error": error,
                        },
                        project_id=task.get("project_id")
                    )
                
        except Exception as e:
            error_msg = str(e)
            logger.exception(f"❌ [{task_id_short}] 处理任务时发生异常: {error_msg}")
            
            try:
                update_task_status.invoke({
                    "task_id": task_id,
                    "status": "failed",
                    "error_message": error_msg
                })
                
                input_params = task.get("input_params", {})
                if isinstance(input_params, str):
                    input_params = json.loads(input_params)
                asset_id = input_params.get("asset_id")
                if asset_id:
                    set_asset_status.invoke({
                        "asset_id": asset_id,
                        "status": "failed",
                        "error_message": error_msg
                    })
                
                self._broadcast_event({
                    "type": "task_failed",
                    "task_id": task_id,
                    "task_type": task_type,
                    "error": error_msg,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                # ⭐ 广播 asset:failed 事件到前端（异常情况）
                entity_type = task.get("entity_type")
                entity_id = task.get("entity_id")
                if entity_type and entity_id:
                    broadcast_sync(
                        "asset:failed",
                        {
                            "entity_type": entity_type,
                            "entity_id": int(entity_id) if entity_id else None,
                            "asset_id": asset_id,
                            "asset_type": task_type,  # image 或 video
                            "error": error_msg,
                        },
                        project_id=task.get("project_id")
                    )
            except Exception:
                pass
        
        finally:
            # 移除活跃任务
            with self._active_lock:
                self._active_tasks.pop(task_id, None)
            logger.info(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    
    def subscribe(self, subscriber_id: str) -> queue.Queue:
        """订阅任务事件"""
        event_queue = queue.Queue()
        with self._subscriber_lock:
            self._subscribers[subscriber_id] = event_queue
        return event_queue
    
    def unsubscribe(self, subscriber_id: str):
        """取消订阅"""
        with self._subscriber_lock:
            self._subscribers.pop(subscriber_id, None)
    
    def _broadcast_event(self, event: Dict[str, Any]):
        """广播事件给所有订阅者"""
        # 通过 notification_service 广播
        try:
            event_type = event.pop("type", "unknown")
            broadcast_sync(event_type, event)
        except Exception as e:
            logger.warning(f"广播事件失败: {e}")
        
        # 本地订阅者
        with self._subscriber_lock:
            dead_subscribers = []
            for sub_id, event_queue in self._subscribers.items():
                try:
                    event_queue.put_nowait(event)
                except queue.Full:
                    dead_subscribers.append(sub_id)
            
            for sub_id in dead_subscribers:
                self._subscribers.pop(sub_id, None)


# ============================================================================
#                              全局实例管理
# ============================================================================

_worker_instance: Optional[MediaWorker] = None
_worker_lock = threading.Lock()


def get_media_worker() -> MediaWorker:
    """获取全局 Worker 实例"""
    global _worker_instance
    
    with _worker_lock:
        if _worker_instance is None:
            _worker_instance = MediaWorker()
        return _worker_instance


def start_media_worker(
    max_workers: int = 6,
    task_types: List[str] = None,
    auto_start: bool = True
) -> MediaWorker:
    """
    启动统一媒体 Worker
    
    Args:
        max_workers: 最大并发数
        task_types: 要处理的任务类型列表
        auto_start: 是否自动启动
    
    Returns:
        MediaWorker 实例
    """
    global _worker_instance
    
    with _worker_lock:
        if _worker_instance is None:
            _worker_instance = MediaWorker(
                max_workers=max_workers,
                task_types=task_types,
            )
        
        if auto_start and not _worker_instance.is_running():
            _worker_instance.start()
        
        return _worker_instance


def stop_media_worker(wait: bool = True):
    """停止统一媒体 Worker"""
    global _worker_instance
    
    with _worker_lock:
        if _worker_instance and _worker_instance.is_running():
            _worker_instance.stop(wait=wait)
            _worker_instance = None


# ============================================================================
#                              兼容性函数（逐步迁移用）
# ============================================================================

def start_image_worker_compat(max_workers: int = 6, auto_start: bool = True):
    """
    兼容旧的 start_image_worker 接口
    
    新代码应该使用 start_media_worker
    """
    return start_media_worker(
        max_workers=max_workers,
        task_types=["image"],  # 只处理图片任务，保持兼容
        auto_start=auto_start,
    )


def stop_image_worker_compat():
    """兼容旧的 stop_image_worker 接口"""
    stop_media_worker()
