# -*- coding: utf-8 -*-
"""
媒体处理器基类

定义统一的处理结果模型和处理器抽象基类。
所有图片/视频处理器都继承此基类。
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
from pathlib import Path
from pydantic import BaseModel, Field
from datetime import datetime
import uuid


# ============================================================================
#                              数据模型
# ============================================================================


class ProcessingResult(BaseModel):
    """
    媒体处理结果
    
    所有处理操作的统一返回格式
    """
    success: bool = Field(..., description="是否成功")
    output_path: Optional[str] = Field(None, description="输出文件路径")
    error_message: Optional[str] = Field(None, description="错误信息")
    error_code: Optional[str] = Field(None, description="错误代码")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="额外元数据")
    elapsed_ms: Optional[float] = Field(None, description="处理耗时(毫秒)")
    
    @classmethod
    def ok(
        cls,
        output_path: str,
        metadata: Optional[Dict[str, Any]] = None,
        elapsed_ms: Optional[float] = None
    ) -> "ProcessingResult":
        """创建成功结果"""
        return cls(
            success=True,
            output_path=output_path,
            metadata=metadata or {},
            elapsed_ms=elapsed_ms
        )
    
    @classmethod
    def error(
        cls,
        message: str,
        code: str = "PROCESSING_ERROR"
    ) -> "ProcessingResult":
        """创建错误结果"""
        return cls(
            success=False,
            error_message=message,
            error_code=code
        )


class MediaInfo(BaseModel):
    """
    媒体文件信息
    
    通用的媒体文件元数据
    """
    path: str = Field(..., description="文件路径")
    format: Optional[str] = Field(None, description="文件格式")
    size_bytes: Optional[int] = Field(None, description="文件大小(字节)")
    
    # 尺寸信息
    width: Optional[int] = Field(None, description="宽度(像素)")
    height: Optional[int] = Field(None, description="高度(像素)")
    
    # 视频/音频特有
    duration_seconds: Optional[float] = Field(None, description="时长(秒)")
    fps: Optional[float] = Field(None, description="帧率")
    bitrate: Optional[int] = Field(None, description="比特率")
    
    # 音频信息
    has_audio: Optional[bool] = Field(None, description="是否包含音频")
    audio_codec: Optional[str] = Field(None, description="音频编码")
    video_codec: Optional[str] = Field(None, description="视频编码")
    
    # 其他
    created_at: Optional[datetime] = Field(None, description="创建时间")


class ImageInfo(MediaInfo):
    """图片文件信息"""
    mode: Optional[str] = Field(None, description="色彩模式 (RGB/RGBA/L)")
    is_animated: bool = Field(False, description="是否是动图")
    frame_count: int = Field(1, description="帧数")


class VideoInfo(MediaInfo):
    """视频文件信息"""
    frame_count: Optional[int] = Field(None, description="总帧数")
    audio_channels: Optional[int] = Field(None, description="音频通道数")
    audio_sample_rate: Optional[int] = Field(None, description="音频采样率")


# ============================================================================
#                              处理器基类
# ============================================================================


class BaseProcessor(ABC):
    """
    媒体处理器抽象基类
    
    所有处理器（图片/视频）都继承此类，
    获得通用的文件管理和错误处理能力。
    """
    
    def __init__(
        self,
        output_dir: str = "output/processed",
        temp_dir: str = "output/temp"
    ):
        """
        初始化处理器
        
        Args:
            output_dir: 输出文件目录
            temp_dir: 临时文件目录
        """
        self.output_dir = Path(output_dir)
        self.temp_dir = Path(temp_dir)
        
        # 确保目录存在
        self._ensure_dir(self.output_dir)
        self._ensure_dir(self.temp_dir)
    
    # ========================================================================
    #                           通用工具方法
    # ========================================================================
    
    def _ensure_dir(self, path: Path) -> None:
        """确保目录存在"""
        path.mkdir(parents=True, exist_ok=True)
    
    def _validate_input(self, input_path: str) -> Optional[str]:
        """
        验证输入文件
        
        Args:
            input_path: 输入文件路径
            
        Returns:
            错误信息，如果验证通过返回 None
        """
        path = Path(input_path)
        
        if not path.exists():
            return f"输入文件不存在: {input_path}"
        
        if not path.is_file():
            return f"输入路径不是文件: {input_path}"
        
        return None
    
    def _generate_output_path(
        self,
        suffix: str,
        ext: str,
        subdir: Optional[str] = None
    ) -> Path:
        """
        生成唯一的输出文件路径
        
        Args:
            suffix: 文件名后缀标识
            ext: 文件扩展名 (不含点号)
            subdir: 子目录名
            
        Returns:
            唯一的输出路径
        """
        base_dir = self.output_dir
        if subdir:
            base_dir = base_dir / subdir
            self._ensure_dir(base_dir)
        
        unique_id = uuid.uuid4().hex[:8]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{unique_id}_{suffix}.{ext}"
        
        return base_dir / filename
    
    def _generate_temp_path(self, ext: str) -> Path:
        """生成临时文件路径"""
        unique_id = uuid.uuid4().hex[:12]
        return self.temp_dir / f"temp_{unique_id}.{ext}"
    
    def _get_file_size(self, path: str) -> int:
        """获取文件大小（字节）"""
        return Path(path).stat().st_size
    
    def _get_file_ext(self, path: str) -> str:
        """获取文件扩展名（不含点号，小写）"""
        return Path(path).suffix.lstrip(".").lower()
    
    # ========================================================================
    #                           抽象方法
    # ========================================================================
    
    @property
    @abstractmethod
    def supported_formats(self) -> List[str]:
        """支持的文件格式列表"""
        pass
    
    @abstractmethod
    def get_info(self, input_path: str) -> ProcessingResult:
        """
        获取媒体文件信息
        
        Args:
            input_path: 输入文件路径
            
        Returns:
            ProcessingResult，metadata 中包含文件信息
        """
        pass
    
    def is_format_supported(self, input_path: str) -> bool:
        """检查文件格式是否支持"""
        ext = self._get_file_ext(input_path)
        return ext in self.supported_formats
