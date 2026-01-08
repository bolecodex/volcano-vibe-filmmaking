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

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent.parent

# 导入数据库工具
from backend.db_tools.queue_tools import (
    fetch_next_task,
    update_task_status,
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
    
    复用现有的图片生成逻辑
    """
    
    @property
    def task_type(self) -> TaskType:
        return TaskType.IMAGE
    
    def execute(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行图片生成"""
        from agents.image_tools import (
            _generate_image_core,
            _generate_image_edit_core,
            _normalize_size,
        )
        
        task_subtype = task.get("task_subtype", "txt2img")
        
        # 提取通用参数
        prompt = input_params.get("prompt", "")
        model = input_params.get("model", "seedream-4.5")
        image_size = _normalize_size(input_params.get("size", "2K"))
        aspect_ratio = input_params.get("aspect_ratio", "1:1")
        save_path = input_params.get("save_path")
        filename_prefix = input_params.get("filename_prefix", "generated")
        
        if task_subtype == "img2img":
            # 图生图
            image_urls = input_params.get("image_urls", [])
            if not image_urls:
                input_image = input_params.get("input_image", "")
                if input_image:
                    image_urls = [input_image]
            
            if isinstance(image_urls, str):
                image_urls = [image_urls]
            
            return _generate_image_edit_core(
                prompt=prompt,
                image_urls=image_urls,
                image_size=image_size,
                aspect_ratio=aspect_ratio if aspect_ratio != "match_input_image" else None,
                model=model,
                save_to_path=save_path,
                filename_prefix=filename_prefix,
            )
        else:
            # 文生图 (默认)
            return _generate_image_core(
                prompt=prompt,
                image_size=image_size,
                aspect_ratio=aspect_ratio if aspect_ratio else None,
                model=model,
                save_to_path=save_path,
                filename_prefix=filename_prefix,
            )
    
    def on_success(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any],
        result: Dict[str, Any]
    ):
        """图片生成成功后的处理"""
        from backend.services.image_worker import (
            get_asset_storage_path,
            download_image_to_local,
        )
        
        asset_id = input_params.get("asset_id")
        project_id = task.get("project_id", "")
        entity_type = task.get("entity_type", "")
        entity_id = task.get("entity_id", 0)
        
        if not asset_id or not project_id:
            return
        
        # 下载到本地
        urls = result.get("urls", [])
        if urls and entity_type and entity_id:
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
                result["files"] = local_files
        
        # 更新 Asset 状态
        self._update_asset_completed(asset_id, result)
    
    def _update_asset_completed(self, asset_id: str, result: Dict[str, Any]):
        """更新素材为完成状态"""
        try:
            urls = result.get("urls", [])
            files = result.get("files", [])
            
            file_format = "png"
            if files:
                file_path_str = files[0]
                if file_path_str.endswith((".jpg", ".jpeg")):
                    file_format = "jpg"
                elif file_path_str.endswith(".webp"):
                    file_format = "webp"
            
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "completed",
                "file_url": urls[0] if urls else "",
                "file_path": files[0] if files else "",
                "file_format": file_format,
            })
        except Exception as e:
            logger.error(f"更新素材状态失败: {e}")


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
        
        registry = get_registry()
        model = input_params.get("model", "")
        
        # 查找 Provider
        provider, model_config = registry.find_model(model)
        if not provider:
            return {
                "success": False,
                "error": f"未找到视频模型: {model}"
            }
        
        # 获取超时配置
        timeout = input_params.get("timeout", self.DEFAULT_TIMEOUT)
        poll_interval = input_params.get("poll_interval", self.DEFAULT_POLL_INTERVAL)
        
        # 构建请求
        task_subtype = task.get("task_subtype", "txt2vid")
        mode = GenerationMode.TEXT_TO_VIDEO if task_subtype == "txt2vid" else GenerationMode.IMAGE_TO_VIDEO
        
        # 合并 extra_params
        extra_params = input_params.get("extra_params", {})
        if isinstance(extra_params, str):
            try:
                extra_params = json.loads(extra_params)
            except:
                extra_params = {}
        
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
        
        # 根据 API 类型选择处理方式
        if provider.api_type == ApiType.ASYNC:
            # 异步 API：使用带进度回调的轮询
            return self._execute_async(
                task=task,
                provider=provider,
                request=request,
                timeout=timeout,
                poll_interval=poll_interval,
            )
        else:
            # 同步 API：直接调用
            return self._execute_sync(provider, request)
    
    def _execute_sync(
        self,
        provider,
        request,
    ) -> Dict[str, Any]:
        """同步执行"""
        result = provider.generate(
            request=request,
            wait_for_result=True,
            timeout=600,
        )
        
        if result.success:
            return {
                "success": True,
                "urls": [asset.url for asset in result.assets if asset.url],
                "request_id": result.request_id,
                "elapsed_seconds": result.elapsed_seconds,
            }
        else:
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
        
        # 1. 提交任务
        submit_result = provider._do_async_submit(request)
        
        if not submit_result.success:
            return {
                "success": False,
                "error": submit_result.error_message or "提交任务失败",
                "error_code": submit_result.error_code,
            }
        
        request_id = submit_result.request_id
        logger.info(f"🎬 视频任务已提交: {request_id[:16] if request_id else 'N/A'}...")
        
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
        
        while time.time() - start_time < timeout:
            try:
                query_result = provider._do_async_query(request_id)
                
                # 检查状态
                if query_result.status in (TaskStatus.COMPLETED, TaskStatus.GENERATED):
                    # 成功完成
                    elapsed = round(time.time() - start_time, 1)
                    logger.info(f"✅ 视频生成完成: {request_id[:16]}... (耗时 {elapsed}s)")
                    
                    return {
                        "success": True,
                        "urls": [asset.url for asset in query_result.assets if asset.url],
                        "request_id": request_id,
                        "elapsed_seconds": elapsed,
                    }
                
                elif query_result.status == TaskStatus.FAILED:
                    # 失败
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
                        elapsed = round(time.time() - start_time, 1)
                        broadcast_sync("video_progress", {
                            "task_id": task_id,
                            "request_id": request_id,
                            "progress": progress,
                            "elapsed_seconds": elapsed,
                            "status": query_result.status.value if hasattr(query_result.status, 'value') else str(query_result.status),
                            "timestamp": datetime.utcnow().isoformat(),
                        })
                
            except Exception as e:
                logger.warning(f"⚠️ 查询视频状态失败: {e}")
            
            # 等待下次轮询
            time.sleep(poll_interval)
        
        # 超时
        elapsed = round(time.time() - start_time, 1)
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
            from backend.db_tools.download_tools import create_download
            
            create_download.invoke({
                "asset_id": asset_id,
                "url": url,
                "media_type": "video",
                "project_id": task.get("project_id", ""),
                "entity_type": task.get("entity_type", ""),
                "entity_id": task.get("entity_id", 0),
            })
            logger.info(f"📥 已创建视频下载任务: {asset_id[:8]}")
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
        max_workers: int = 3,
        poll_interval: float = 2.0,
        batch_size: int = 3,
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
        logger.info(f"📝 注册任务处理器: {handler.handler_name}")
    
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
        logger.info(f"🚀 MediaWorker 已启动 (并发数: {self.max_workers}, 任务类型: [{types_str}])")
    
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
        
        logger.info("🛑 MediaWorker 已停止")
    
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
        """恢复服务重启前被中断的任务"""
        for task_type in self.task_types:
            try:
                result_str = recover_stale_tasks.invoke({
                    "stale_minutes": 5,
                    "task_type": task_type
                })
                result = json.loads(result_str)
                
                if result.get("success"):
                    recovered_count = result.get("recovered_count", 0)
                    if recovered_count > 0:
                        logger.info(f"♻️ 已恢复 {recovered_count} 个中断的 {task_type} 任务")
            except Exception as e:
                logger.error(f"❌ 恢复 {task_type} 中断任务时出错: {e}")
    
    def _poll_loop(self):
        """轮询循环，获取并分发任务"""
        logger.info("📋 开始轮询任务队列...")
        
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
            result_str = fetch_next_task.invoke({
                "task_type": task_type,
                "limit": self.batch_size
            })
            result = json.loads(result_str)
            
            if result.get("success") and result.get("tasks"):
                tasks = result["tasks"]
                logger.info(f"📥 获取到 {len(tasks)} 个 {task_type} 任务")
                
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
        task_type = task.get("task_type", "unknown")
        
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
                logger.info(f"✅ 任务完成: {task_id[:8]} ({task_type})")
                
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
                            "entity_id": entity_id,
                            "asset_id": asset_id,
                            "image_url": result.get("urls", [None])[0] if result.get("urls") else None,
                            "image_path": result.get("files", [None])[0] if result.get("files") else None,
                            "view_type": input_params.get("view_type", "main"),
                            "generation_mode": task.get("task_subtype", "txt2img"),
                        },
                        project_id=task.get("project_id")
                    )
            else:
                # 任务失败
                error = result.get("error", "未知错误")
                logger.error(f"❌ 任务失败: {task_id[:8]} - {error}")
                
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
                            "entity_id": entity_id,
                            "asset_id": input_params.get("asset_id"),
                            "error": error,
                        },
                        project_id=task.get("project_id")
                    )
                
        except Exception as e:
            error_msg = str(e)
            logger.exception(f"❌ 处理任务异常: {task_id}")
            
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
            except Exception:
                pass
        
        finally:
            # 移除活跃任务
            with self._active_lock:
                self._active_tasks.pop(task_id, None)
    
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
    max_workers: int = 3,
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


def stop_media_worker():
    """停止统一媒体 Worker"""
    global _worker_instance
    
    with _worker_lock:
        if _worker_instance and _worker_instance.is_running():
            _worker_instance.stop()
            _worker_instance = None


# ============================================================================
#                              兼容性函数（逐步迁移用）
# ============================================================================

def start_image_worker_compat(max_workers: int = 3, auto_start: bool = True):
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
