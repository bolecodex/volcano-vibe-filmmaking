
# -*- coding: utf-8 -*-
"""
Sora2 视频生成供应商实现

特点：
- 异步 API：提交后返回 task_id，需要轮询
- 支持 text_to_video 和 image_to_video
- 支持多种画面比例（竖屏/横屏）
"""

import os
import uuid
import requests
from typing import List, Dict, Any

from ...base_provider import BaseProvider
from ...models import (
    MediaGenerationRequest, MediaGenerationResult,
    GeneratedAsset, TaskStatus, ApiType, MediaType
)
from .config import SORA2_CONFIG, get_api_model_id
from core.config.api_config import get_api_key


class Sora2Provider(BaseProvider):
    """
    Sora2 视频生成供应商
    
    特点：
    - 异步 API：提交后返回 task_id，需要轮询
    - 支持 text_to_video 和 image_to_video
    - 支持多种画面比例（竖屏/横屏）
    """
    
    API_URL = SORA2_CONFIG["api_url"]
    API_KEY_ENV = SORA2_CONFIG["api_key_env"]
    
    @property
    def provider_id(self) -> str:
        return "sora2"
    
    @property
    def provider_name(self) -> str:
        return "Sora2"
    
    @property
    def api_type(self) -> ApiType:
        return ApiType.ASYNC
    
    @property
    def media_type(self) -> MediaType:
        return MediaType.VIDEO
    
    def get_supported_models(self) -> List[Dict[str, Any]]:
        return SORA2_CONFIG["models"]
    
    def _get_headers(self, content_type: str = "application/json") -> Dict[str, str]:
        api_key = get_api_key()  # 使用统一 API Key
        headers = {"Authorization": f"Bearer {api_key}"}
        if content_type:
            headers["Content-Type"] = content_type
        return headers
    

    def _get_headers_multipart(self) -> Dict[str, str]:
        """获取 multipart/form-data 请求头（不设置 Content-Type，由 requests 自动处理）"""
        api_key = get_api_key()  # 使用统一 API Key
        return {"Authorization": f"Bearer {api_key}"}
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """异步提交视频生成任务 (multipart/form-data 格式)"""
        task_id = str(uuid.uuid4())
        
        # 获取 API Key (使用统一配置)
        api_key = get_api_key()
        if not api_key:
            return self._error_result("未设置 SORA2_API_KEY 环境变量")
        
        # 从 extra_params 获取动态参数
        orientation = request.extra_params.get("orientation", "portrait")
        duration = request.extra_params.get("duration", request.duration or "10")
        quality = request.extra_params.get("quality", "sd")
        
        # 根据参数组合获取实际的 API model_id
        api_model_id = get_api_model_id(orientation, str(duration), quality)
        
        # 构建 multipart/form-data 表单数据
        # 根据 OpenAPI 规范，只需要 model 和 prompt 字段
        form_data = {
            "model": (None, api_model_id),
            "prompt": (None, request.prompt),
        }
        
        # 图生视频 (Image-to-Video) - 使用 input_reference 字段
        if request.input_image:
            # 如果是 URL，需要先下载图片
            if request.input_image.startswith(("http://", "https://")):
                try:
                    img_response = requests.get(request.input_image, timeout=30)
                    img_response.raise_for_status()
                    # 获取文件扩展名
                    content_type = img_response.headers.get("Content-Type", "image/png")
                    ext = "png" if "png" in content_type else "jpg"
                    form_data["input_reference"] = (f"image.{ext}", img_response.content, content_type)
                except Exception as e:
                    return self._error_result(f"下载输入图片失败: {e}")
            else:
                # 假设是 base64 或本地文件路径
                import base64
                try:
                    if os.path.isfile(request.input_image):
                        with open(request.input_image, "rb") as f:
                            img_data = f.read()
                        form_data["input_reference"] = ("image.png", img_data, "image/png")
                    else:
                        # 尝试解码 base64
                        img_data = base64.b64decode(request.input_image)
                        form_data["input_reference"] = ("image.png", img_data, "image/png")
                except Exception as e:
                    return self._error_result(f"处理输入图片失败: {e}")
        
        try:
            response = requests.post(
                self.API_URL,
                headers=self._get_headers_multipart(),
                files=form_data,
                timeout=300,
            )
            
            response.raise_for_status()
            data = response.json()
            
            # 根据 OpenAPI 规范，响应返回 id 字段
            video_id = data.get("id", "")
            
            if not video_id:
                return self._error_result("未获取到任务 ID")
            
            return MediaGenerationResult(
                task_id=task_id,
                request_id=video_id,
                status=TaskStatus.RUNNING,
                success=True,
                provider=self._build_provider_info(),
                model=self._build_model_info(request.model),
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
        """查询任务状态 (sora2 API)"""
        status_url = f"{self.API_URL}/{request_id}"
        
        try:
            response = requests.get(status_url, headers=self._get_headers_multipart(), timeout=60)
            response.raise_for_status()
            data = response.json()
            
            # 获取状态 (sora2: completed, failed, 或其他进行中状态)
            status = data.get("status", "").lower()
            
            if status == "completed":
                # 从响应中获取视频 URL
                video_url = data.get("video_url", "")
                
                assets = []
                if video_url:
                    assets.append(GeneratedAsset(
                        id=str(uuid.uuid4()),
                        url=video_url,
                        media_type=MediaType.VIDEO,
                        file_format="mp4",
                    ))
                
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.GENERATED,
                    success=True,
                    assets=assets,
                    provider=self._build_provider_info(),
                )
            
            elif status == "failed":
                error_data = data.get("error", {})
                error_msg = "视频生成失败"
                if isinstance(error_data, dict):
                    error_msg = error_data.get("message", error_msg)
                elif isinstance(error_data, str):
                    error_msg = error_data
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.FAILED,
                    success=False,
                    error_message=error_msg,
                )
            
            else:
                # 仍在处理中 (queued, in_progress)
                progress = data.get("progress", 0)
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.RUNNING,
                    success=True,
                    progress=progress,
                )
                
        except Exception as e:
            return self._error_result(str(e))

