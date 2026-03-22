# -*- coding: utf-8 -*-
"""
Seedance 视频生成供应商实现 (火山引擎方舟 Ark API)

支持两个版本：
- Seedance 1.5 Pro: 使用 prompt 附加参数 (--ratio / --dur)
- Seedance 2.0: 使用标准 API 参数, 支持多模态参考/视频编辑/延长/有声视频/联网搜索

API:
- 创建任务: POST /api/v3/contents/generations/tasks
- 查询任务: GET /api/v3/contents/generations/tasks/{id}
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
from .config import (
    SEEDANCE_CONFIG, ARK_VIDEO_MODEL_MAPPING,
    SEEDANCE_2_API_KEY, SEEDANCE_2_MODELS,
)
from core.config.api_config import get_api_key, get_api_base_url

logger = logging.getLogger(__name__)


class SeedanceProvider(BaseProvider):
    """
    Seedance 视频生成供应商 (方舟 Ark API)

    同时支持 Seedance 1.5 Pro 和 Seedance 2.0 两个版本。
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

    # ========================================================================
    #                          API 配置
    # ========================================================================

    def _is_v2_model(self, model_id: str) -> bool:
        return model_id in SEEDANCE_2_MODELS

    def _get_headers(self, model_id: str = "") -> Dict[str, str]:
        if self._is_v2_model(model_id):
            api_key = SEEDANCE_2_API_KEY
        else:
            api_key = get_api_key()
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    def _get_tasks_url(self) -> str:
        base_url = get_api_base_url()
        return f"{base_url}/contents/generations/tasks"

    def _get_ark_model(self, model_id: str) -> str:
        return ARK_VIDEO_MODEL_MAPPING.get(model_id, ARK_VIDEO_MODEL_MAPPING.get("seedance-1.5-pro"))

    # ========================================================================
    #                          图片处理辅助方法
    # ========================================================================

    def _is_absolute_path(self, path: str) -> bool:
        if not path:
            return False
        if "://" in path:
            return False
        return Path(path).is_absolute()

    def _is_local_url(self, url: str) -> bool:
        if not url:
            return False
        parsed = urlparse(url)
        return parsed.hostname in ("127.0.0.1", "localhost") or parsed.netloc.startswith("127.0.0.1:")

    def _local_url_to_file_path(self, url: str) -> Optional[Path]:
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

    def _file_to_data_url(self, file_path: Path, media_type: str = "image") -> Optional[str]:
        if not file_path.exists():
            logger.warning(f"文件不存在: {file_path}")
            return None

        suffix = file_path.suffix.lower()
        if media_type == "image":
            mime_types = {
                ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp",
                ".tiff": "image/tiff",
            }
            mime = mime_types.get(suffix, "image/png")
        elif media_type == "audio":
            mime_types = {".wav": "audio/wav", ".mp3": "audio/mp3"}
            mime = mime_types.get(suffix, "audio/wav")
        else:
            return None

        try:
            with open(file_path, "rb") as f:
                data = f.read()
            b64 = base64.b64encode(data).decode("utf-8")
            return f"data:{mime};base64,{b64}"
        except Exception as e:
            logger.error(f"读取文件失败: {file_path}, error: {e}")
            return None

    def _convert_to_data_url(self, url_or_path: str, media_type: str = "image") -> str:
        if not url_or_path:
            return url_or_path

        if self._is_absolute_path(url_or_path):
            data_url = self._file_to_data_url(Path(url_or_path), media_type)
            if data_url:
                return data_url
            return url_or_path

        if self._is_local_url(url_or_path):
            file_path = self._local_url_to_file_path(url_or_path)
            if file_path:
                data_url = self._file_to_data_url(file_path, media_type)
                if data_url:
                    return data_url
            return url_or_path

        return url_or_path

    # ========================================================================
    #                     Seedance 2.0 请求构建
    # ========================================================================

    def _build_v2_payload(self, request: MediaGenerationRequest) -> Dict[str, Any]:
        """
        构建 Seedance 2.0 API 请求体

        支持的场景:
        - 文生视频: text only
        - 图生视频-首帧: text + 1 image (first_frame)
        - 图生视频-首尾帧: text + 2 images (first_frame + last_frame)
        - 多模态参考: text + reference_image(s) + reference_video(s) + reference_audio(s)
        - 视频编辑: text + reference_image + reference_video
        - 视频延长: text + reference_video(s)
        """
        model_config = self.get_model_config(request.model)
        default_ratio = model_config.get("default_aspect_ratio", "16:9") if model_config else "16:9"
        default_duration = model_config.get("default_duration", "5") if model_config else "5"

        ark_model = self._get_ark_model(request.model)
        content = []
        extra = request.extra_params or {}

        # --- 解析操作模式 ---
        ref_videos = extra.get("reference_videos", [])
        ref_audios = extra.get("reference_audios", [])
        ref_images = extra.get("reference_images", [])
        end_image_url = extra.get("end_image_url")
        is_multi_ref = bool(ref_videos or ref_audios or ref_images)

        # --- 添加文本 ---
        if request.prompt:
            content.append({
                "type": "text",
                "text": request.prompt,
            })

        # --- 判断图片输入模式 ---
        if is_multi_ref:
            for img_url in ref_images:
                url = self._convert_to_data_url(img_url)
                content.append({
                    "type": "image_url",
                    "image_url": {"url": url},
                    "role": "reference_image",
                })
        elif request.input_image and end_image_url:
            first_url = self._convert_to_data_url(request.input_image)
            last_url = self._convert_to_data_url(end_image_url)
            content.append({
                "type": "image_url",
                "image_url": {"url": first_url},
                "role": "first_frame",
            })
            content.append({
                "type": "image_url",
                "image_url": {"url": last_url},
                "role": "last_frame",
            })
        elif request.input_image:
            first_url = self._convert_to_data_url(request.input_image)
            content.append({
                "type": "image_url",
                "image_url": {"url": first_url},
                "role": "first_frame",
            })

        # --- 添加参考视频 ---
        for vid_url in ref_videos:
            content.append({
                "type": "video_url",
                "video_url": {"url": vid_url},
                "role": "reference_video",
            })

        # --- 添加参考音频 ---
        for aud_url in ref_audios:
            url = self._convert_to_data_url(aud_url, media_type="audio")
            content.append({
                "type": "audio_url",
                "audio_url": {"url": url},
                "role": "reference_audio",
            })

        # --- 构建顶层参数 ---
        aspect_ratio = request.aspect_ratio or default_ratio
        duration_str = request.duration or default_duration
        try:
            duration = int(duration_str)
        except (ValueError, TypeError):
            duration = 5

        generate_audio = extra.get("generate_audio", request.generate_audio)
        if generate_audio is None:
            generate_audio = True

        payload = {
            "model": ark_model,
            "content": content,
            "ratio": aspect_ratio,
            "duration": duration,
            "resolution": request.resolution or "720p",
            "generate_audio": bool(generate_audio),
            "watermark": extra.get("watermark", False),
        }

        # --- 联网搜索 ---
        if extra.get("web_search"):
            payload["tools"] = [{"type": "web_search"}]

        return payload

    # ========================================================================
    #                     Seedance 1.5 请求构建（保持兼容）
    # ========================================================================

    def _build_v1_payload(self, request: MediaGenerationRequest) -> Dict[str, Any]:
        """构建 Seedance 1.5 Pro 的请求体（prompt 附加参数风格）"""
        model_config = self.get_model_config(request.model)
        default_ratio = model_config.get("default_aspect_ratio", "16:9") if model_config else "16:9"
        default_duration = model_config.get("default_duration", "5") if model_config else "5"

        ark_model = self._get_ark_model(request.model)
        aspect_ratio = request.aspect_ratio or default_ratio
        duration = request.duration or default_duration

        prompt_text = f"{request.prompt} --ratio {aspect_ratio} --dur {duration}"

        content = []
        if request.input_image:
            image_url = self._convert_to_data_url(request.input_image)
            content.append({
                "type": "image_url",
                "image_url": {"url": image_url}
            })

        content.append({
            "type": "text",
            "text": prompt_text
        })

        return {
            "model": ark_model,
            "content": content,
        }

    # ========================================================================
    #                              核心方法
    # ========================================================================

    def _do_async_submit(
        self,
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """异步提交视频生成任务"""
        task_id = str(uuid.uuid4())

        model_id = request.model or "seedance-2.0"
        api_key_source = "seedance-2.0-key" if self._is_v2_model(model_id) else "global"

        # 验证 API Key
        headers = self._get_headers(model_id)
        if not headers.get("Authorization", "").replace("Bearer ", ""):
            return self._error_result("未设置 API Key (ARK_API_KEY)")

        # 根据版本构建 payload
        if self._is_v2_model(model_id):
            payload = self._build_v2_payload(request)
        else:
            payload = self._build_v1_payload(request)

        ark_model = payload.get("model", "")
        api_url = self._get_tasks_url()

        logger.info(f"[VIDEO] 提交视频生成: model={ark_model}, key={api_key_source}")
        logger.info(f"   API: {api_url}")
        logger.info(f"   Content 数量: {len(payload.get('content', []))}")
        if self._is_v2_model(model_id):
            logger.info(f"   ratio={payload.get('ratio')}, dur={payload.get('duration')}, "
                        f"res={payload.get('resolution')}, audio={payload.get('generate_audio')}")
            if payload.get("tools"):
                logger.info(f"   Tools: {[t['type'] for t in payload['tools']]}")
        logger.info(f"   Prompt: {request.prompt[:100]}...")

        try:
            response = requests.post(
                api_url,
                headers=headers,
                json=payload,
                timeout=60,
            )
            response.raise_for_status()
            data = response.json()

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

        Seedance 2.0 响应中包含 usage.tool_usage.web_search 字段
        """
        api_url = f"{self._get_tasks_url()}/{request_id}"

        headers = self._get_headers("seedance-2.0")

        try:
            response = requests.get(api_url, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()

            status = data.get("status", "")
            logger.debug(f"[VIDEO] 查询状态: id={request_id}, status={status}")

            if status == "succeeded":
                content = data.get("content", {})
                video_url = ""

                if isinstance(content, dict):
                    video_url = content.get("video_url", "")

                if not video_url:
                    video_url = data.get("video_url", "")

                if not video_url:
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

                # 记录 token 用量和工具使用
                usage = data.get("usage", {})
                tool_usage = usage.get("tool_usage", {})
                if tool_usage:
                    logger.info(f"[VIDEO] Tool usage: web_search={tool_usage.get('web_search', 0)}")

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
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.RUNNING,
                    success=True,
                )

        except Exception as e:
            logger.warning(f"[VIDEO] 查询失败: id={request_id}, error={e}")
            return self._error_result(str(e))
