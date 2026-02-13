# -*- coding: utf-8 -*-
"""
[IMG] 图片生成 Worker 服务

后台消费队列任务，调用图片工具生成图片，更新任务和素材状态。

特性：
- 支持并发处理多个任务
- 支持任务重试机制
- 支持优雅停止
- 提供 SSE 事件推送
- 自动下载素材到本地并记录路径
"""

import json
import time
import threading
import queue
import requests
from datetime import datetime
from typing import Optional, Dict, Any, Callable, List
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# 导入统一路径服务
from backend.services.path_service import path_service, get_asset_storage_path

# 导入图片生成工具
from agents.image_tools import (
    _generate_image_core,
    _generate_image_edit_core,
    _normalize_size,
)

# 导入数据库工具
from backend.db_tools.queue_tools import (
    fetch_next_task,
    update_task_status,
    get_task,
    recover_stale_tasks,
)
from backend.db_tools.asset_tools import set_asset_status
from backend.services.notification_service import broadcast_sync


def download_image_to_local(
    url: str,
    save_dir: Path,
    filename: str,
    timeout: int = 60,
    generate_thumbnail: bool = True
) -> Optional[str]:
    """
    下载图片到本地（保留原图，不做压缩）
    
    Args:
        url: 图片URL
        save_dir: 保存目录
        filename: 文件名（不含扩展名）
        timeout: 下载超时时间
        generate_thumbnail: 是否生成缩略图用于预览
    
    Returns:
        成功返回本地文件路径（原图路径），失败返回 None
    """
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        
        # 从URL或Content-Type推断文件扩展名
        content_type = response.headers.get("Content-Type", "")
        if "jpeg" in content_type or "jpg" in content_type:
            ext = "jpg"
        elif "png" in content_type:
            ext = "png"
        elif "webp" in content_type:
            ext = "webp"
        elif "gif" in content_type:
            ext = "gif"
        else:
            # 尝试从URL推断
            url_lower = url.lower()
            if ".jpg" in url_lower or ".jpeg" in url_lower:
                ext = "jpg"
            elif ".webp" in url_lower:
                ext = "webp"
            elif ".gif" in url_lower:
                ext = "gif"
            else:
                ext = "png"  # 默认png
        
        # 确保目录存在
        save_dir.mkdir(parents=True, exist_ok=True)
        
        file_path = save_dir / f"{filename}.{ext}"
        with open(file_path, "wb") as f:
            f.write(response.content)
        
        logger.info(f"[DL] 图片已下载（原图）: {file_path}")
        
        # 只生成缩略图用于前端预览，不压缩原图
        if generate_thumbnail:
            _generate_thumbnail(file_path)
        
        # 返回原图路径
        return str(file_path)
        
    except Exception as e:
        logger.error(f"❌ 下载图片失败: {url} - {e}")
        return None


def _generate_thumbnail(file_path: Path) -> Optional[str]:
    """
    只生成缩略图，不修改原图
    
    缩略图用于前端快速预览，原图保持不变。
    
    Args:
        file_path: 原图路径
    
    Returns:
        缩略图路径，失败返回 None
    """
    try:
        from PIL import Image
        
        # 打开原图
        with Image.open(file_path) as img:
            # 生成缩略图 (固定宽度 400px，保持比例)
            thumb_path = file_path.parent / f"{file_path.stem}_thumb.webp"
            
            w, h = img.size
            if w > 400:
                thumb_w = 400
                thumb_h = int(h * (400 / w))
                thumb_img = img.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
                thumb_img.save(thumb_path, "WEBP", quality=70)
            else:
                # 小图也转成 webp 缩略图
                img.save(thumb_path, "WEBP", quality=70)
            
            logger.debug(f"[IMG] 已生成缩略图: {thumb_path}")
            return str(thumb_path)
            
    except Exception as e:
        logger.error(f"❌ 生成缩略图失败: {e}")
        return None


def _optimize_image(file_path: Path) -> Optional[str]:
    """
    [已废弃] 优化图片：转换为 WebP 并生成缩略图
    
    注意：此函数已废弃，现在使用 _generate_thumbnail 只生成缩略图。
    保留此函数是为了向后兼容，但它现在只生成缩略图并返回原图路径。
    """
    _generate_thumbnail(file_path)
    # 返回原图路径，不再返回 webp 转换后的路径
    return str(file_path)


class ImageWorker:
    """
    图片生成 Worker
    
    负责消费队列中的图片生成任务，并调用图片工具执行生成。
    """
    
    def __init__(
        self,
        max_workers: int = 3,
        poll_interval: float = 2.0,
        batch_size: int = 3,
    ):
        """
        初始化 Worker
        
        Args:
            max_workers: 最大并发工作线程数
            poll_interval: 轮询间隔（秒）
            batch_size: 每次获取的任务数量
        """
        self.max_workers = max_workers
        self.poll_interval = poll_interval
        self.batch_size = batch_size
        
        self._running = False
        self._executor: Optional[ThreadPoolExecutor] = None
        self._poll_thread: Optional[threading.Thread] = None
        
        # SSE 事件订阅者
        self._subscribers: Dict[str, queue.Queue] = {}
        self._subscriber_lock = threading.Lock()
        
        # 活跃任务追踪
        self._active_tasks: Dict[str, Dict[str, Any]] = {}
        self._active_lock = threading.Lock()
    
    def start(self):
        """启动 Worker"""
        if self._running:
            logger.warning("Worker 已在运行中")
            return
        
        # 恢复之前被中断的任务
        self._recover_interrupted_tasks()
        
        self._running = True
        self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()
        
        logger.info(f"[START] ImageWorker 已启动 (并发数: {self.max_workers})")
    
    def _recover_interrupted_tasks(self):
        """恢复服务重启前被中断的任务"""
        try:
            result_str = recover_stale_tasks.invoke({
                "stale_minutes": 5,
                "task_type": "image"
            })
            result = json.loads(result_str)
            
            if result.get("success"):
                recovered_count = result.get("recovered_count", 0)
                if recovered_count > 0:
                    logger.info(f"[RECOVER] 已恢复 {recovered_count} 个中断的任务")
                else:
                    logger.info("[OK] 没有需要恢复的中断任务")
            else:
                logger.warning(f"[WARN]️ 任务恢复失败: {result.get('error')}")
        except Exception as e:
            logger.error(f"❌ 恢复中断任务时出错: {e}")
    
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
        
        logger.info("[STOP] ImageWorker 已停止")
    
    def is_running(self) -> bool:
        """是否正在运行"""
        return self._running
    
    def get_active_tasks(self) -> List[Dict[str, Any]]:
        """获取当前活跃任务"""
        with self._active_lock:
            return list(self._active_tasks.values())
    
    def subscribe(self, subscriber_id: str) -> queue.Queue:
        """
        订阅任务事件
        
        Args:
            subscriber_id: 订阅者 ID
        
        Returns:
            事件队列
        """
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
        with self._subscriber_lock:
            dead_subscribers = []
            for sub_id, event_queue in self._subscribers.items():
                try:
                    event_queue.put_nowait(event)
                except queue.Full:
                    dead_subscribers.append(sub_id)
            
            # 清理无法接收消息的订阅者
            for sub_id in dead_subscribers:
                self._subscribers.pop(sub_id, None)
    
    def _poll_loop(self):
        """轮询循环，获取并分发任务"""
        logger.info("[QUEUE] 开始轮询任务队列...")
        
        while self._running:
            try:
                # 获取待处理任务
                result_str = fetch_next_task.invoke({
                    "task_type": "image",
                    "limit": self.batch_size
                })
                result = json.loads(result_str)
                
                if result.get("success") and result.get("tasks"):
                    tasks = result["tasks"]
                    logger.info(f"[DL] 获取到 {len(tasks)} 个任务")
                    
                    for task in tasks:
                        if self._running and self._executor:
                            self._executor.submit(self._process_task, task)
                
            except Exception as e:
                logger.error(f"❌ 轮询任务失败: {e}")
            
            # 等待下次轮询
            time.sleep(self.poll_interval)
    
    def _process_task(self, task: Dict[str, Any]):
        """
        处理单个任务
        
        Args:
            task: 任务数据
        """
        task_id = task["id"]
        
        try:
            # 记录活跃任务
            with self._active_lock:
                self._active_tasks[task_id] = {
                    "task_id": task_id,
                    "status": "running",
                    "started_at": datetime.utcnow().isoformat(),
                    **task
                }
            
            # 更新状态为运行中
            update_task_status.invoke({
                "task_id": task_id,
                "status": "running"
            })
            
            # 广播开始事件
            self._broadcast_event({
                "type": "task_started",
                "task_id": task_id,
                "entity_type": task.get("entity_type"),
                "entity_id": task.get("entity_id"),
                "timestamp": datetime.utcnow().isoformat()
            })
            
            # 解析输入参数
            input_params = task.get("input_params", {})
            if isinstance(input_params, str):
                input_params = json.loads(input_params)
            
            # 执行图片生成
            result = self._execute_generation(task, input_params)
            
            if result.get("success"):
                # 成功 - 自动下载素材到本地
                asset_id = input_params.get("asset_id")
                project_id = task.get("project_id", "")
                entity_type = task.get("entity_type", "unknown")
                entity_id = task.get("entity_id", 0)
                
                # 下载素材到本地
                if asset_id and project_id:
                    local_files = self._download_assets_to_local(
                        result=result,
                        project_id=project_id,
                        owner_type=entity_type,
                        owner_id=entity_id,
                        asset_id=asset_id
                    )
                    if local_files:
                        result["files"] = local_files
                
                output_result = json.dumps(result, ensure_ascii=False)
                update_task_status.invoke({
                    "task_id": task_id,
                    "status": "completed",
                    "output_result": output_result
                })
                
                # 更新素材状态（如果有关联的 asset_id）
                if asset_id:
                    self._update_asset_completed(asset_id, result)
                
                # ⭐ 如果是场景角度图生成完成，更新 SceneCameraAngle 的 image_url 和 status
                camera_angle_id = input_params.get("camera_angle_id")
                logger.info(f"🔍 [DEBUG] 检查角度图更新条件: camera_angle_id={camera_angle_id}, entity_type={entity_type}")
                if camera_angle_id and entity_type == "scene":
                    image_url = result.get("urls", [None])[0]
                    logger.info(f"🔍 [DEBUG] 角度图条件满足: camera_angle_id={camera_angle_id}, image_url={image_url}")
                    if image_url:
                        logger.info(f"[TOOL] 开始更新角度图: camera_angle_id={camera_angle_id}")
                        self._update_camera_angle_image(
                            camera_angle_id, 
                            image_url, 
                            result.get("files"),
                            project_id=project_id,
                        )
                    else:
                        logger.warning(f"[WARN]️ 角度图 image_url 为空，跳过更新: camera_angle_id={camera_angle_id}")
                else:
                    logger.debug(f"🔍 [DEBUG] 角度图条件不满足: camera_angle_id={camera_angle_id}, entity_type={entity_type}")
                
                # ⭐ 如果是场景主图(wide/main)生成成功，自动触发多角度图片生成
                view_type = input_params.get("view_type", "wide")
                task_subtype = task.get("task_subtype", "txt2img")
                if entity_type == "scene" and view_type in ("wide", "main") and task_subtype == "txt2img":
                    self._auto_generate_scene_angles(
                        project_id=project_id,
                        scene_id=entity_id,
                        main_image_url=result.get("urls", [None])[0],
                        main_prompt=input_params.get("prompt", ""),
                        model=input_params.get("model", "seedream-4.5"),
                        size=input_params.get("size", "2K"),
                        aspect_ratio=input_params.get("aspect_ratio", "16:9"),
                    )
                
                # ⭐ 如果是公共角色图片生成完成，更新 public_characters 表
                if entity_type == "public_character":
                    self._update_public_character_image(
                        character_id=entity_id,
                        result=result,
                        input_params=input_params,
                        task_subtype=task_subtype,
                    )
                
                # 广播完成事件（内部订阅者）
                self._broadcast_event({
                    "type": "task_completed",
                    "task_id": task_id,
                    "entity_type": task.get("entity_type"),
                    "entity_id": task.get("entity_id"),
                    "result": result,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                # ⭐ 广播到前端 SSE（通过 notification_service）
                broadcast_sync(
                    "asset:generated",
                    {
                        "entity_type": entity_type,
                        "entity_id": entity_id,
                        "asset_id": asset_id,
                        "image_url": result.get("urls", [None])[0],
                        "image_path": result.get("files", [None])[0] if result.get("files") else None,
                        "view_type": input_params.get("view_type", "wide"),
                        "generation_mode": task.get("task_subtype", "txt2img"),
                        "is_redraw": input_params.get("is_redraw", False),
                    },
                    project_id=project_id
                )
                
                logger.info(f"[OK] 任务完成: {task_id[:8]}...")
            else:
                # 失败
                error_msg = result.get("error", "未知错误")
                update_task_status.invoke({
                    "task_id": task_id,
                    "status": "failed",
                    "error_message": error_msg
                })
                
                # 更新素材状态
                asset_id = input_params.get("asset_id")
                if asset_id:
                    set_asset_status.invoke({
                        "asset_id": asset_id,
                        "status": "failed",
                        "error_message": error_msg
                    })
                
                # ⭐ 如果是场景角度图失败，更新角度状态
                camera_angle_id = input_params.get("camera_angle_id")
                if camera_angle_id and entity_type == "scene":
                    self._update_camera_angle_failed(
                        camera_angle_id,
                        error_msg,
                        project_id=project_id,
                    )
                
                # ⭐ 如果是公共角色图片生成失败，发送通知
                if entity_type == "public_character":
                    self._notify_public_character_failed(
                        character_id=entity_id,
                        error_msg=error_msg,
                        input_params=input_params,
                    )
                
                # 广播失败事件（内部订阅者）
                self._broadcast_event({
                    "type": "task_failed",
                    "task_id": task_id,
                    "entity_type": task.get("entity_type"),
                    "entity_id": task.get("entity_id"),
                    "error": error_msg,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                # ⭐ 广播到前端 SSE（通过 notification_service）
                entity_id = task.get("entity_id")
                broadcast_sync(
                    "asset:failed",
                    {
                        "entity_type": task.get("entity_type"),
                        "entity_id": int(entity_id) if entity_id else None,
                        "asset_id": input_params.get("asset_id"),
                        "asset_type": "image",  # image_worker 专用于图片
                        "error": error_msg,
                    },
                    project_id=task.get("project_id")
                )
                
                logger.error(f"❌ 任务失败: {task_id[:8]}... - {error_msg}")
        
        except Exception as e:
            error_msg = str(e)
            logger.exception(f"❌ 任务处理异常: {task_id}")
            
            try:
                update_task_status.invoke({
                    "task_id": task_id,
                    "status": "failed",
                    "error_message": error_msg
                })
            except Exception:
                pass
            
            self._broadcast_event({
                "type": "task_failed",
                "task_id": task_id,
                "error": error_msg,
                "timestamp": datetime.utcnow().isoformat()
            })
            
            # ⭐ 广播到前端 SSE（通过 notification_service）
            try:
                entity_id = task.get("entity_id")
                broadcast_sync(
                    "asset:failed",
                    {
                        "entity_type": task.get("entity_type"),
                        "entity_id": int(entity_id) if entity_id else None,
                        "asset_id": input_params.get("asset_id") if isinstance(input_params, dict) else None,
                        "asset_type": "image",  # image_worker 专用于图片
                        "error": error_msg,
                    },
                    project_id=task.get("project_id")
                )
            except Exception:
                pass  # 忽略广播失败
        
        finally:
            # 移除活跃任务
            with self._active_lock:
                self._active_tasks.pop(task_id, None)
    
    def _execute_generation(
        self,
        task: Dict[str, Any],
        input_params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        执行图片生成
        
        Args:
            task: 任务数据
            input_params: 输入参数
        
        Returns:
            生成结果
        """
        task_subtype = task.get("task_subtype", "txt2img")
        
        # 提取通用参数
        prompt = input_params.get("prompt", "")
        model = input_params.get("model", "seedream-4.5")
        image_size = _normalize_size(input_params.get("size", "2K"))
        aspect_ratio = input_params.get("aspect_ratio", "1:1")
        save_path = input_params.get("save_path")
        filename_prefix = input_params.get("filename_prefix", "generated")
        
        # 获取参考图 URL 列表（用于分镜生成时融合角色、道具、场景角度图片）
        reference_image_urls = input_params.get("reference_image_urls", [])
        
        if task_subtype == "img2img":
            # 图生图
            # 兼容多种参数名: input_images (列表) / image_urls (列表) / input_image (单个)
            image_urls = input_params.get("input_images", [])
            if not image_urls:
                image_urls = input_params.get("image_urls", [])
            if not image_urls:
                input_image = input_params.get("input_image", "")
                if input_image:
                    image_urls = [input_image]
            
            if isinstance(image_urls, str):
                image_urls = [image_urls]
            
            # 获取 strength 参数（如果图片工具支持的话）
            strength = input_params.get("strength", 0.6)
            
            return _generate_image_edit_core(
                prompt=prompt,
                image_urls=image_urls,
                image_size=image_size,
                aspect_ratio=aspect_ratio if aspect_ratio != "match_input_image" else None,
                model=model,
                save_to_path=save_path,
                filename_prefix=filename_prefix,
            )
        elif reference_image_urls:
            # 文生图 + 参考图模式（用于分镜图片生成）
            # 使用图生图模式，将参考图作为风格/内容引导
            logger.info(f"🎨 使用参考图模式生成图片，参考图数量: {len(reference_image_urls)}")
            return _generate_image_edit_core(
                prompt=prompt,
                image_urls=reference_image_urls,
                image_size=image_size,
                aspect_ratio=aspect_ratio if aspect_ratio else None,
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
    
    def _download_assets_to_local(
        self,
        result: Dict[str, Any],
        project_id: str,
        owner_type: str,
        owner_id: int,
        asset_id: str
    ) -> List[str]:
        """
        将生成的素材下载到本地
        
        Args:
            result: 生成结果，包含 urls 列表
            project_id: 项目ID
            owner_type: 实体类型
            owner_id: 实体ID
            asset_id: 素材ID
        
        Returns:
            本地文件路径列表
        """
        urls = result.get("urls", [])
        if not urls:
            return []
        
        # 获取保存目录
        save_dir = get_asset_storage_path(
            project_id=project_id,
            owner_type=owner_type,
            owner_id=owner_id,
            asset_id=asset_id
        )
        
        local_files = []
        for idx, url in enumerate(urls):
            # 使用 asset_id 的前8位 + 序号作为文件名
            filename = f"{asset_id[:8]}_{idx}" if len(urls) > 1 else asset_id[:8]
            
            local_path = download_image_to_local(
                url=url,
                save_dir=save_dir,
                filename=filename
            )
            
            if local_path:
                local_files.append(local_path)
            else:
                logger.warning(f"[WARN]️ 下载素材失败: {url}")
        
        return local_files
    
    def _update_asset_completed(self, asset_id: str, result: Dict[str, Any]):
        """更新素材为完成状态（保存原图路径）"""
        try:
            urls = result.get("urls", [])
            files = result.get("files", [])
            
            # 获取原图文件格式
            file_format = "png"
            if files:
                file_path_str = files[0]
                if file_path_str.endswith(".jpg") or file_path_str.endswith(".jpeg"):
                    file_format = "jpg"
                elif file_path_str.endswith(".webp"):
                    file_format = "webp"
                elif file_path_str.endswith(".gif"):
                    file_format = "gif"
                elif file_path_str.endswith(".png"):
                    file_format = "png"
            
            # 使用原图路径
            file_path = files[0] if files else ""
            thumb_path = ""
            
            if file_path:
                p = Path(file_path)
                # 检查缩略图（缩略图用于前端快速预览）
                check_thumb = p.parent / f"{p.stem}_thumb.webp"
                if check_thumb.exists():
                    thumb_path = str(check_thumb)

            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "completed",
                "file_url": urls[0] if urls else "",
                "file_path": file_path,  # 使用原图路径
                "file_format": file_format,  # 使用原图格式
                "thumbnail_path": thumb_path,  # 缩略图用于预览
            })
            
            if files:
                logger.info(f"[OK] 素材已保存到本地（原图）: {files[0]}")
        except Exception as e:
            logger.error(f"更新素材状态失败: {e}")
    
    def _update_camera_angle_image(
        self,
        camera_angle_id: int,
        image_url: str,
        files: Optional[List[str]] = None,
        project_id: str = "",
    ):
        """
        更新场景角度图的 image_url 和 status
        
        Args:
            camera_angle_id: SceneCameraAngle 的 ID
            image_url: 生成的图片 URL
            files: 本地文件路径列表
            project_id: 项目 ID（用于发送 SSE）
        """
        try:
            from backend.db_tools.base_tools import get_db_session
            from backend.models.project_db import SceneCameraAngle
            
            session = get_db_session()
            try:
                angle = session.query(SceneCameraAngle).filter(
                    SceneCameraAngle.id == camera_angle_id
                ).first()
                
                if angle:
                    # 优先使用本地文件路径（如果有）
                    final_url = files[0] if files and len(files) > 0 else image_url
                    angle.image_url = final_url
                    angle.status = 'completed'  # ⭐ 更新状态为已完成
                    session.commit()
                    logger.info(f"[PHOTO] 更新角度图 {angle.angle_name} 的 image_url，状态: completed")
                    
                    # ⭐ 发送 SSE 通知前端角度图生成完成
                    # 如果是本地路径，转换为静态 URL
                    sse_image_url = final_url
                    if final_url and not final_url.startswith(('http://', 'https://')):
                        sse_image_url = path_service.path_to_static_url(final_url)
                    
                    broadcast_sync(
                        "scene:angle_completed",
                        {
                            "scene_id": angle.scene_id,
                            "angle_id": angle.id,
                            "angle_index": angle.angle_index,
                            "angle_name": angle.angle_name,
                            "image_url": sse_image_url,
                        },
                        project_id=project_id
                    )
                else:
                    logger.warning(f"[WARN]️ 未找到 camera_angle_id={camera_angle_id}")
            finally:
                session.close()
        except Exception as e:
            logger.error(f"更新角度图 image_url 失败: {e}")
    
    def _update_camera_angle_failed(
        self,
        camera_angle_id: int,
        error_msg: str,
        project_id: str = "",
    ):
        """
        更新场景角度图的状态为失败
        
        Args:
            camera_angle_id: SceneCameraAngle 的 ID
            error_msg: 错误信息
            project_id: 项目 ID（用于发送 SSE）
        """
        try:
            from backend.db_tools.base_tools import get_db_session
            from backend.models.project_db import SceneCameraAngle
            
            session = get_db_session()
            try:
                angle = session.query(SceneCameraAngle).filter(
                    SceneCameraAngle.id == camera_angle_id
                ).first()
                
                if angle:
                    angle.status = 'failed'
                    session.commit()
                    logger.warning(f"❌ 角度图 {angle.angle_name} 生成失败: {error_msg}")
                    
                    # ⭐ 发送 SSE 通知前端角度图生成失败
                    broadcast_sync(
                        "scene:angle_failed",
                        {
                            "scene_id": angle.scene_id,
                            "angle_id": angle.id,
                            "angle_index": angle.angle_index,
                            "angle_name": angle.angle_name,
                            "error": error_msg,
                        },
                        project_id=project_id
                    )
                else:
                    logger.warning(f"[WARN]️ 未找到 camera_angle_id={camera_angle_id}")
            finally:
                session.close()
        except Exception as e:
            logger.error(f"更新角度图状态失败: {e}")
    
    def _auto_generate_scene_angles(
        self,
        project_id: str,
        scene_id: int,
        main_image_url: str,
        main_prompt: str,
        model: str = "seedream-4.5",
        size: str = "2K",
        aspect_ratio: str = "16:9",
        strength: float = 0.5,
    ):
        """
        自动生成场景多角度图片
        
        在场景主图生成完成后调用，读取 scene_camera_angles 表中该场景的角度数据，
        使用每个角度的 prompt 和主图作为参考来生成多角度图片。
        """
        if not main_image_url:
            logger.warning("[WARN]️ 无法自动生成多角度图片: 主图 URL 为空")
            return
        
        try:
            from backend.db_tools.queue_tools import create_task
            from backend.db_tools.asset_tools import create_asset
            from backend.db_tools.base_tools import set_project_context, get_db_session
            from backend.models.project_db import SceneCameraAngle
            
            # 设置项目上下文
            if project_id:
                set_project_context(project_id)
            
            # 从数据库读取该场景的所有角度数据
            session = get_db_session()
            try:
                camera_angles = session.query(SceneCameraAngle).filter(
                    SceneCameraAngle.scene_id == scene_id
                ).order_by(SceneCameraAngle.angle_index).all()
                
                if not camera_angles:
                    logger.info(f"📭 场景 {scene_id} 没有多角度数据，跳过自动生成")
                    return
                
                created_count = 0
                for angle in camera_angles:
                    # 如果角度已有图片，跳过
                    if angle.image_url:
                        logger.info(f"⏭️ 角度 {angle.angle_name} 已有图片，跳过")
                        continue
                    
                    # 如果没有提示词，跳过
                    if not angle.prompt:
                        logger.warning(f"[WARN]️ 角度 {angle.angle_name} 没有提示词，跳过")
                        continue
                    
                    try:
                        # 使用角度自己的提示词
                        angle_prompt = angle.prompt
                        
                        # 创建 Asset 记录
                        view_type = f"angle_{angle.angle_index}"
                        asset_result_str = create_asset.invoke({
                            "owner_type": "scene",
                            "owner_id": scene_id,
                            "asset_type": "image",
                            "asset_category": "background",
                            "view_type": view_type,
                            "prompt_used": angle_prompt,
                            "generation_mode": "img2img",
                            "model_id": model,
                        })
                        asset_result = json.loads(asset_result_str)
                        
                        if not asset_result.get("success"):
                            continue
                        
                        asset_id = asset_result["asset_id"]
                        
                        # 创建 img2img 任务，保存 camera_angle_id 用于后续更新
                        input_params = {
                            "prompt": angle_prompt,
                            "model": model,
                            "size": size,
                            "aspect_ratio": aspect_ratio,
                            "view_type": view_type,
                            "task_subtype": "img2img",
                            "input_image": main_image_url,
                            "strength": strength,
                            "asset_id": asset_id,
                            "camera_angle_id": angle.id,  # 用于完成后更新
                        }
                        
                        task_result_str = create_task.invoke({
                            "task_type": "image",
                            "task_subtype": "img2img",
                            "priority": 6,  # 稍低优先级
                            "project_id": project_id,
                            "entity_type": "scene",
                            "entity_id": scene_id,
                            "input_params": json.dumps(input_params, ensure_ascii=False),
                        })
                        task_result = json.loads(task_result_str)
                        
                        if task_result.get("success"):
                            created_count += 1
                            logger.info(f"[PHOTO] 创建角度图任务: {angle.angle_name}")
                            
                            # ⭐ 更新角度状态为 generating
                            angle.status = 'generating'
                            session.commit()
                            
                            # ⭐ 发送 SSE 通知前端角度图开始生成
                            broadcast_sync(
                                "scene:angle_generating",
                                {
                                    "scene_id": scene_id,
                                    "angle_id": angle.id,
                                    "angle_index": angle.angle_index,
                                    "angle_name": angle.angle_name,
                                },
                                project_id=project_id
                            )
                            
                    except Exception as e:
                        logger.error(f"创建 {angle.angle_name} 任务失败: {e}")
                        continue
                
                if created_count > 0:
                    logger.info(f"🎬 自动创建了 {created_count} 个多角度图片生成任务 (场景 {scene_id})")
                    
            finally:
                session.close()
            
        except Exception as e:
            logger.error(f"自动生成多角度图片失败: {e}")
    
    def _update_public_character_image(
        self,
        character_id: int,
        result: Dict[str, Any],
        input_params: Dict[str, Any],
        task_subtype: str = "txt2img",
    ):
        """
        更新公共角色的图片（任务成功后的回调）
        
        Args:
            character_id: 公共角色 ID
            result: 生成结果，包含 urls 和 files
            input_params: 输入参数
            task_subtype: 任务子类型 txt2img / img2img
        """
        from backend.db_tools.base_tools import get_db_session
        from backend.models.public_library_db import PublicCharacter
        from backend.services.message_registry import SSEEvents
        from pathlib import Path
        
        try:
            image_url = result.get("urls", [None])[0]
            if not image_url:
                logger.warning(f"[WARN]️ 公共角色 {character_id} 生成结果没有图片 URL")
                return
            
            # 下载图片到本地
            save_path = input_params.get("save_path", "")
            filename_prefix = input_params.get("filename_prefix", "preview")
            
            if save_path:
                storage_path = Path(save_path)
                filename = f"{filename_prefix}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
                
                local_path = download_image_to_local(
                    url=image_url,
                    save_dir=storage_path,
                    filename=filename,
                    generate_thumbnail=True,
                )
            else:
                local_path = None
            
            # 更新数据库
            session = get_db_session()
            try:
                character = session.query(PublicCharacter).filter(
                    PublicCharacter.id == character_id
                ).first()
                
                if not character:
                    logger.warning(f"[WARN]️ 公共角色 {character_id} 不存在")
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
                    "id": f"{id_prefix}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{character_id}",
                    "file_path": absolute_path,
                    "thumbnail_path": thumbnail_path,
                    "prompt_used": input_params.get("prompt", "")[:200],
                    "model": input_params.get("model", "seedream-4.5"),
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
                
                # 发送完成通知
                broadcast_sync(
                    SSEEvents.PUBLIC_CHARACTER_IMAGE_COMPLETED,
                    {
                        "id": character_id,
                        "image_path": absolute_path,
                        "image_id": new_image["id"],
                        "total_images": len(current_images),
                        "message": f"「{character_name}」的预览图已生成",
                    }
                )
                
                logger.info(f"[OK] 公共角色 {character_name} ({character_id}) 图片更新成功")
                
            finally:
                session.close()
                
        except Exception as e:
            logger.error(f"❌ 更新公共角色图片失败: {e}")
    
    def _notify_public_character_failed(
        self,
        character_id: int,
        error_msg: str,
        input_params: Dict[str, Any],
    ):
        """
        通知公共角色图片生成失败
        
        Args:
            character_id: 公共角色 ID
            error_msg: 错误信息
            input_params: 输入参数
        """
        from backend.services.message_registry import SSEEvents
        
        try:
            character_name = input_params.get("character_name", f"角色 {character_id}")
            
            broadcast_sync(
                SSEEvents.PUBLIC_CHARACTER_IMAGE_FAILED,
                {
                    "id": character_id,
                    "error": error_msg,
                    "message": f"「{character_name}」预览图生成失败: {error_msg}",
                }
            )
            
            logger.warning(f"[WARN]️ 公共角色 {character_name} ({character_id}) 图片生成失败: {error_msg}")
            
        except Exception as e:
            logger.error(f"发送公共角色失败通知失败: {e}")


# 全局 Worker 实例
_worker_instance: Optional[ImageWorker] = None
_worker_lock = threading.Lock()


def get_image_worker() -> ImageWorker:
    """获取全局 Worker 实例"""
    global _worker_instance
    
    with _worker_lock:
        if _worker_instance is None:
            _worker_instance = ImageWorker()
        return _worker_instance


def start_image_worker(
    max_workers: int = 3,
    auto_start: bool = True
) -> ImageWorker:
    """
    启动图片生成 Worker
    
    Args:
        max_workers: 最大并发数
        auto_start: 是否自动启动
    
    Returns:
        Worker 实例
    """
    global _worker_instance
    
    with _worker_lock:
        if _worker_instance is None:
            _worker_instance = ImageWorker(max_workers=max_workers)
        
        if auto_start and not _worker_instance.is_running():
            _worker_instance.start()
        
        return _worker_instance


def stop_image_worker():
    """停止图片生成 Worker"""
    global _worker_instance
    
    with _worker_lock:
        if _worker_instance is not None:
            _worker_instance.stop()


# ============================================================================
#                              直接执行函数 (不走队列)
# ============================================================================

def generate_image_sync(
    prompt: str,
    model: str = "seedream-4.5",
    size: str = "2K",
    aspect_ratio: str = "1:1",
    save_path: Optional[str] = None,
    filename_prefix: str = "generated",
    reference_image_urls: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    同步生成图片（不走队列，直接执行）
    
    Args:
        prompt: 提示词
        model: 模型
        size: 尺寸
        aspect_ratio: 宽高比
        save_path: 保存路径
        filename_prefix: 文件名前缀
        reference_image_urls: 参考图 URL 列表（用于分镜生成时融合角色、道具图片）
    
    Returns:
        生成结果
    """
    # 如果有参考图，使用图生图模式
    if reference_image_urls:
        return _generate_image_edit_core(
            prompt=prompt,
            image_urls=reference_image_urls,
            image_size=_normalize_size(size),
            aspect_ratio=aspect_ratio if aspect_ratio else None,
            model=model,
            save_to_path=save_path,
            filename_prefix=filename_prefix,
        )
    
    # 否则使用文生图模式
    return _generate_image_core(
        prompt=prompt,
        image_size=_normalize_size(size),
        aspect_ratio=aspect_ratio if aspect_ratio else None,
        model=model,
        save_to_path=save_path,
        filename_prefix=filename_prefix,
    )

