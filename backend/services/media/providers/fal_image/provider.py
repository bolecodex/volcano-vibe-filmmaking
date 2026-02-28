# -*- coding: utf-8 -*-
"""
图片生成供应商实现 (火山引擎方舟 Ark API)

使用方舟 OpenAI 兼容的 /images/generations 端点。
同步 API：直接返回生成的图片 URL。

支持的模型：
- Seedream (即梦): doubao-seedream-5-0-260128 / doubao-seedream-4-5-251128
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
    DEFAULT_MODEL, DEFAULT_SIZE, DEFAULT_ASPECT_RATIO,
    get_ark_model_name, get_size_from_aspect_ratio,
    get_model_series, is_seedream_model, is_nano_banana_model,
    get_model_endpoint,
)
from core.config.api_config import get_api_key, get_api_base_url

logger = logging.getLogger(__name__)


class FalImageProvider(BaseProvider):
    """
    图片生成供应商 (方舟 Ark API)
    
    使用火山引擎方舟的 /images/generations 端点（OpenAI 兼容）。
    同步 API，直接返回图片结果。
    """
    
    @property
    def provider_id(self) -> str:
        return "fal_image"
    
    @property
    def provider_name(self) -> str:
        return "即梦图片"
    
    @property
    def api_type(self) -> ApiType:
        # 保持 ASYNC 类型以兼容 MediaWorker 的调度系统
        # 实际上方舟图片 API 是同步的，在 _do_async_submit 中直接返回结果
        return ApiType.ASYNC
    
    @property
    def media_type(self) -> MediaType:
        return MediaType.IMAGE
    
    def get_supported_models(self) -> List[Dict[str, Any]]:
        """返回支持的模型列表"""
        return FAL_IMAGE_CONFIG["models"]
    
    # ========================================================================
    #                              辅助方法
    # ========================================================================
    
    def _get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        api_key = get_api_key()
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
    
    def _get_images_url(self) -> str:
        """获取图片生成 API URL"""
        base_url = get_api_base_url()
        return f"{base_url}/images/generations"
    
    def _is_local_path(self, path: str) -> bool:
        """判断路径是否为本地文件路径"""
        if not path:
            return False
        if path.startswith("http://") or path.startswith("https://"):
            return False
        if path.startswith("data:"):
            return False
        return True
    
    def _image_to_data_url(self, image_path: str) -> str:
        """将本地图片转换为 data URL (base64)"""
        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(f"图片文件不存在: {image_path}")
        
        mime_type, _ = mimetypes.guess_type(str(path))
        if mime_type is None:
            ext = path.suffix.lower()
            mime_map = {
                ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".gif": "image/gif",
                ".webp": "image/webp", ".bmp": "image/bmp",
            }
            mime_type = mime_map.get(ext, "image/png")
        
        with open(path, "rb") as f:
            image_data = f.read()
        
        base64_data = base64.b64encode(image_data).decode("utf-8")
        return f"data:{mime_type};base64,{base64_data}"
    
    def _process_image_urls(self, image_urls: List[str]) -> List[str]:
        """处理图片 URL 列表，将本地路径转换为 base64 data URL"""
        processed = []
        for url in image_urls:
            if self._is_local_path(url):
                processed.append(self._image_to_data_url(url))
            else:
                processed.append(url)
        return processed
    
    # ========================================================================
    #                              核心生成方法
    # ========================================================================
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """
        提交图片生成任务（方舟 API 为同步调用，直接返回结果）
        
        方舟 API 格式:
        POST /api/v3/images/generations
        {
            "model": "doubao-seedream-4-5-251128",
            "prompt": "...",
            "size": "1024x1024",
            "n": 1
        }
        
        响应:
        {
            "created": ...,
            "data": [{"url": "https://..."}]
        }
        """
        task_id = str(uuid.uuid4())
        
        # 获取 API Key
        api_key = get_api_key()
        if not api_key:
            return self._error_result("未设置 API Key (ARK_API_KEY)")
        
        # 确定模型
        model_id = request.model or DEFAULT_MODEL
        ark_model = get_ark_model_name(model_id)
        
        # 确定图片尺寸
        aspect_ratio = request.aspect_ratio or request.extra_params.get("aspect_ratio", DEFAULT_ASPECT_RATIO)
        size = get_size_from_aspect_ratio(aspect_ratio)
        
        # 图片数量
        num_images = request.extra_params.get("num_images", 1)
        num_images = max(1, min(4, num_images))
        
        # 构建请求体
        payload = {
            "model": ark_model,
            "prompt": request.prompt,
            "size": size,
            "n": num_images,
            "watermark": False,  # 关闭水印
        }
        
        # 随机种子
        seed = request.extra_params.get("seed")
        if seed is not None and seed >= 0:
            payload["seed"] = seed
        
        # 图生图模式 - 添加参考图片
        is_i2i = bool(request.input_image or request.input_images)
        if is_i2i:
            try:
                if request.input_images:
                    input_urls = list(request.input_images)
                elif request.input_image:
                    input_urls = [request.input_image]
                else:
                    input_urls = []
                
                processed_urls = self._process_image_urls(input_urls)
                # 方舟图生图：使用 image 字段传入参考图
                if processed_urls:
                    payload["image"] = processed_urls[0]
                    
            except FileNotFoundError as e:
                return self._error_result(str(e), "FILE_NOT_FOUND")
            except Exception as e:
                return self._error_result(f"处理图片失败: {str(e)}", "IMAGE_PROCESS_ERROR")
        
        api_url = self._get_images_url()
        logger.info(f"[IMG] 提交图片生成: model={ark_model}, size={size}, n={num_images}")
        logger.info(f"   API: {api_url}")
        logger.info(f"   Prompt: {request.prompt[:100]}...")
        
        try:
            response = requests.post(
                api_url,
                headers=self._get_headers(),
                json=payload,
                timeout=120,
            )
            response.raise_for_status()
            data = response.json()
            
            logger.info(f"[IMG] 响应: {list(data.keys())}")
            
            # 解析 OpenAI 格式响应: {"data": [{"url": "..."}]}
            images_data = data.get("data", [])
            
            if not images_data:
                return self._error_result("API 未返回图片数据", "NO_IMAGES")
            
            # 构建资产列表
            assets = []
            for idx, img in enumerate(images_data):
                url = ""
                if isinstance(img, dict):
                    url = img.get("url", "")
                    # 有些 API 返回 b64_json
                    if not url and img.get("b64_json"):
                        url = f"data:image/png;base64,{img['b64_json']}"
                elif isinstance(img, str):
                    url = img
                
                if url:
                    file_format = "png"
                    if ".jpg" in url.lower() or ".jpeg" in url.lower():
                        file_format = "jpg"
                    elif ".webp" in url.lower():
                        file_format = "webp"
                    
                    assets.append(GeneratedAsset(
                        id=f"{task_id}_{idx}",
                        url=url,
                        media_type=MediaType.IMAGE,
                        file_format=file_format,
                    ))
            
            if not assets:
                return self._error_result("未能解析图片 URL", "PARSE_ERROR")
            
            logger.info(f"[IMG] 生成完成: {len(assets)} 张图片")
            for asset in assets[:3]:
                logger.info(f"   └─ {asset.url[:80]}...")
            
            return MediaGenerationResult(
                task_id=task_id,
                request_id=task_id,
                status=TaskStatus.GENERATED,
                success=True,
                assets=assets,
                provider=self._build_provider_info(),
                model=self._build_model_info(model_id),
            )
            
        except requests.exceptions.Timeout:
            return self._error_result("请求超时 (120s)", "TIMEOUT")
        except requests.exceptions.HTTPError as e:
            error_detail = ""
            try:
                error_detail = e.response.json()
            except Exception:
                error_detail = e.response.text[:500] if e.response else ""
            logger.error(f"[IMG] HTTP 错误: {e.response.status_code} - {error_detail}")
            return self._error_result(
                f"HTTP 错误: {e.response.status_code} - {error_detail}", 
                "HTTP_ERROR"
            )
        except Exception as e:
            logger.error(f"[IMG] 生成异常: {e}")
            return self._error_result(str(e), "UNKNOWN_ERROR")
    
    def _do_async_query(self, request_id: str) -> MediaGenerationResult:
        """
        方舟图片 API 为同步调用，不需要查询。
        如果被调用，说明任务已在 submit 中完成。
        """
        # 同步 API 不需要轮询，返回已完成状态
        return MediaGenerationResult(
            task_id=request_id,
            request_id=request_id,
            status=TaskStatus.GENERATED,
            success=True,
            provider=self._build_provider_info(),
        )
    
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
        """文生图便捷方法"""
        extra_params = {
            "num_images": num_images,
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
        """图生图便捷方法"""
        extra_params = {
            "num_images": num_images,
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
