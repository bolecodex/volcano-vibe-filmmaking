# -*- coding: utf-8 -*-
"""
Fal.ai 图片生成供应商实现

特点：
- 异步队列 API：提交后返回 request_id，需要轮询
- 支持 text_to_image (t2i) 和 image_to_image (i2i)
- 支持本地图片路径自动转换为 base64
- 支持多种分辨率和宽高比

支持的模型系列：
- Seedream (即梦): seedream-4.5, seedream-4.0
- Nano Banana: nano-banana, nano-banana-pro
"""

import os
import uuid
import time
import base64
import mimetypes
import logging
import requests
from pathlib import Path
from typing import List, Dict, Any, Optional

from ...base_provider import BaseProvider
from ...models import (
    MediaGenerationRequest, MediaGenerationResult,
    GeneratedAsset, TaskStatus, ApiType, MediaType,
    GenerationMode
)
from .config import (
    FAL_IMAGE_CONFIG,
    DEFAULT_MODEL, DEFAULT_SIZE,
    get_model_series, get_model_endpoint,
    is_seedream_model, is_nano_banana_model,
)
from core.config.api_config import get_api_key

logger = logging.getLogger(__name__)


class FalImageProvider(BaseProvider):
    """
    Fal.ai 图片生成供应商
    
    支持多个模型系列：
    - Seedream (即梦): 风格一致性强，质量高
    - Nano Banana: 轻量级，速度快
    
    特点：
    - 异步队列 API：提交后返回 request_id，需要轮询
    - 支持 text_to_image 和 image_to_image
    - 支持本地图片自动转 base64
    """
    
    # API 配置 (异步队列模式)
    FAL_QUEUE_URL = FAL_IMAGE_CONFIG["fal_queue_url"]
    API_KEY_ENV = FAL_IMAGE_CONFIG["api_key_env"]
    BYTEDANCE_REQUESTS_BASE = FAL_IMAGE_CONFIG.get("bytedance_requests_base", "fal-ai/bytedance/requests")
    
    @property
    def provider_id(self) -> str:
        return "fal_image"
    
    @property
    def provider_name(self) -> str:
        return "Fal 图片"
    
    @property
    def api_type(self) -> ApiType:
        return ApiType.ASYNC
    
    @property
    def media_type(self) -> MediaType:
        return MediaType.IMAGE
    
    def get_supported_models(self) -> List[Dict[str, Any]]:
        """返回支持的模型列表"""
        return FAL_IMAGE_CONFIG["models"]
    
    def get_models_by_series(self, series: str) -> List[Dict[str, Any]]:
        """获取指定系列的模型列表"""
        return FAL_IMAGE_CONFIG.get("model_series", {}).get(series, [])
    
    # ========================================================================
    #                              辅助方法
    # ========================================================================
    
    def _normalize_size(self, size: str) -> str:
        """
        标准化尺寸参数，将简化格式转换为 API 格式
        
        Args:
            size: 尺寸参数 ("2K", "4K", "auto_2K", "auto_4K", "custom")
        
        Returns:
            API 格式的尺寸参数
        """
        size_mapping = FAL_IMAGE_CONFIG.get("size_mapping", {})
        return size_mapping.get(size, "auto_2K")
    
    def _is_local_path(self, path: str) -> bool:
        """
        判断路径是否为本地文件路径
        
        Args:
            path: 路径字符串
        
        Returns:
            是否为本地路径
        """
        if not path:
            return False
        if path.startswith("http://") or path.startswith("https://"):
            return False
        if path.startswith("data:"):
            return False
        return True
    
    def _image_to_data_url(self, image_path: str) -> str:
        """
        将本地图片转换为 data URL (base64)
        
        Args:
            image_path: 本地图片路径
        
        Returns:
            data URL 格式的图片数据
        
        Raises:
            FileNotFoundError: 图片文件不存在
        """
        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(f"图片文件不存在: {image_path}")
        
        # 获取 MIME 类型
        mime_type, _ = mimetypes.guess_type(str(path))
        if mime_type is None:
            ext = path.suffix.lower()
            mime_map = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".gif": "image/gif",
                ".webp": "image/webp",
                ".bmp": "image/bmp",
            }
            mime_type = mime_map.get(ext, "image/png")
        
        with open(path, "rb") as f:
            image_data = f.read()
        
        base64_data = base64.b64encode(image_data).decode("utf-8")
        return f"data:{mime_type};base64,{base64_data}"
    
    def _upload_to_catbox(self, file_path: str) -> Optional[str]:
        """
        上传文件到 catbox.moe 获取公开 URL
        
        catbox.moe 是一个免费的临时文件托管服务，无需注册。
        
        Args:
            file_path: 本地文件路径
        
        Returns:
            公开 URL 或 None（失败时）
        """
        try:
            path = Path(file_path)
            if not path.exists():
                logger.error(f"[IMG] 上传失败：文件不存在 {file_path}")
                return None
            
            # 读取文件
            with open(path, "rb") as f:
                file_data = f.read()
            
            # 获取 MIME 类型
            mime_type, _ = mimetypes.guess_type(str(path))
            if not mime_type:
                mime_type = "application/octet-stream"
            
            # 上传到 catbox.moe
            files = {
                "reqtype": (None, "fileupload"),
                "fileToUpload": (path.name, file_data, mime_type),
            }
            
            response = requests.post(
                "https://catbox.moe/user/api.php",
                files=files,
                timeout=60,
            )
            
            if response.status_code == 200 and response.text.startswith("https://"):
                url = response.text.strip()
                logger.info(f"[IMG] 图片已上传到 catbox: {url}")
                return url
            else:
                logger.error(f"[IMG] catbox 上传失败: status={response.status_code}, body={response.text[:100]}")
                return None
                
        except Exception as e:
            logger.error(f"[IMG] 上传图片到 catbox 失败: {e}")
            return None
    
    def _process_image_urls(self, image_urls: List[str]) -> List[str]:
        """
        处理图片 URL 列表，将本地路径转换为 base64 data URL
        
        同步 API 支持 base64 data URL，直接转换即可。
        
        Args:
            image_urls: 图片 URL 或本地路径列表
        
        Returns:
            处理后的 URL 列表
        """
        processed = []
        for url in image_urls:
            if self._is_local_path(url):
                # 直接转换为 base64 data URL
                processed.append(self._image_to_data_url(url))
            else:
                processed.append(url)
        return processed
    
    def _parse_image_size(
        self,
        image_size: str,
        width: Optional[int] = None,
        height: Optional[int] = None,
    ):
        """
        解析图像尺寸参数
        
        Args:
            image_size: 预设尺寸或 "custom"
            width: 自定义宽度 (1920-4096)
            height: 自定义高度 (1920-4096)
        
        Returns:
            尺寸字符串或字典
        """
        if image_size == "custom" and width and height:
            return {
                "width": max(1920, min(4096, width)),
                "height": max(1920, min(4096, height)),
            }
        return image_size
    
    # ========================================================================
    #                          模型特定参数构建
    # ========================================================================
    
    def _build_seedream_params(
        self, 
        request: MediaGenerationRequest,
        is_edit: bool = False
    ) -> Dict[str, Any]:
        """
        构建 Seedream 模型的请求参数
        """
        # 处理 prompt (添加宽高比)
        final_prompt = request.prompt
        aspect_ratio = request.aspect_ratio or request.extra_params.get("aspect_ratio")
        if aspect_ratio and aspect_ratio not in ("1:1", "match_input_image"):
            final_prompt = f"{request.prompt}, {aspect_ratio} aspect ratio"
        
        # 构建 input 参数
        num_images = request.extra_params.get("num_images", 1)
        max_images = request.extra_params.get("max_images", 1)
        
        input_params: Dict[str, Any] = {
            "prompt": final_prompt,
            "num_images": max(1, min(6, num_images)),
            "max_images": max(1, min(6, max_images)),
            "enable_safety_checker": request.extra_params.get("enable_safety_checker", True),
        }
        
        # 处理图像尺寸
        size = request.size or request.extra_params.get("size", DEFAULT_SIZE)
        image_size = self._normalize_size(size)
        
        # 自定义尺寸
        width = request.extra_params.get("width")
        height = request.extra_params.get("height")
        parsed_size = self._parse_image_size(image_size, width, height)
        input_params["image_size"] = parsed_size
        
        # 随机种子
        seed = request.extra_params.get("seed")
        if seed is not None and seed >= 0:
            input_params["seed"] = seed
        
        return input_params
    
    def _build_nano_banana_params(
        self, 
        request: MediaGenerationRequest,
        is_edit: bool = False
    ) -> Dict[str, Any]:
        """
        构建 nano-banana 模型的请求参数
        
        nano-banana 文生图参数:
        - prompt (required): 图像描述
        - num_images (1-4, default 1): 生成数量
        - aspect_ratio (default "1:1"): 宽高比
        - output_format (jpeg/png/webp, default png): 输出格式
        - sync_mode (boolean): 同步模式
        - limit_generations (boolean): 限制生成数量
        
        nano-banana 图片编辑参数 (额外):
        - image_urls (required): 输入图片 URL 列表
        - aspect_ratio (default "auto"): 宽高比，编辑模式默认为 auto
        """
        input_params: Dict[str, Any] = {
            "prompt": request.prompt,
        }
        
        # 生成数量 (1-4)
        num_images = request.extra_params.get("num_images", 1)
        input_params["num_images"] = max(1, min(4, num_images))
        
        # 宽高比 - 编辑模式支持 "auto"，默认值也是 "auto"
        default_ratio = "auto" if is_edit else "1:1"
        aspect_ratio = request.aspect_ratio or request.extra_params.get("aspect_ratio", default_ratio)
        # 验证宽高比是否在支持范围内
        supported_ratios = ["auto", "21:9", "16:9", "3:2", "4:3", "5:4", "1:1", "4:5", "3:4", "2:3", "9:16"]
        if aspect_ratio in supported_ratios:
            input_params["aspect_ratio"] = aspect_ratio
        else:
            input_params["aspect_ratio"] = default_ratio
        
        # 输出格式
        output_format = request.extra_params.get("output_format", "png")
        if output_format in ["jpeg", "png", "webp"]:
            input_params["output_format"] = output_format
        
        # 同步模式
        sync_mode = request.extra_params.get("sync_mode")
        if sync_mode is not None:
            input_params["sync_mode"] = sync_mode
        
        # 限制生成数量
        limit_generations = request.extra_params.get("limit_generations")
        if limit_generations is not None:
            input_params["limit_generations"] = limit_generations
        
        return input_params
    
    def _build_nano_banana_pro_params(
        self, 
        request: MediaGenerationRequest,
        is_edit: bool = False
    ) -> Dict[str, Any]:
        """
        构建 nano-banana-pro 模型的请求参数
        
        nano-banana-pro 额外支持:
        - resolution (1K/2K/4K, default 1K): 分辨率
        - enable_web_search (boolean): 启用网络搜索增强
        """
        # 基于 nano-banana 参数
        input_params = self._build_nano_banana_params(request, is_edit)
        
        # 分辨率 (nano-banana-pro 特有)
        resolution = request.extra_params.get("resolution", "1K")
        if resolution in ["1K", "2K", "4K"]:
            input_params["resolution"] = resolution
        else:
            input_params["resolution"] = "1K"
        
        # 启用网络搜索 (nano-banana-pro 特有)
        enable_web_search = request.extra_params.get("enable_web_search")
        if enable_web_search is not None:
            input_params["enable_web_search"] = enable_web_search
        
        return input_params
    
    def _build_model_params(
        self,
        request: MediaGenerationRequest,
        model_id: str,
        is_edit: bool = False
    ) -> Dict[str, Any]:
        """
        根据模型类型构建相应的参数
        
        Args:
            request: 生成请求
            model_id: 模型 ID
            is_edit: 是否为编辑模式
        
        Returns:
            模型特定的参数字典
        """
        if model_id == "nano-banana-pro":
            return self._build_nano_banana_pro_params(request, is_edit)
        elif model_id == "nano-banana":
            return self._build_nano_banana_params(request, is_edit)
        else:
            # Seedream 系列及其他模型使用默认参数构建
            return self._build_seedream_params(request, is_edit)
    
    # ========================================================================
    #                              核心生成方法 (异步模式)
    # ========================================================================
    
    def _get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        api_key = get_api_key()  # 使用统一 API Key
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """
        异步提交图片生成任务
        
        支持 text_to_image 和 image_to_image 两种模式
        
        注意：img2img 模式如果包含本地图片（需要 base64），会使用同步 API，
        因为异步 API 不支持 base64 data URL。
        """
        task_id = str(uuid.uuid4())
        
        # 获取 API Key (使用统一配置)
        api_key = get_api_key()
        if not api_key:
            return self._error_result("未设置 SORA2_API_KEY 环境变量")
        
        # 判断是文生图还是图生图
        is_i2i = bool(request.input_image or request.input_images)
        
        # 获取模型端点
        model_id = request.model or DEFAULT_MODEL
        model_endpoint = get_model_endpoint(model_id, is_edit=is_i2i)
        
        if not model_endpoint:
            return self._error_result(f"未知模型: {model_id}")
        
        # 根据模型类型构建参数
        input_params = self._build_model_params(request, model_id, is_edit=is_i2i)
        
        # 图生图模式 - 添加图片 URLs
        logger.info(f"[IMG] is_i2i={is_i2i}, input_image={request.input_image}, input_images={request.input_images}")
        if is_i2i:
            try:
                # 优先使用 input_images（多张图片），只有在为空时才回退到 input_image
                if request.input_images:
                    input_urls = list(request.input_images)
                    logger.info(f"[IMG] 使用 input_images: {len(input_urls)} 个图片")
                    for i, url in enumerate(input_urls[:3]):
                        logger.info(f"   └─ 图片[{i}]: {url[:80]}...")
                elif request.input_image:
                    input_urls = [request.input_image]
                    logger.info(f"[IMG] 使用 input_image: {request.input_image[:60]}...")
                else:
                    input_urls = []
                    logger.warning(f"[IMG] img2img 模式但没有找到输入图片！")
                
                # 处理本地路径转 base64
                processed_urls = self._process_image_urls(input_urls)
                input_params["image_urls"] = processed_urls
                logger.info(f"[IMG] 已添加 image_urls 到 input_params，共 {len(processed_urls)} 个")
                
            except FileNotFoundError as e:
                logger.error(f"[IMG] 图片文件不存在: {e}")
                return self._error_result(str(e), "FILE_NOT_FOUND")
            except Exception as e:
                logger.error(f"[IMG] 处理图片失败: {e}")
                return self._error_result(f"处理图片失败: {str(e)}", "IMAGE_PROCESS_ERROR")
        else:
            logger.info(f"[IMG] 非 i2i 模式，不添加图片")
        
        # 选择 API 端点：img2img 使用同步 API（支持 base64），txt2img 使用异步 API
        if is_i2i:
            # img2img 使用同步 API，同步 API 支持 base64 data URL
            api_url = self.FAL_QUEUE_URL.replace("/queue/", "/sync/")
            # 同步 API 的模型端点不需要 "va." 前缀
            sync_model_endpoint = model_endpoint.replace("va.", "") if model_endpoint.startswith("va.") else model_endpoint
            logger.info(f"[IMG] img2img 使用同步 API: {api_url}")
            logger.info(f"   模型端点: {sync_model_endpoint}")
        else:
            # txt2img 使用异步 API
            api_url = self.FAL_QUEUE_URL
            sync_model_endpoint = model_endpoint
        
        # 构建请求体
        payload = {
            "model": sync_model_endpoint,
            "input": input_params,
        }
        
        logger.info(f"[IMG] 提交图片生成任务: model={model_id}, endpoint={model_endpoint}")
        # 打印请求参数（隐藏 base64 数据以保持日志可读性）
        # 注意：使用深拷贝避免修改原始 payload
        import copy
        payload_for_log = copy.deepcopy(payload)
        if "input" in payload_for_log and "image_urls" in payload_for_log["input"]:
            image_urls_log = []
            for url in payload_for_log["input"]["image_urls"]:
                if url.startswith("data:"):
                    image_urls_log.append(f"data:...base64({len(url)} chars)")
                else:
                    image_urls_log.append(url[:100] + "..." if len(url) > 100 else url)
            payload_for_log["input"]["image_urls"] = image_urls_log
        logger.info(f"   请求参数: {payload_for_log}")
        
        try:
            response = requests.post(
                api_url,
                headers=self._get_headers(),
                json=payload,
                timeout=180 if is_i2i else 60,  # 同步模式需要更长超时
            )
            response.raise_for_status()
            data = response.json()
            
            # img2img 使用同步 API，直接返回结果
            if is_i2i:
                return self._parse_sync_response(data, task_id, model_id)
            
            logger.debug(f"   提交响应: {data}")
            
            # 兼容两种响应格式：
            # - 原 FAL 格式：request_id
            # - sora2.pub 代理格式：id + urls.get
            request_id = data.get("request_id") or data.get("id", "")
            if not request_id:
                return self._error_result("未获取到 request_id")
            
            logger.info(f"[IMG] 任务已提交: request_id={request_id}")
            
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
            return self._error_result(str(e), "UNKNOWN_ERROR")
    
    def _parse_sync_response(
        self, 
        data: Dict[str, Any], 
        task_id: str, 
        model_id: str
    ) -> MediaGenerationResult:
        """
        解析同步 API 响应
        
        同步 API 直接返回完整结果，格式：
        {
            "id": "xxx",
            "model": "...",
            "status": "SUCCESS",
            "output": {
                "images": [{"url": "...", "width": ..., "height": ...}]
            }
        }
        """
        status = data.get("status", "")
        request_id = data.get("id", task_id)
        
        logger.info(f"[IMG] 同步 API 响应: status={status}, request_id={request_id[:16]}...")
        
        if status in ("COMPLETED", "SUCCESS"):
            # 解析图片
            images = self._extract_images_from_response(data)
            
            if not images:
                return self._error_result("未返回图片", "NO_IMAGES")
            
            # 构建资产列表
            assets = []
            for idx, img in enumerate(images):
                if isinstance(img, dict):
                    url = img.get("url", "")
                    width = img.get("width")
                    height = img.get("height")
                else:
                    url = str(img)
                    width = None
                    height = None
                
                if url:
                    # 检测文件格式
                    file_format = "png"
                    if ".jpg" in url.lower() or ".jpeg" in url.lower():
                        file_format = "jpg"
                    elif ".webp" in url.lower():
                        file_format = "webp"
                    
                    assets.append(GeneratedAsset(
                        id=f"{request_id}_{idx}",
                        url=url,
                        media_type=MediaType.IMAGE,
                        file_format=file_format,
                        width=width,
                        height=height,
                    ))
            
            if not assets:
                return self._error_result("未能解析图片 URL", "PARSE_ERROR")
            
            logger.info(f"[IMG] 同步生成完成: request_id={request_id[:16]}..., count={len(assets)}")
            for asset in assets[:3]:
                logger.info(f"   └─ {asset.url[:80]}...")
            
            return MediaGenerationResult(
                task_id=task_id,
                request_id=request_id,
                status=TaskStatus.GENERATED,
                success=True,
                assets=assets,
                provider=self._build_provider_info(),
                model=self._build_model_info(model_id),
            )
        
        elif status in ("FAILED", "FAILURE"):
            error = data.get("error", {})
            if isinstance(error, dict):
                error_msg = error.get("message", str(error))
            else:
                error_msg = str(error)
            
            logger.error(f"[IMG] 同步生成失败: {error_msg}")
            return self._error_result(f"图片生成失败: {error_msg}")
        
        else:
            # 未知状态
            logger.warning(f"[IMG] 同步 API 返回未知状态: {status}")
            return self._error_result(f"未知状态: {status}")
    
    def _do_async_query(self, request_id: str) -> MediaGenerationResult:
        """查询图片生成任务状态"""
        # sora2.pub 代理格式的查询 URL
        # 格式: https://api.sora2.pub/v1/va/predictions/{id}
        base_url = "https://api.sora2.pub/v1/va/predictions"
        status_url = f"{base_url}/{request_id}"
        
        try:
            response = requests.get(status_url, headers=self._get_headers(), timeout=30)
            response.raise_for_status()
            data = response.json()
            
            logger.debug(f"[IMG] 查询状态: request_id={request_id[:16]}..., response={data}")
            
            status = data.get("status", "")
            
            # 兼容多种完成状态: COMPLETED / SUCCESS
            if status in ("COMPLETED", "SUCCESS"):
                # 获取结果 - 解析图片
                images = self._extract_images_from_response(data)
                
                if not images:
                    return self._error_result("未返回图片", "NO_IMAGES")
                
                # 构建资产列表
                assets = []
                for idx, img in enumerate(images):
                    if isinstance(img, dict):
                        url = img.get("url", "")
                        width = img.get("width")
                        height = img.get("height")
                    else:
                        url = str(img)
                        width = None
                        height = None
                    
                    if url:
                        # 检测文件格式
                        file_format = "png"
                        if ".jpg" in url.lower() or ".jpeg" in url.lower():
                            file_format = "jpg"
                        elif ".webp" in url.lower():
                            file_format = "webp"
                        
                        assets.append(GeneratedAsset(
                            id=f"{request_id}_{idx}",
                            url=url,
                            media_type=MediaType.IMAGE,
                            file_format=file_format,
                            width=width,
                            height=height,
                        ))
                
                if not assets:
                    return self._error_result("未能解析图片 URL", "PARSE_ERROR")
                
                logger.info(f"[IMG] 图片生成完成: request_id={request_id[:16]}..., count={len(assets)}")
                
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
                error = data.get("error", "")
                error_msg = "图片生成失败"
                
                # 尝试从多个位置获取错误信息
                if error:
                    if isinstance(error, dict):
                        error_msg += f": {error.get('message', str(error))}"
                    else:
                        error_msg += f": {error}"
                elif logs:
                    last_log = logs[-1] if isinstance(logs[-1], str) else logs[-1].get("message", "")
                    error_msg += f": {last_log}"
                
                # 打印完整数据以便调试
                logger.error(f"[IMG] 图片生成失败: request_id={request_id[:16]}..., error={error_msg}")
                logger.error(f"   └─ 完整返回数据: {data}")
                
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
            logger.warning(f"[IMG] 查询状态失败: request_id={request_id[:16]}..., error={e}")
            return self._error_result(str(e))
    
    def _extract_images_from_response(self, data: Dict[str, Any]) -> List:
        """
        从 API 响应中提取图片列表
        
        兼容多种响应格式
        """
        images = []
        
        # 格式 1: {"data": {"images": [...]}}
        if "data" in data and isinstance(data["data"], dict):
            if "images" in data["data"]:
                images = data["data"]["images"]
        
        # 格式 2: {"images": [...]}
        if not images and "images" in data:
            images = data["images"]
        
        # 格式 3: {"output": {"images": [...]}}
        if not images and "output" in data:
            output = data["output"]
            if isinstance(output, dict):
                if "images" in output:
                    images = output["images"]
            elif isinstance(output, list):
                images = output
        
        return images
    
    def _extract_seed_from_response(self, data: Dict[str, Any]) -> Optional[int]:
        """
        从 API 响应中提取 seed
        """
        # 直接在顶层
        if "seed" in data:
            return data["seed"]
        
        # 在 output 中
        if "output" in data and isinstance(data["output"], dict):
            if "seed" in data["output"]:
                return data["output"]["seed"]
        
        # 在 data 中
        if "data" in data and isinstance(data["data"], dict):
            if "seed" in data["data"]:
                return data["data"]["seed"]
        
        return None
    
    # ========================================================================
    #                              便捷方法
    # ========================================================================
    
    def text_to_image(
        self,
        prompt: str,
        model: str = DEFAULT_MODEL,
        size: str = DEFAULT_SIZE,
        aspect_ratio: str = "1:1",
        num_images: int = 1,
        seed: Optional[int] = None,
        **kwargs
    ) -> MediaGenerationResult:
        """
        文生图便捷方法
        
        Args:
            prompt: 图像描述提示词
            model: 模型 ID (seedream-4.5, seedream-4.0, nano-banana, nano-banana-pro)
            size: 尺寸 (2K, 4K, auto_2K, auto_4K) - Seedream 专用
            aspect_ratio: 宽高比 (1:1, 16:9, 9:16, 等)
            num_images: 生成数量 (1-6 for Seedream, 1-4 for Nano Banana)
            seed: 随机种子 (仅 Seedream 支持)
            **kwargs: 其他参数
        
        Returns:
            MediaGenerationResult
        """
        extra_params = {
            "num_images": num_images,
            "size": size,
            "aspect_ratio": aspect_ratio,
            **kwargs
        }
        if seed is not None:
            extra_params["seed"] = seed
        
        request = MediaGenerationRequest(
            prompt=prompt,
            model=model,
            mode=GenerationMode.TEXT_TO_IMAGE,
            size=size,
            aspect_ratio=aspect_ratio,
            extra_params=extra_params,
        )
        
        return self.generate(request)
    
    def image_to_image(
        self,
        prompt: str,
        image_urls: List[str],
        model: str = DEFAULT_MODEL,
        size: str = DEFAULT_SIZE,
        num_images: int = 1,
        seed: Optional[int] = None,
        **kwargs
    ) -> MediaGenerationResult:
        """
        图生图便捷方法
        
        Args:
            prompt: 编辑指令
            image_urls: 输入图片列表 (支持网络 URL 和本地路径)
            model: 模型 ID
            size: 尺寸 - Seedream 专用
            num_images: 生成数量
            seed: 随机种子 (仅 Seedream 支持)
            **kwargs: 其他参数
        
        Returns:
            MediaGenerationResult
        """
        extra_params = {
            "num_images": num_images,
            "size": size,
            **kwargs
        }
        if seed is not None:
            extra_params["seed"] = seed
        
        request = MediaGenerationRequest(
            prompt=prompt,
            model=model,
            mode=GenerationMode.IMAGE_TO_IMAGE,
            size=size,
            input_images=image_urls,
            extra_params=extra_params,
        )
        
        return self.generate(request)


# 向后兼容别名
SeedreamProvider = FalImageProvider
