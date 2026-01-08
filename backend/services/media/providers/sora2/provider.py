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
from pathlib import Path

from ...base_provider import BaseProvider
from ...models import (
    MediaGenerationRequest, MediaGenerationResult,
    GeneratedAsset, TaskStatus, ApiType, MediaType
)
from .config import SORA2_CONFIG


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
        api_key = os.environ.get(self.API_KEY_ENV, "")
        headers = {"Authorization": f"Bearer {api_key}"}
        if content_type:
            headers["Content-Type"] = content_type
        return headers
    
    def _is_local_path(self, path: str) -> bool:
        """判断是否为本地文件路径"""
        if not path:
            return False
        if path.startswith("http://") or path.startswith("https://"):
            return False
        return True
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """异步提交视频生成任务"""
        task_id = str(uuid.uuid4())
        
        api_key = os.environ.get(self.API_KEY_ENV, "")
        if not api_key:
            return self._error_result(f"未设置 {self.API_KEY_ENV} 环境变量")
        
        # 构建基础请求
        payload = {
            "prompt": request.prompt,
            "model": request.model,
        }
        
        # 风格参数
        style = request.extra_params.get("style", "")
        if style:
            payload["style"] = style
        
        # 故事板模式
        if request.extra_params.get("storyboard"):
            payload["storyboard"] = True
        
        # 删除首帧
        if request.extra_params.get("trim"):
            payload["trim"] = True
        
        try:
            # 判断是否有本地图片
            if request.input_image and self._is_local_path(request.input_image):
                # 本地文件 - 使用 form-data
                path = Path(request.input_image)
                if not path.exists():
                    return self._error_result(f"文件不存在: {request.input_image}")
                
                form_data = {
                    "prompt": request.prompt,
                    "model": request.model,
                }
                if style:
                    form_data["style"] = style
                if request.extra_params.get("storyboard"):
                    form_data["storyboard"] = "true"
                if request.extra_params.get("trim"):
                    form_data["trim"] = "true"
                
                headers = {"Authorization": f"Bearer {api_key}"}
                with open(path, "rb") as f:
                    files = {"input_reference": (path.name, f, "image/png")}
                    response = requests.post(
                        self.API_URL,
                        headers=headers,
                        data=form_data,
                        files=files,
                        timeout=300,
                    )
            else:
                # URL 或纯文本 - 使用 JSON
                if request.input_image:
                    payload["image_url"] = request.input_image
                
                response = requests.post(
                    self.API_URL,
                    headers=self._get_headers(),
                    json=payload,
                    timeout=300,
                )
            
            response.raise_for_status()
            data = response.json()
            
            # 提取任务 ID
            video_id = ""
            if "data" in data:
                video_id = data["data"].get("id", "") or data["data"].get("task_id", "")
            elif "id" in data:
                video_id = data["id"]
            elif "task_id" in data:
                video_id = data["task_id"]
            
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
        """查询任务状态"""
        url = f"{self.API_URL}/{request_id}"
        
        try:
            response = requests.get(url, headers=self._get_headers(""), timeout=60)
            response.raise_for_status()
            data = response.json()
            
            # 获取状态 - 兼容多种响应格式
            status = ""
            if "status" in data:
                status = data["status"].lower()
            elif "data" in data and "status" in data["data"]:
                status = data["data"]["status"].lower()
            
            if status in ("completed", "succeeded", "success"):
                # 提取视频 URL
                video_url = ""
                if "data" in data:
                    video_url = data["data"].get("url", "") or data["data"].get("video_url", "")
                elif "url" in data:
                    video_url = data["url"]
                elif "video_url" in data:
                    video_url = data["video_url"]
                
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
            
            elif status in ("failed", "error"):
                error_msg = data.get("error", "") or data.get("message", "任务失败")
                if "data" in data:
                    error_msg = data["data"].get("error", "") or error_msg
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.FAILED,
                    success=False,
                    error_message=error_msg,
                )
            
            else:
                # 仍在处理中
                progress = data.get("progress", 0)
                if "data" in data:
                    progress = data["data"].get("progress", 0)
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.RUNNING,
                    success=True,
                    progress=progress,
                )
                
        except Exception as e:
            return self._error_result(str(e))

