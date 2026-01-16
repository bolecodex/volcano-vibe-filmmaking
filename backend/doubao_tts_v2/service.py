# -*- coding: utf-8 -*-
"""
豆包语音合成服务 (V3 接口)

提供同步和异步的 TTS 合成功能。
使用 V3 HTTP 单向流式接口。
"""

import os
import uuid
import json
import base64
import logging
import tempfile
from pathlib import Path
from typing import Optional, Union

import httpx

from .models import TTSConfig, TTSResult, AudioEncoding
from .config import DOUBAO_TTS_APP_ID, DOUBAO_TTS_ACCESS_TOKEN, DOUBAO_TTS_CLUSTER

logger = logging.getLogger(__name__)


class DoubaoTTSService:
    """
    豆包语音合成服务 (V3 接口)
    
    使用火山引擎 TTS V3 API 进行语音合成。
    
    示例:
        ```python
        from backend.doubao_tts_v2 import DoubaoTTSService, TTSConfig
        
        # 创建服务实例
        tts = DoubaoTTSService(
            app_id="your_app_id",
            access_token="your_access_token",
        )
        
        # 配置音色
        config = TTSConfig(voice_type="zh_female_cancan_mars_bigtts")
        
        # 合成语音
        result = tts.synthesize("你好，我是豆包语音助手。", config)
        
        if result.success:
            # 保存到文件
            with open("output.mp3", "wb") as f:
                f.write(result.audio_data)
        ```
    """
    
    # V3 API 端点
    API_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"
    
    # 资源 ID 映射
    RESOURCE_ID_MAP = {
        "tts_1.0": "seed-tts-1.0",           # 豆包语音合成模型1.0 (字符版)
        "tts_1.0_concurr": "seed-tts-1.0-concurr",  # 豆包语音合成模型1.0 (并发版)
        "tts_2.0": "seed-tts-2.0",           # 豆包语音合成模型2.0
        "icl_1.0": "seed-icl-1.0",           # 声音复刻1.0 (字符版)
        "icl_1.0_concurr": "seed-icl-1.0-concurr",  # 声音复刻1.0 (并发版)
        "icl_2.0": "seed-icl-2.0",           # 声音复刻2.0
    }
    
    def __init__(
        self,
        app_id: Optional[str] = None,
        access_token: Optional[str] = None,
        resource_id: str = "seed-tts-1.0",
        timeout: float = 60.0,
    ):
        """
        初始化 TTS 服务
        
        Args:
            app_id: 应用 ID，优先级: 参数 > 配置文件 > 环境变量
            access_token: 访问令牌，优先级: 参数 > 配置文件 > 环境变量
            resource_id: 资源 ID，默认 "seed-tts-1.0" (豆包语音合成模型1.0)
            timeout: 请求超时时间 (秒)
        """
        # 优先级: 参数 > 配置文件 > 环境变量
        self.app_id = app_id or DOUBAO_TTS_APP_ID or os.getenv("DOUBAO_TTS_APP_ID", "")
        self.access_token = access_token or DOUBAO_TTS_ACCESS_TOKEN or os.getenv("DOUBAO_TTS_ACCESS_TOKEN", "")
        self.resource_id = resource_id
        self.timeout = timeout
        
        if not self.app_id:
            logger.warning("未设置 app_id，请在 config.py 或环境变量 DOUBAO_TTS_APP_ID 中设置")
        if not self.access_token:
            logger.warning("未设置 access_token，请在 config.py 或环境变量 DOUBAO_TTS_ACCESS_TOKEN 中设置")
    
    def _get_headers(self, request_id: Optional[str] = None) -> dict:
        """获取 V3 请求头"""
        headers = {
            "Content-Type": "application/json",
            "X-Api-App-Id": self.app_id,
            "X-Api-Access-Key": self.access_token,
            "X-Api-Resource-Id": self.resource_id,
        }
        if request_id:
            headers["X-Api-Request-Id"] = request_id
        return headers
    
    def _build_request_payload(
        self,
        text: str,
        config: TTSConfig,
        context_texts: Optional[list[str]] = None,
    ) -> dict:
        """
        构建 V3 请求体
        
        Args:
            text: 要合成的文本
            config: TTS 配置
        
        Returns:
            请求体字典
        """
        # 音频参数
        audio_params = {
            "format": config.encoding.value if isinstance(config.encoding, AudioEncoding) else config.encoding,
            "sample_rate": config.sample_rate,
        }
        
        # 语速转换: speed_ratio [0.1, 2.0] -> speech_rate [-50, 100]
        # 1.0 = 0, 2.0 = 100, 0.5 = -50
        speech_rate = int((config.speed_ratio - 1.0) * 100)
        speech_rate = max(-50, min(100, speech_rate))
        audio_params["speech_rate"] = speech_rate
        
        # 音量转换: loudness_ratio [0.5, 2.0] -> loudness_rate [-50, 100]
        loudness_rate = int((config.loudness_ratio - 1.0) * 100)
        loudness_rate = max(-50, min(100, loudness_rate))
        audio_params["loudness_rate"] = loudness_rate
        
        # 情感设置
        if config.enable_emotion and config.emotion:
            audio_params["emotion"] = config.emotion
            if config.emotion_scale:
                audio_params["emotion_scale"] = config.emotion_scale
        
        # 构建请求体
        payload = {
            "user": {
                "uid": "novel_split_user",
            },
            "req_params": {
                "text": text,
                "speaker": config.voice_type,
                "audio_params": audio_params,
            },
        }
        
        # 附加参数
        additions = {}
        
        # 语种设置
        if config.explicit_language:
            additions["explicit_language"] = config.explicit_language

        # 上下文信息
        if context_texts:
            additions["context_texts"] = context_texts
        
        # 模型版本
        if config.model:
            payload["req_params"]["model"] = config.model
        
        if additions:
            payload["req_params"]["additions"] = json.dumps(additions)
        
        return payload
    
    def synthesize(
        self,
        text: str,
        config: TTSConfig,
        output_path: Optional[str] = None,
        context_texts: Optional[list[str]] = None,
    ) -> TTSResult:
        """
        同步合成语音 (V3 流式接口)
        
        Args:
            text: 要合成的文本
            config: TTS 配置
            output_path: 输出文件路径 (可选)，如果指定则保存音频到文件
        
        Returns:
            TTSResult: 合成结果
        """
        req_id = str(uuid.uuid4())
        
        # 构建请求
        payload = self._build_request_payload(text, config, context_texts=context_texts)
        
        logger.info(f"🔊 开始合成语音: reqid={req_id[:8]}..., resource_id={self.resource_id}, voice={config.voice_type}")
        logger.info(f"🔊 合成文本: {text[:100]}...")
        if context_texts:
            logger.info(f"🔊 上下文: {context_texts[0][:100] if context_texts else '(无)'}...")
        
        try:
            # 使用流式请求
            with httpx.Client(timeout=self.timeout) as client:
                with client.stream(
                    "POST",
                    self.API_URL,
                    headers=self._get_headers(req_id),
                    json=payload,
                ) as response:
                    # 获取 logid 用于问题追踪
                    log_id = response.headers.get("X-Tt-Logid", "")
                    
                    # 检查 HTTP 状态
                    if response.status_code != 200:
                        error_text = response.read().decode("utf-8", errors="ignore")
                        logger.error(f"🔊 HTTP 错误: status={response.status_code}, body={error_text[:200]}")
                        return TTSResult.from_error(
                            response.status_code,
                            f"HTTP {response.status_code}: {error_text[:200]}",
                            req_id,
                        )
                    
                    # 收集所有音频数据
                    audio_chunks = []
                    last_error = None
                    
                    for line in response.iter_lines():
                        if not line:
                            continue
                        
                        try:
                            data = json.loads(line)
                            code = data.get("code", 0)
                            message = data.get("message", "")
                            
                            # 成功结束标记
                            if code == 20000000:
                                logger.debug(f"🔊 合成结束: {message}")
                                break
                            
                            # 错误处理
                            if code != 0:
                                last_error = (code, message)
                                logger.error(f"🔊 合成错误: code={code}, message={message}")
                                break
                            
                            # 获取音频数据
                            audio_base64 = data.get("data")
                            if audio_base64:
                                audio_chunk = base64.b64decode(audio_base64)
                                audio_chunks.append(audio_chunk)
                                
                        except json.JSONDecodeError as e:
                            logger.warning(f"🔊 JSON 解析警告: {e}, line={line[:100]}")
                            continue
                    
                    # 检查是否有错误
                    if last_error:
                        return TTSResult.from_error(last_error[0], last_error[1], req_id)
                    
                    # 合并音频数据
                    if not audio_chunks:
                        logger.error(f"🔊 未收到音频数据: reqid={req_id}")
                        return TTSResult.from_error(-1, "未收到音频数据", req_id)
                    
                    audio_data = b"".join(audio_chunks)
                    
                    logger.info(f"🔊 合成成功: reqid={req_id[:8]}..., size={len(audio_data)} bytes, chunks={len(audio_chunks)}")
                    
                    # 保存到文件
                    saved_path = None
                    if output_path:
                        saved_path = self._save_audio(audio_data, output_path, config.encoding)
                    
                    return TTSResult.from_success(
                        audio_data=audio_data,
                        request_id=req_id,
                        audio_path=saved_path,
                    )
                
        except httpx.TimeoutException:
            logger.error(f"🔊 请求超时: reqid={req_id}")
            return TTSResult.from_error(-1, "请求超时", req_id)
        except httpx.HTTPError as e:
            logger.error(f"🔊 HTTP 错误: {e}")
            return TTSResult.from_error(-1, f"HTTP 错误: {str(e)}", req_id)
        except Exception as e:
            logger.error(f"🔊 未知错误: {e}")
            return TTSResult.from_error(-1, f"未知错误: {str(e)}", req_id)
    
    async def synthesize_async(
        self,
        text: str,
        config: TTSConfig,
        output_path: Optional[str] = None,
    ) -> TTSResult:
        """
        异步合成语音 (V3 流式接口)
        
        Args:
            text: 要合成的文本
            config: TTS 配置
            output_path: 输出文件路径 (可选)
        
        Returns:
            TTSResult: 合成结果
        """
        req_id = str(uuid.uuid4())
        payload = self._build_request_payload(text, config)
        
        logger.info(f"🔊 [异步] 开始合成: reqid={req_id[:8]}..., voice={config.voice_type}")
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream(
                    "POST",
                    self.API_URL,
                    headers=self._get_headers(req_id),
                    json=payload,
                ) as response:
                    log_id = response.headers.get("X-Tt-Logid", "")
                    
                    if response.status_code != 200:
                        error_text = (await response.aread()).decode("utf-8", errors="ignore")
                        return TTSResult.from_error(
                            response.status_code,
                            f"HTTP {response.status_code}: {error_text[:200]}",
                            req_id,
                        )
                    
                    audio_chunks = []
                    last_error = None
                    
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        
                        try:
                            data = json.loads(line)
                            code = data.get("code", 0)
                            message = data.get("message", "")
                            
                            if code == 20000000:
                                break
                            
                            if code != 0:
                                last_error = (code, message)
                                break
                            
                            audio_base64 = data.get("data")
                            if audio_base64:
                                audio_chunk = base64.b64decode(audio_base64)
                                audio_chunks.append(audio_chunk)
                                
                        except json.JSONDecodeError:
                            continue
                    
                    if last_error:
                        return TTSResult.from_error(last_error[0], last_error[1], req_id)
                    
                    if not audio_chunks:
                        return TTSResult.from_error(-1, "未收到音频数据", req_id)
                    
                    audio_data = b"".join(audio_chunks)
                    
                    logger.info(f"🔊 [异步] 合成成功: reqid={req_id[:8]}..., size={len(audio_data)} bytes")
                    
                    saved_path = None
                    if output_path:
                        saved_path = self._save_audio(audio_data, output_path, config.encoding)
                    
                    return TTSResult.from_success(
                        audio_data=audio_data,
                        request_id=req_id,
                        audio_path=saved_path,
                    )
                
        except httpx.TimeoutException:
            return TTSResult.from_error(-1, "请求超时", req_id)
        except httpx.HTTPError as e:
            return TTSResult.from_error(-1, f"HTTP 错误: {str(e)}", req_id)
        except Exception as e:
            return TTSResult.from_error(-1, f"未知错误: {str(e)}", req_id)
    
    def _save_audio(
        self,
        audio_data: bytes,
        output_path: str,
        encoding: AudioEncoding,
    ) -> str:
        """
        保存音频到文件
        
        Args:
            audio_data: 音频二进制数据
            output_path: 输出路径
            encoding: 音频编码格式
        
        Returns:
            实际保存的文件路径
        """
        path = Path(output_path)
        
        # 确保目录存在
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # 添加正确的扩展名
        ext_map = {
            AudioEncoding.MP3: ".mp3",
            AudioEncoding.WAV: ".wav",
            AudioEncoding.PCM: ".pcm",
            AudioEncoding.OGG_OPUS: ".ogg",
        }
        expected_ext = ext_map.get(encoding, ".mp3")
        
        if not path.suffix or path.suffix.lower() != expected_ext:
            path = path.with_suffix(expected_ext)
        
        with open(path, "wb") as f:
            f.write(audio_data)
        
        logger.info(f"🔊 音频已保存: {path}")
        return str(path)
    
    def synthesize_to_file(
        self,
        text: str,
        config: TTSConfig,
        output_dir: Optional[str] = None,
        filename: Optional[str] = None,
    ) -> TTSResult:
        """
        合成语音并保存到文件的便捷方法
        
        Args:
            text: 要合成的文本
            config: TTS 配置
            output_dir: 输出目录，默认使用临时目录
            filename: 文件名 (不含扩展名)，默认使用 UUID
        
        Returns:
            TTSResult: 合成结果，audio_path 包含文件路径
        """
        # 确定输出目录
        if output_dir:
            out_dir = Path(output_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
        else:
            out_dir = Path(tempfile.gettempdir()) / "doubao_tts"
            out_dir.mkdir(parents=True, exist_ok=True)
        
        # 确定文件名
        name = filename or str(uuid.uuid4())[:8]
        
        # 根据编码确定扩展名
        ext_map = {
            AudioEncoding.MP3: ".mp3",
            AudioEncoding.WAV: ".wav",
            AudioEncoding.PCM: ".pcm",
            AudioEncoding.OGG_OPUS: ".ogg",
        }
        ext = ext_map.get(config.encoding, ".mp3")
        
        output_path = str(out_dir / f"{name}{ext}")
        
        return self.synthesize(text, config, output_path=output_path)


# 便捷函数
def quick_synthesize(
    text: str,
    voice_type: str,
    output_path: Optional[str] = None,
    app_id: Optional[str] = None,
    access_token: Optional[str] = None,
    speed_ratio: float = 1.0,
    encoding: str = "mp3",
) -> TTSResult:
    """
    快速合成语音的便捷函数
    
    Args:
        text: 要合成的文本
        voice_type: 音色类型
        output_path: 输出文件路径 (可选)
        app_id: 应用 ID (可选，默认从配置读取)
        access_token: 访问令牌 (可选，默认从配置读取)
        speed_ratio: 语速，默认 1.0
        encoding: 音频格式，默认 "mp3"
    
    Returns:
        TTSResult: 合成结果
    
    Example:
        ```python
        from backend.doubao_tts_v2 import quick_synthesize
        
        result = quick_synthesize(
            text="你好，世界！",
            voice_type="zh_female_cancan_mars_bigtts",
            output_path="hello.mp3",
        )
        
        if result.success:
            print(f"音频已保存到: {result.audio_path}")
        ```
    """
    service = DoubaoTTSService(app_id=app_id, access_token=access_token)
    
    config = TTSConfig(
        voice_type=voice_type,
        encoding=AudioEncoding(encoding) if isinstance(encoding, str) else encoding,
        speed_ratio=speed_ratio,
    )
    
    return service.synthesize(text, config, output_path=output_path)
