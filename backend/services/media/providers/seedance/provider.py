# -*- coding: utf-8 -*-
"""
Seedance 视频生成供应商实现 (via FAL.ai)

特点：
- 异步队列 API：提交后返回 request_id，需要轮询
- 支持 text_to_video 和 image_to_video
"""

import os
import json
import uuid
import base64
import logging
import requests
from pathlib import Path
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse

from ...base_provider import BaseProvider
from ...models import (
    MediaGenerationRequest, MediaGenerationResult,
    GeneratedAsset, TaskStatus, ApiType, MediaType
)
from .config import SEEDANCE_CONFIG
from core.config.api_config import get_api_key

logger = logging.getLogger(__name__)


class SeedanceProvider(BaseProvider):
    """
    Seedance 视频生成供应商 (via FAL.ai)
    
    特点：
    - 异步队列 API：提交后返回 request_id，需要轮询
    - 支持 text_to_video 和 image_to_video
    """
    
    # API 配置
    FAL_QUEUE_URL = SEEDANCE_CONFIG["fal_queue_url"]
    API_KEY_ENV = SEEDANCE_CONFIG["api_key_env"]
    BYTEDANCE_REQUESTS_BASE = SEEDANCE_CONFIG["bytedance_requests_base"]
    
    # 项目根目录（用于解析本地静态文件路径）
    PROJECT_ROOT = Path(__file__).parent.parent.parent.parent.parent
    
    def _is_absolute_path(self, path: str) -> bool:
        """
        检测是否为绝对文件路径（支持多系统）
        
        支持：
        - Unix/Linux/macOS: /Users/xxx/...
        - Windows: C:\\Users\\xxx\\... 或 C:/Users/xxx/...
        - UNC 路径: \\\\server\\share\\...
        """
        if not path:
            return False
        # 排除 URL（包含 ://）
        if "://" in path:
            return False
        # 使用 Path.is_absolute() 进行跨平台判断
        return Path(path).is_absolute()
    
    def _is_local_url(self, url: str) -> bool:
        """检测是否为本地服务器 URL"""
        if not url:
            return False
        parsed = urlparse(url)
        return parsed.hostname in ("127.0.0.1", "localhost") or parsed.netloc.startswith("127.0.0.1:")
    
    def _local_url_to_file_path(self, url: str) -> Optional[Path]:
        """
        将本地 URL 转换为文件系统路径
        
        映射规则：
        - /static/output/... -> {PROJECT_ROOT}/output/...
        - /static/data/... -> {PROJECT_ROOT}/data/...
        """
        parsed = urlparse(url)
        path = parsed.path
        
        if path.startswith("/static/output/"):
            relative = path[len("/static/output/"):]
            return self.PROJECT_ROOT / "output" / relative
        elif path.startswith("/static/data/"):
            relative = path[len("/static/data/"):]
            return self.PROJECT_ROOT / "data" / relative
        
        return None
    
    def _file_to_data_url(self, file_path: Path) -> Optional[str]:
        """
        将文件转换为 base64 data URL
        
        Returns:
            成功返回 data URL，失败返回 None
        """
        if not file_path.exists():
            logger.warning(f"文件不存在: {file_path}")
            return None
        
        # 根据文件扩展名确定 MIME 类型
        suffix = file_path.suffix.lower()
        mime_types = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".webp": "image/webp",
        }
        mime_type = mime_types.get(suffix, "image/png")
        
        try:
            with open(file_path, "rb") as f:
                image_data = f.read()
            base64_data = base64.b64encode(image_data).decode("utf-8")
            data_url = f"data:{mime_type};base64,{base64_data}"
            logger.info(f"🖼️ 本地图片已转换为 base64: {file_path.name} ({len(image_data)} bytes)")
            return data_url
        except Exception as e:
            logger.error(f"读取本地图片失败: {file_path}, 错误: {e}")
            return None
    
    def _convert_to_data_url(self, url_or_path: str) -> str:
        """
        将图片 URL 或路径转换为可用的 URL
        
        支持三种输入：
        1. 绝对文件路径 (如 /Users/.../xxx.png) -> 转换为 base64 data URL
        2. 本地服务器 URL (如 http://127.0.0.1:8765/static/...) -> 转换为 base64 data URL
        3. 远程 URL (如 https://...) -> 直接返回
        """
        if not url_or_path:
            return url_or_path
        
        # 情况1: 绝对文件路径
        if self._is_absolute_path(url_or_path):
            file_path = Path(url_or_path)
            data_url = self._file_to_data_url(file_path)
            if data_url:
                return data_url
            logger.warning(f"无法读取绝对路径文件: {url_or_path}，返回原值")
            return url_or_path
        
        # 情况2: 本地服务器 URL
        if self._is_local_url(url_or_path):
            file_path = self._local_url_to_file_path(url_or_path)
            if file_path:
                data_url = self._file_to_data_url(file_path)
                if data_url:
                    return data_url
            logger.warning(f"无法解析本地 URL: {url_or_path}，返回原值")
            return url_or_path
        
        # 情况3: 远程 URL，直接返回
        return url_or_path
    
    @property
    def provider_id(self) -> str:
        return "seedance"
    
    @property
    def provider_name(self) -> str:
        return "Seedance"
    
    @property
    def api_type(self) -> ApiType:
        return ApiType.ASYNC
    
    @property
    def media_type(self) -> MediaType:
        return MediaType.VIDEO
    
    def get_supported_models(self) -> List[Dict[str, Any]]:
        return SEEDANCE_CONFIG["models"]
    
    def _get_headers(self) -> Dict[str, str]:
        api_key = get_api_key()  # 使用统一 API Key
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """异步提交视频生成任务"""
        task_id = str(uuid.uuid4())
        
        # 获取 API Key (使用统一配置)
        api_key = get_api_key()
        if not api_key:
            return self._error_result("未设置 SORA2_API_KEY 环境变量")
        
        # 确定端点和模式
        model_id = request.model
        
        # 检查是否为 Reference-to-Video 模式
        reference_image_urls = request.extra_params.get("reference_image_urls", [])
        if reference_image_urls:
            mode_key = "r2v"
        elif request.input_image:
            mode_key = "i2v"
        else:
            mode_key = "t2v"
        
        endpoints = SEEDANCE_CONFIG["endpoints"].get(
            model_id, 
            SEEDANCE_CONFIG["endpoints"]["seedance-1.5-pro"]
        )
        endpoint = endpoints.get(mode_key)
        
        if not endpoint:
            return self._error_result(f"不支持的模式: {mode_key}")
        
        # 获取模型配置
        model_config = self.get_model_config(model_id)
        
        # 根据模型配置设置默认值
        default_aspect_ratio = model_config.get("default_aspect_ratio", "16:9") if model_config else "16:9"
        default_resolution = model_config.get("default_resolution", "720p") if model_config else "720p"
        default_duration = model_config.get("default_duration", "5") if model_config else "5"
        supports_audio = model_config.get("supports_audio", False) if model_config else False
        
        # 构建 input 参数
        input_params = {
            "prompt": request.prompt,
            "aspect_ratio": request.aspect_ratio or default_aspect_ratio,
            "resolution": request.resolution or default_resolution,
            "duration": request.duration or default_duration,
        }
        
        # 只有支持音频的模型才添加 generate_audio 参数
        if supports_audio:
            input_params["generate_audio"] = request.generate_audio if request.generate_audio is not None else True
        
        # 额外参数
        if request.extra_params.get("enable_safety_checker") is not None:
            input_params["enable_safety_checker"] = request.extra_params["enable_safety_checker"]
        else:
            input_params["enable_safety_checker"] = True
        
        # camera_fixed 参数
        if request.extra_params.get("camera_fixed") is not None:
            input_params["camera_fixed"] = request.extra_params["camera_fixed"]
        
        # seed 参数
        if request.extra_params.get("seed") is not None:
            input_params["seed"] = request.extra_params["seed"]
        
        # Reference-to-Video 模式 (使用多张参考图片)
        if reference_image_urls:
            # 验证参考图片数量
            if model_config:
                min_images = model_config.get("min_reference_images", 1)
                max_images = model_config.get("max_reference_images", 4)
                if len(reference_image_urls) < min_images or len(reference_image_urls) > max_images:
                    return self._error_result(
                        f"参考图片数量必须在 {min_images} 到 {max_images} 张之间，当前: {len(reference_image_urls)}"
                    )
            # 转换所有参考图片 URL（处理本地路径）
            converted_urls = [self._convert_to_data_url(url) for url in reference_image_urls]
            input_params["reference_image_urls"] = converted_urls
        # 图生视频 (Image-to-Video)
        elif request.input_image:
            # 将本地图片 URL 转换为 base64 data URL
            image_url = self._convert_to_data_url(request.input_image)
            input_params["image_url"] = image_url
            
            # 支持 end_image_url（视频结束帧）
            if request.extra_params.get("end_image_url"):
                end_image_url = self._convert_to_data_url(request.extra_params["end_image_url"])
                input_params["end_image_url"] = end_image_url
        
        # 构建请求体（与 fal_image 相同格式）
        payload = {
            "model": endpoint,
            "input": input_params,
        }
        
        try:
            response = requests.post(
                self.FAL_QUEUE_URL,
                headers=self._get_headers(),
                json=payload,
                timeout=60,
            )
            response.raise_for_status()
            data = response.json()
            
            # 兼容两种响应格式：
            # - 原 FAL 格式：request_id
            # - sora2.pub 代理格式：id + urls.get
            request_id = data.get("request_id") or data.get("id", "")
            if not request_id:
                return self._error_result("未获取到 request_id")
            
            return MediaGenerationResult(
                task_id=task_id,
                request_id=request_id,
                status=TaskStatus.RUNNING,
                success=True,
                provider=self._build_provider_info(),
                model=self._build_model_info(model_id),
            )
            
        except requests.exceptions.Timeout:
            return self._error_result("请求超时", "TIMEOUT")
        except requests.exceptions.HTTPError as e:
            error_detail = ""
            try:
                error_detail = e.response.json()
            except Exception:
                error_detail = e.response.text[:200] if e.response else ""
            return self._error_result(
                f"HTTP 错误: {e.response.status_code} - {error_detail}", 
                "HTTP_ERROR"
            )
        except Exception as e:
            return self._error_result(str(e))
    
    def _do_async_query(self, request_id: str) -> MediaGenerationResult:
        """查询任务状态"""
        
        # sora2.pub 代理格式的查询 URL
        # 格式: https://api.sora2.pub/v1/va/predictions/{id}
        base_url = "https://api.sora2.pub/v1/va/predictions"
        result_url = f"{base_url}/{request_id}"
        status_url = result_url  # 同一个 URL 返回状态和结果
        
        try:
            # 查询状态
            response = requests.get(status_url, headers=self._get_headers(), timeout=30)
            response.raise_for_status()
            data = response.json()
            
            status = data.get("status", "")
            
            # 兼容多种完成状态: COMPLETED / SUCCESS
            if status in ("COMPLETED", "SUCCESS"):
                # 直接从当前响应中提取结果（无需再次请求）
                # 提取视频 URL - 兼容多种响应格式
                # 📝 调试：打印原始响应
                logger.info(f"📹 [{request_id[:8]}] 响应数据 keys: {list(data.keys())}")
                
                video = data.get("video", {})
                if not video:
                    output = data.get("output", {})
                    video = output.get("video", {})
                    logger.info(f"📹 [{request_id[:8]}] 尝试从 output.video 获取: {video}")
                else:
                    logger.info(f"📹 [{request_id[:8]}] 从 video 字段获取: {video}")
                
                # 如果 video 还是空的，尝试其他可能的字段
                if not video:
                    # 尝试直接从 output 获取 url
                    output = data.get("output", {})
                    if isinstance(output, dict) and "url" in output:
                        video_url = output.get("url", "")
                        logger.info(f"📹 [{request_id[:8]}] 从 output.url 获取: {video_url}")
                    elif isinstance(output, str):
                        video_url = output
                        logger.info(f"📹 [{request_id[:8]}] output 是字符串 URL: {video_url}")
                    elif isinstance(output, dict) and "video_url" in output:
                        # 新格式: output.video_url
                        video_url = output.get("video_url", "")
                        logger.info(f"📹 [{request_id[:8]}] 从 output.video_url 获取: {video_url}")
                    else:
                        # 打印完整响应便于调试
                        logger.warning(f"📹 [{request_id[:8]}] 无法提取视频 URL，完整响应: {json.dumps(data, ensure_ascii=False)[:500]}")
                        video_url = ""
                else:
                    video_url = video.get("url", "") if isinstance(video, dict) else str(video)
                
                # 最后尝试：直接搜索响应中任何包含视频 URL 的字段
                if not video_url:
                    # 递归搜索所有可能的 URL 字段
                    def find_video_url(obj, depth=0):
                        if depth > 3:  # 限制搜索深度
                            return None
                        if isinstance(obj, str) and ('.mp4' in obj or 'video' in obj.lower()) and obj.startswith('http'):
                            return obj
                        if isinstance(obj, dict):
                            for key, value in obj.items():
                                if key in ('url', 'video_url', 'video', 'media_url', 'file_url'):
                                    if isinstance(value, str) and value.startswith('http'):
                                        return value
                                    elif isinstance(value, dict) and 'url' in value:
                                        return value['url']
                                result = find_video_url(value, depth + 1)
                                if result:
                                    return result
                        if isinstance(obj, list):
                            for item in obj:
                                result = find_video_url(item, depth + 1)
                                if result:
                                    return result
                        return None
                    
                    found_url = find_video_url(data)
                    if found_url:
                        video_url = found_url
                        logger.info(f"📹 [{request_id[:8]}] 通过递归搜索找到 URL: {video_url[:80]}...")
                
                assets = []
                if video_url:
                    assets.append(GeneratedAsset(
                        id=str(uuid.uuid4()),
                        url=video_url,
                        media_type=MediaType.VIDEO,
                        file_format="mp4",
                    ))
                    logger.info(f"📹 [{request_id[:8]}] 成功提取视频 URL: {video_url[:80]}...")
                else:
                    logger.warning(f"📹 [{request_id[:8]}] 未能提取视频 URL")
                
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.GENERATED,
                    success=True,
                    assets=assets,
                    provider=self._build_provider_info(),
                )
            
            elif status in ("FAILED", "FAILURE"):
                logs = data.get("logs", [])
                error_msg = "视频生成失败"
                if logs:
                    last_log = logs[-1] if isinstance(logs[-1], str) else logs[-1].get("message", "")
                    error_msg += f": {last_log}"
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.FAILED,
                    success=False,
                    error_message=error_msg,
                )
            
            else:
                # 仍在处理中 (IN_QUEUE, IN_PROGRESS)
                queue_position = data.get("queue_position")
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.RUNNING,
                    success=True,
                    progress=queue_position,
                )
                
        except Exception as e:
            return self._error_result(str(e))

