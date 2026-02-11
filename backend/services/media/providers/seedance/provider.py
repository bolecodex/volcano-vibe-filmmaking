# -*- coding: utf-8 -*-
"""
Seedance 视频生成供应商实现 (火山引擎方舟 Ark API)

使用方舟异步视频生成 API:
- 创建任务: POST /api/v3/contents/generations/tasks
- 查询任务: GET /api/v3/contents/generations/tasks/{id}

视频参数通过 prompt 文本中的特殊标记传递:
  --ratio 16:9  宽高比
  --dur 5       时长(秒)
  --fps 24      帧率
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
from .config import SEEDANCE_CONFIG, ARK_VIDEO_MODEL_MAPPING
from core.config.api_config import get_api_key, get_api_base_url

logger = logging.getLogger(__name__)


class SeedanceProvider(BaseProvider):
    """
    Seedance 视频生成供应商 (方舟 Ark API)
    
    使用火山引擎方舟的异步视频生成 API。
    
    创建任务:
      POST /api/v3/contents/generations/tasks
      {"model": "doubao-seedance-1-5-pro-251215", "content": [{"type": "text", "text": "prompt --ratio 16:9 --dur 5"}]}
    
    查询任务:
      GET /api/v3/contents/generations/tasks/{id}
      响应: {"status": "succeeded", "content": {"video_url": "https://..."}}
    """
    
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
        api_key = get_api_key()
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
    
    def _get_tasks_url(self) -> str:
        """获取视频生成任务 API URL"""
        base_url = get_api_base_url()
        return f"{base_url}/contents/generations/tasks"
    
    def _get_ark_model(self, model_id: str) -> str:
        """获取方舟 API 的模型名称"""
        return ARK_VIDEO_MODEL_MAPPING.get(model_id, ARK_VIDEO_MODEL_MAPPING.get("seedance-1.5-pro"))
    
    # ========================================================================
    #                          图片处理辅助方法
    # ========================================================================
    
    def _is_absolute_path(self, path: str) -> bool:
        """检测是否为绝对文件路径"""
        if not path:
            return False
        if "://" in path:
            return False
        return Path(path).is_absolute()
    
    def _is_local_url(self, url: str) -> bool:
        """检测是否为本地服务器 URL"""
        if not url:
            return False
        parsed = urlparse(url)
        return parsed.hostname in ("127.0.0.1", "localhost") or parsed.netloc.startswith("127.0.0.1:")
    
    def _local_url_to_file_path(self, url: str) -> Optional[Path]:
        """将本地 URL 转换为文件系统路径"""
        from backend.services.path_service import path_service
        parsed = urlparse(url)
        path = parsed.path
        
        if path.startswith("/static/output/"):
            relative = path[len("/static/output/"):]
            return path_service.get_output_root() / relative
        elif path.startswith("/static/data/"):
            relative = path[len("/static/data/"):]
            return path_service.get_data_dir() / relative
        return None
    
    def _file_to_data_url(self, file_path: Path) -> Optional[str]:
        """将文件转换为 base64 data URL"""
        if not file_path.exists():
            logger.warning(f"文件不存在: {file_path}")
            return None
        
        suffix = file_path.suffix.lower()
        mime_types = {
            ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".gif": "image/gif", ".webp": "image/webp",
        }
        mime_type = mime_types.get(suffix, "image/png")
        
        try:
            with open(file_path, "rb") as f:
                image_data = f.read()
            base64_data = base64.b64encode(image_data).decode("utf-8")
            return f"data:{mime_type};base64,{base64_data}"
        except Exception as e:
            logger.error(f"读取图片失败: {file_path}, error: {e}")
            return None
    
    def _convert_to_data_url(self, url_or_path: str) -> str:
        """将图片 URL 或路径转换为可用的 URL/data URL"""
        if not url_or_path:
            return url_or_path
        
        if self._is_absolute_path(url_or_path):
            file_path = Path(url_or_path)
            data_url = self._file_to_data_url(file_path)
            if data_url:
                return data_url
            return url_or_path
        
        if self._is_local_url(url_or_path):
            file_path = self._local_url_to_file_path(url_or_path)
            if file_path:
                data_url = self._file_to_data_url(file_path)
                if data_url:
                    return data_url
            return url_or_path
        
        return url_or_path
    
    # ========================================================================
    #                              核心方法
    # ========================================================================
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """
        异步提交视频生成任务
        
        方舟 API 格式:
        POST /api/v3/contents/generations/tasks
        {
            "model": "doubao-seedance-1-5-pro-251215",
            "content": [
                {"type": "text", "text": "prompt --ratio 16:9 --dur 5"}
            ]
        }
        """
        task_id = str(uuid.uuid4())
        
        api_key = get_api_key()
        if not api_key:
            return self._error_result("未设置 API Key (ARK_API_KEY)")
        
        model_id = request.model or "seedance-1.5-pro"
        ark_model = self._get_ark_model(model_id)
        
        # 获取模型配置以得到默认值
        model_config = self.get_model_config(model_id)
        default_ratio = model_config.get("default_aspect_ratio", "16:9") if model_config else "16:9"
        default_duration = model_config.get("default_duration", "5") if model_config else "5"
        
        # 构建 prompt 文本 (方舟通过 prompt 附加参数)
        prompt_text = request.prompt
        aspect_ratio = request.aspect_ratio or default_ratio
        duration = request.duration or default_duration
        
        # 添加视频参数到 prompt
        prompt_text = f"{prompt_text} --ratio {aspect_ratio} --dur {duration}"
        
        # 构建 content 数组
        content = []
        
        # 图生视频模式 - 先添加图片
        if request.input_image:
            image_url = self._convert_to_data_url(request.input_image)
            content.append({
                "type": "image_url",
                "image_url": {"url": image_url}
            })
        
        # 添加文本描述
        content.append({
            "type": "text",
            "text": prompt_text
        })
        
        payload = {
            "model": ark_model,
            "content": content,
        }
        
        api_url = self._get_tasks_url()
        logger.info(f"[VIDEO] 提交视频生成: model={ark_model}, ratio={aspect_ratio}, dur={duration}")
        logger.info(f"   API: {api_url}")
        logger.info(f"   Prompt: {request.prompt[:100]}...")
        
        try:
            response = requests.post(
                api_url,
                headers=self._get_headers(),
                json=payload,
                timeout=60,
            )
            response.raise_for_status()
            data = response.json()
            
            # 方舟返回: {"id": "cgt-xxxx"}
            request_id = data.get("id", "")
            if not request_id:
                logger.error(f"[VIDEO] 未获取到任务 ID, 响应: {data}")
                return self._error_result("未获取到任务 ID")
            
            logger.info(f"[VIDEO] 任务已提交: id={request_id}")
            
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
                error_detail = e.response.text[:500] if e.response else ""
            logger.error(f"[VIDEO] HTTP 错误: {e.response.status_code} - {error_detail}")
            return self._error_result(
                f"HTTP 错误: {e.response.status_code} - {error_detail}", 
                "HTTP_ERROR"
            )
        except Exception as e:
            logger.error(f"[VIDEO] 提交异常: {e}")
            return self._error_result(str(e))
    
    def _do_async_query(self, request_id: str) -> MediaGenerationResult:
        """
        查询视频生成任务状态
        
        方舟 API:
        GET /api/v3/contents/generations/tasks/{id}
        
        响应 (完成):
        {
            "model": "doubao-***",
            "status": "succeeded",
            "content": {"video_url": "https://..."},
            "usage": {...}
        }
        """
        api_url = f"{self._get_tasks_url()}/{request_id}"
        
        try:
            response = requests.get(api_url, headers=self._get_headers(), timeout=30)
            response.raise_for_status()
            data = response.json()
            
            status = data.get("status", "")
            logger.debug(f"[VIDEO] 查询状态: id={request_id}, status={status}")
            
            if status == "succeeded":
                # 提取视频 URL
                content = data.get("content", {})
                video_url = ""
                
                if isinstance(content, dict):
                    video_url = content.get("video_url", "")
                
                # 回退搜索
                if not video_url:
                    video_url = data.get("video_url", "")
                
                if not video_url:
                    # 递归搜索
                    def find_url(obj, depth=0):
                        if depth > 3:
                            return None
                        if isinstance(obj, str) and obj.startswith("http") and (".mp4" in obj or "video" in obj.lower()):
                            return obj
                        if isinstance(obj, dict):
                            for key, value in obj.items():
                                if key in ("url", "video_url", "video"):
                                    if isinstance(value, str) and value.startswith("http"):
                                        return value
                                r = find_url(value, depth + 1)
                                if r:
                                    return r
                        if isinstance(obj, list):
                            for item in obj:
                                r = find_url(item, depth + 1)
                                if r:
                                    return r
                        return None
                    video_url = find_url(data) or ""
                
                assets = []
                if video_url:
                    assets.append(GeneratedAsset(
                        id=str(uuid.uuid4()),
                        url=video_url,
                        media_type=MediaType.VIDEO,
                        file_format="mp4",
                    ))
                    logger.info(f"[VIDEO] 生成完成: {video_url[:80]}...")
                else:
                    logger.warning(f"[VIDEO] 任务完成但未找到视频 URL, 响应: {json.dumps(data, ensure_ascii=False)[:500]}")
                
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.GENERATED,
                    success=True,
                    assets=assets,
                    provider=self._build_provider_info(),
                )
            
            elif status == "failed":
                error_msg = data.get("error", {})
                if isinstance(error_msg, dict):
                    error_msg = error_msg.get("message", str(error_msg))
                logger.error(f"[VIDEO] 生成失败: {error_msg}")
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.FAILED,
                    success=False,
                    error_message=f"视频生成失败: {error_msg}",
                )
            
            else:
                # 仍在处理中 (running, queued, etc.)
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.RUNNING,
                    success=True,
                )
                
        except Exception as e:
            logger.warning(f"[VIDEO] 查询失败: id={request_id}, error={e}")
            return self._error_result(str(e))
