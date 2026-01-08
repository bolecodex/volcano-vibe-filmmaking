# -*- coding: utf-8 -*-
"""
媒体生成供应商抽象基类

所有供应商必须实现以下核心方法：
- get_provider_info(): 返回供应商元信息
- get_supported_models(): 返回支持的模型列表
- generate(): 统一生成入口

根据 api_type 类型，供应商需要实现不同的内部方法：
- SYNC 类型：实现 _do_sync_generate()
- ASYNC 类型：实现 _do_async_submit() + _do_async_query()
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
import uuid
import time

from .models import (
    MediaGenerationRequest, MediaGenerationResult,
    GeneratedAsset, TaskStatus, ApiType, MediaType,
    ProviderInfo, ModelInfo
)


class BaseProvider(ABC):
    """
    媒体生成供应商抽象基类
    """
    
    # ========================================================================
    #                              供应商元信息
    # ========================================================================
    
    @property
    @abstractmethod
    def provider_id(self) -> str:
        """供应商唯一标识"""
        pass
    
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """供应商显示名称"""
        pass
    
    @property
    @abstractmethod
    def api_type(self) -> ApiType:
        """API 类型：SYNC 或 ASYNC"""
        pass
    
    @property
    @abstractmethod
    def media_type(self) -> MediaType:
        """媒体类型：IMAGE / VIDEO / AUDIO"""
        pass
    
    @abstractmethod
    def get_supported_models(self) -> List[Dict[str, Any]]:
        """
        返回支持的模型列表
        
        Returns:
            List[Dict]: 每个模型的配置信息
            [
                {
                    "model_id": "seedream-4.5",
                    "model_name": "即梦 4.5",
                    "is_default": True,
                    "api_type": "sync",
                    "supported_modes": ["t2i", "i2i"],
                    "quality_tier": "high",
                    "avg_time": 15,
                    "cost_per_unit": 0.02
                }
            ]
        """
        pass
    
    def get_model_config(self, model_id: str) -> Optional[Dict[str, Any]]:
        """获取指定模型的配置"""
        for model in self.get_supported_models():
            if model["model_id"] == model_id:
                return model
        return None
    
    def is_model_supported(self, model_id: str) -> bool:
        """检查是否支持指定模型"""
        return self.get_model_config(model_id) is not None
    
    # ========================================================================
    #                              统一生成入口
    # ========================================================================
    
    def generate(
        self,
        request: MediaGenerationRequest,
        wait_for_result: bool = True,
        timeout: int = 600,
        poll_interval: int = 5,
    ) -> MediaGenerationResult:
        """
        统一生成入口
        
        根据 api_type 自动选择同步或异步调用方式。
        
        Args:
            request: 生成请求
            wait_for_result: 异步 API 时是否等待结果
            timeout: 等待超时时间（秒）
            poll_interval: 轮询间隔（秒）
        
        Returns:
            MediaGenerationResult: 生成结果
        """
        # 验证模型
        if not self.is_model_supported(request.model):
            return self._error_result(
                f"模型 {request.model} 不被 {self.provider_name} 支持"
            )
        
        # 根据 API 类型调用不同方法
        if self.api_type == ApiType.SYNC:
            # 同步 API：直接调用并返回结果
            return self._do_sync_generate(request)
        else:
            # 异步 API：提交任务
            submit_result = self._do_async_submit(request)
            
            if not submit_result.success:
                return submit_result
            
            if not wait_for_result:
                # 不等待，直接返回 task_id
                return submit_result
            
            # 轮询等待结果
            return self._wait_for_completion(
                request_id=submit_result.request_id,
                timeout=timeout,
                poll_interval=poll_interval,
                initial_result=submit_result,
            )
    
    # ========================================================================
    #                              同步生成（SYNC API）
    # ========================================================================
    
    def _do_sync_generate(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """
        同步生成 - 子类实现
        
        调用同步 API，阻塞等待直到返回结果。
        适用于：Seedream 图片等快速响应的 API。
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} 是 SYNC 类型但未实现 _do_sync_generate"
        )
    
    # ========================================================================
    #                              异步生成（ASYNC API）
    # ========================================================================
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """
        异步提交 - 子类实现
        
        提交生成任务，立即返回 request_id。
        适用于：Seedance/Sora2 视频等耗时任务。
        
        Returns:
            MediaGenerationResult: 包含 request_id，status=RUNNING
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} 是 ASYNC 类型但未实现 _do_async_submit"
        )
    
    def _do_async_query(
        self, 
        request_id: str
    ) -> MediaGenerationResult:
        """
        异步查询 - 子类实现
        
        查询任务状态和结果。
        
        Args:
            request_id: 供应商返回的任务 ID
        
        Returns:
            MediaGenerationResult: 当前状态
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} 是 ASYNC 类型但未实现 _do_async_query"
        )
    
    def _wait_for_completion(
        self,
        request_id: str,
        timeout: int = 600,
        poll_interval: int = 5,
        initial_result: Optional[MediaGenerationResult] = None,
    ) -> MediaGenerationResult:
        """
        轮询等待异步任务完成
        
        Args:
            request_id: 任务 ID
            timeout: 超时时间（秒）
            poll_interval: 轮询间隔（秒）
            initial_result: 初始结果（用于保留 task_id 等信息）
        
        Returns:
            MediaGenerationResult: 最终结果
        """
        start_time = time.time()
        task_id = initial_result.task_id if initial_result else request_id
        
        while time.time() - start_time < timeout:
            result = self._do_async_query(request_id)
            result.task_id = task_id
            
            if result.status in (TaskStatus.COMPLETED, TaskStatus.GENERATED):
                result.elapsed_seconds = round(time.time() - start_time, 1)
                return result
            
            if result.status == TaskStatus.FAILED:
                return result
            
            time.sleep(poll_interval)
        
        # 超时
        return MediaGenerationResult(
            task_id=task_id,
            request_id=request_id,
            status=TaskStatus.FAILED,
            success=False,
            error_code="TIMEOUT",
            error_message=f"任务超时 ({timeout}秒)",
        )
    
    # ========================================================================
    #                              辅助方法
    # ========================================================================
    
    def _error_result(
        self, 
        message: str, 
        code: str = "PROVIDER_ERROR"
    ) -> MediaGenerationResult:
        """创建错误结果"""
        return MediaGenerationResult(
            task_id=str(uuid.uuid4()),
            status=TaskStatus.FAILED,
            success=False,
            error_code=code,
            error_message=message,
        )
    
    def _build_provider_info(self) -> ProviderInfo:
        """构建供应商信息"""
        return ProviderInfo(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
        )
    
    def _build_model_info(self, model_id: str) -> ModelInfo:
        """构建模型信息"""
        config = self.get_model_config(model_id)
        return ModelInfo(
            model_id=model_id,
            model_name=config.get("model_name", model_id) if config else model_id,
            quality_tier=config.get("quality_tier", "standard") if config else "standard",
        )

