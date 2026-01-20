# -*- coding: utf-8 -*-
"""
Veo 视频生成供应商实现

通过 sora2.pub 网关调用 Google Veo 系列模型。

特点：
- 异步 API：提交后返回 task_id，需要轮询
- 支持多种模型：veo3, veo3.1, veo3-pro, veo3.1-pro, veo3.1-components
- 支持横屏/竖屏尺寸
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
from .config import VEO_CONFIG, get_api_model_id


class VeoProvider(BaseProvider):
    """
    Veo 视频生成供应商
    
    特点：
    - 异步 API：提交后返回 task_id，需要轮询
    - 支持多种模型版本
    - 支持横屏/竖屏尺寸
    """
    
    API_URL = VEO_CONFIG["api_url"]
    API_KEY_ENV = VEO_CONFIG["api_key_env"]
    
    @property
    def provider_id(self) -> str:
        return "veo"
    
    @property
    def provider_name(self) -> str:
        return "Veo"
    
    @property
    def api_type(self) -> ApiType:
        return ApiType.ASYNC
    
    @property
    def media_type(self) -> MediaType:
        return MediaType.VIDEO
    
    def get_supported_models(self) -> List[Dict[str, Any]]:
        return VEO_CONFIG["models"]
    
    def _get_model_config(self, model_id: str) -> Dict[str, Any]:
        """获取指定模型的配置"""
        for model in VEO_CONFIG["models"]:
            if model["model_id"] == model_id:
                return model
        # 返回默认模型
        return VEO_CONFIG["models"][1]  # veo3.1
    
    def _get_headers_multipart(self) -> Dict[str, str]:
        """获取 multipart/form-data 请求头（不设置 Content-Type，由 requests 自动处理）"""
        api_key = os.environ.get(self.API_KEY_ENV, "")
        return {"Authorization": f"Bearer {api_key}"}
    
    def _load_image(self, img_source: str, idx: int = 0) -> tuple:
        """
        加载图片数据
        
        Args:
            img_source: 图片来源（URL、本地路径或 Base64）
            idx: 图片序号，用于生成文件名
            
        Returns:
            (image_data, content_type, filename) 元组
        """
        import base64
        
        if img_source.startswith(("http://", "https://")):
            # URL: 下载图片
            img_response = requests.get(img_source, timeout=30)
            img_response.raise_for_status()
            content_type = img_response.headers.get("Content-Type", "image/png")
            ext = "png" if "png" in content_type else "jpg"
            return img_response.content, content_type, f"image_{idx}.{ext}"
        elif os.path.isfile(img_source):
            # 本地文件路径
            with open(img_source, "rb") as f:
                img_data = f.read()
            # 根据扩展名判断类型
            ext = os.path.splitext(img_source)[1].lower().lstrip(".")
            content_type = f"image/{ext}" if ext in ("png", "jpg", "jpeg", "webp") else "image/png"
            return img_data, content_type, f"image_{idx}.{ext or 'png'}"
        else:
            # Base64 编码
            img_data = base64.b64decode(img_source)
            return img_data, "image/png", f"image_{idx}.png"
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """异步提交视频生成任务 (multipart/form-data 格式)"""
        task_id = str(uuid.uuid4())
        
        api_key = os.environ.get(self.API_KEY_ENV, "")
        if not api_key:
            return self._error_result(f"未设置 {self.API_KEY_ENV} 环境变量")
        
        # 获取模型配置
        model_id = request.model or "veo3.1"
        model_config = self._get_model_config(model_id)
        
        # 获取 quality 参数并映射到实际的 API model_id
        quality = request.extra_params.get("quality", model_config.get("default_quality", "standard"))
        api_model_id = get_api_model_id(model_id, quality)
        
        # 获取尺寸参数
        size = request.extra_params.get("size", model_config.get("default_size", "1600x900"))
        
        # 构建 multipart/form-data 表单数据
        form_data = {
            "model": (None, api_model_id),
            "prompt": (None, request.prompt),
        }
        
        # 添加尺寸参数（可选）
        if size:
            form_data["size"] = (None, size)
        
        # 收集所有输入图片
        # 优先使用 input_images（多图参考），其次使用 input_image + end_image（首尾帧模式）
        input_image_list = []
        if request.input_images and len(request.input_images) > 0:
            input_image_list = request.input_images
        elif request.input_image:
            input_image_list = [request.input_image]
            # ⭐ 首尾帧模式：如果有 end_image_url，添加为第二张图片
            end_image_url = request.extra_params.get("end_image_url")
            if end_image_url:
                input_image_list.append(end_image_url)
        
        # 验证图片数量限制
        max_images = model_config.get("max_input_images")
        if max_images and len(input_image_list) > max_images:
            return self._error_result(f"模型 {model_id} 最多支持 {max_images} 张图片，当前提供了 {len(input_image_list)} 张")
        
        # 处理图片并添加到 form_data（支持多张图片的 input_reference）
        if input_image_list:
            image_files = []
            for idx, img_source in enumerate(input_image_list):
                try:
                    img_data, content_type, filename = self._load_image(img_source, idx)
                    image_files.append(("input_reference", (filename, img_data, content_type)))
                except Exception as e:
                    return self._error_result(f"处理第 {idx + 1} 张图片失败: {e}")
            
            # 使用 files 参数的列表形式以支持多个同名字段
            # 将其他 form_data 也转换为列表形式
            files_list = [(k, v) for k, v in form_data.items()]
            files_list.extend(image_files)
            form_data = files_list
        
        try:
            response = requests.post(
                self.API_URL,
                headers=self._get_headers_multipart(),
                files=form_data,
                timeout=300,
            )
            
            response.raise_for_status()
            data = response.json()
            
            # 响应返回 id 字段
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
        """查询任务状态"""
        status_url = f"{self.API_URL}/{request_id}"
        
        try:
            response = requests.get(status_url, headers=self._get_headers_multipart(), timeout=60)
            response.raise_for_status()
            data = response.json()
            
            # 获取状态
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
