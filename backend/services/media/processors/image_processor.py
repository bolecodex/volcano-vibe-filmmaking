# -*- coding: utf-8 -*-
"""
图片处理器

基于 Pillow 实现图片处理功能：
- resize: 调整尺寸
- crop: 裁剪区域
- convert_format: 格式转换
- get_info: 获取图片信息

依赖：
    pip install Pillow>=10.0.0
"""

from typing import List, Optional, Tuple
from pathlib import Path
import time

from PIL import Image

from .base_processor import (
    BaseProcessor, 
    ProcessingResult, 
    ImageInfo
)


class ImageProcessor(BaseProcessor):
    """
    图片处理器
    
    提供常用的图片处理功能，所有方法返回 ProcessingResult。
    
    Example:
        processor = ImageProcessor()
        
        # 调整尺寸
        result = processor.resize("input.jpg", 800, 600)
        if result.success:
            print(f"输出: {result.output_path}")
        
        # 裁剪
        result = processor.crop("input.jpg", x=100, y=100, width=400, height=300)
        
        # 格式转换
        result = processor.convert_format("input.jpg", "png")
    """
    
    # 支持的图片格式
    SUPPORTED_FORMATS = [
        "jpg", "jpeg", "png", "webp", "gif", "bmp", "tiff", "ico"
    ]
    
    def __init__(
        self,
        output_dir: str = "output/processed/images",
        temp_dir: str = "output/temp"
    ):
        super().__init__(output_dir, temp_dir)
    
    @property
    def supported_formats(self) -> List[str]:
        return self.SUPPORTED_FORMATS
    
    # ========================================================================
    #                           获取信息
    # ========================================================================
    
    def get_info(self, input_path: str) -> ProcessingResult:
        """
        获取图片文件信息
        
        Args:
            input_path: 图片文件路径
            
        Returns:
            ProcessingResult，metadata 中包含 ImageInfo
        """
        # 验证输入
        error = self._validate_input(input_path)
        if error:
            return ProcessingResult.error(error, "INPUT_ERROR")
        
        try:
            with Image.open(input_path) as img:
                # 检查是否是动图
                is_animated = getattr(img, "is_animated", False)
                frame_count = getattr(img, "n_frames", 1)
                
                info = ImageInfo(
                    path=input_path,
                    format=img.format,
                    size_bytes=self._get_file_size(input_path),
                    width=img.width,
                    height=img.height,
                    mode=img.mode,
                    is_animated=is_animated,
                    frame_count=frame_count
                )
                
                return ProcessingResult.ok(
                    output_path=input_path,
                    metadata=info.model_dump()
                )
        
        except Exception as e:
            return ProcessingResult.error(f"读取图片信息失败: {e}", "READ_ERROR")
    
    # ========================================================================
    #                           调整尺寸
    # ========================================================================
    
    def resize(
        self,
        input_path: str,
        width: int,
        height: int,
        keep_aspect: bool = True,
        resample: int = Image.Resampling.LANCZOS
    ) -> ProcessingResult:
        """
        调整图片尺寸
        
        Args:
            input_path: 输入图片路径
            width: 目标宽度
            height: 目标高度
            keep_aspect: 是否保持宽高比 (True 时使用 thumbnail)
            resample: 重采样算法
            
        Returns:
            ProcessingResult
        """
        # 验证输入
        error = self._validate_input(input_path)
        if error:
            return ProcessingResult.error(error, "INPUT_ERROR")
        
        start_time = time.time()
        
        try:
            with Image.open(input_path) as img:
                original_size = (img.width, img.height)
                
                if keep_aspect:
                    # thumbnail 会保持宽高比，在指定尺寸内缩放
                    img_copy = img.copy()
                    img_copy.thumbnail((width, height), resample)
                    result_img = img_copy
                else:
                    # resize 会强制拉伸到指定尺寸
                    result_img = img.resize((width, height), resample)
                
                # 生成输出路径
                ext = self._get_file_ext(input_path)
                output_path = self._generate_output_path("resized", ext)
                
                # 保存
                self._save_image(result_img, output_path, img.format)
                
                elapsed_ms = (time.time() - start_time) * 1000
                
                return ProcessingResult.ok(
                    output_path=str(output_path),
                    metadata={
                        "original_size": original_size,
                        "new_size": (result_img.width, result_img.height),
                        "keep_aspect": keep_aspect
                    },
                    elapsed_ms=round(elapsed_ms, 2)
                )
        
        except Exception as e:
            return ProcessingResult.error(f"调整尺寸失败: {e}", "RESIZE_ERROR")
    
    # ========================================================================
    #                           裁剪
    # ========================================================================
    
    def crop(
        self,
        input_path: str,
        x: int,
        y: int,
        width: int,
        height: int
    ) -> ProcessingResult:
        """
        裁剪图片区域
        
        Args:
            input_path: 输入图片路径
            x: 左上角 X 坐标
            y: 左上角 Y 坐标
            width: 裁剪宽度
            height: 裁剪高度
            
        Returns:
            ProcessingResult
        """
        # 验证输入
        error = self._validate_input(input_path)
        if error:
            return ProcessingResult.error(error, "INPUT_ERROR")
        
        start_time = time.time()
        
        try:
            with Image.open(input_path) as img:
                # 验证裁剪区域
                if x < 0 or y < 0:
                    return ProcessingResult.error(
                        "裁剪坐标不能为负数", "INVALID_PARAMS"
                    )
                
                if x + width > img.width or y + height > img.height:
                    return ProcessingResult.error(
                        f"裁剪区域超出图片范围。图片尺寸: {img.width}x{img.height}",
                        "INVALID_PARAMS"
                    )
                
                # 裁剪 (left, upper, right, lower)
                box = (x, y, x + width, y + height)
                cropped = img.crop(box)
                
                # 生成输出路径
                ext = self._get_file_ext(input_path)
                output_path = self._generate_output_path("cropped", ext)
                
                # 保存
                self._save_image(cropped, output_path, img.format)
                
                elapsed_ms = (time.time() - start_time) * 1000
                
                return ProcessingResult.ok(
                    output_path=str(output_path),
                    metadata={
                        "original_size": (img.width, img.height),
                        "crop_box": {"x": x, "y": y, "width": width, "height": height},
                        "new_size": (cropped.width, cropped.height)
                    },
                    elapsed_ms=round(elapsed_ms, 2)
                )
        
        except Exception as e:
            return ProcessingResult.error(f"裁剪失败: {e}", "CROP_ERROR")
    
    # ========================================================================
    #                           格式转换
    # ========================================================================
    
    def convert_format(
        self,
        input_path: str,
        target_format: str,
        quality: int = 95
    ) -> ProcessingResult:
        """
        转换图片格式
        
        Args:
            input_path: 输入图片路径
            target_format: 目标格式 (jpg, png, webp 等)
            quality: JPEG/WebP 质量 (1-100)
            
        Returns:
            ProcessingResult
        """
        # 验证输入
        error = self._validate_input(input_path)
        if error:
            return ProcessingResult.error(error, "INPUT_ERROR")
        
        # 标准化目标格式
        target_format = target_format.lower().strip(".")
        if target_format == "jpg":
            target_format = "jpeg"
        
        if target_format not in ["jpeg", "png", "webp", "gif", "bmp"]:
            return ProcessingResult.error(
                f"不支持的目标格式: {target_format}", "INVALID_FORMAT"
            )
        
        start_time = time.time()
        
        try:
            with Image.open(input_path) as img:
                # 处理色彩模式
                if target_format == "jpeg" and img.mode in ("RGBA", "P"):
                    # JPEG 不支持透明通道
                    img = img.convert("RGB")
                elif target_format == "png" and img.mode == "P":
                    img = img.convert("RGBA")
                
                # 生成输出路径
                ext = "jpg" if target_format == "jpeg" else target_format
                output_path = self._generate_output_path("converted", ext)
                
                # 保存
                save_kwargs = {}
                if target_format in ("jpeg", "webp"):
                    save_kwargs["quality"] = quality
                if target_format == "png":
                    save_kwargs["optimize"] = True
                
                img.save(output_path, format=target_format.upper(), **save_kwargs)
                
                elapsed_ms = (time.time() - start_time) * 1000
                
                return ProcessingResult.ok(
                    output_path=str(output_path),
                    metadata={
                        "original_format": self._get_file_ext(input_path),
                        "target_format": target_format,
                        "quality": quality if target_format in ("jpeg", "webp") else None
                    },
                    elapsed_ms=round(elapsed_ms, 2)
                )
        
        except Exception as e:
            return ProcessingResult.error(f"格式转换失败: {e}", "CONVERT_ERROR")
    
    # ========================================================================
    #                           辅助方法
    # ========================================================================
    
    def _save_image(
        self,
        img: Image.Image,
        output_path: Path,
        original_format: Optional[str] = None
    ) -> None:
        """
        保存图片（保持原格式）
        
        Args:
            img: PIL Image 对象
            output_path: 输出路径
            original_format: 原始格式
        """
        ext = output_path.suffix.lower().lstrip(".")
        
        # 确定保存格式
        if ext in ("jpg", "jpeg"):
            save_format = "JPEG"
            # JPEG 需要 RGB 模式
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
        elif ext == "png":
            save_format = "PNG"
        elif ext == "webp":
            save_format = "WEBP"
        elif ext == "gif":
            save_format = "GIF"
        else:
            save_format = original_format or "PNG"
        
        img.save(output_path, format=save_format)
