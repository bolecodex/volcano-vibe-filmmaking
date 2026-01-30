"""
缩略图服务 - 多尺寸缩略图生成与管理

提供统一的缩略图生成功能，支持多尺寸：
- blur: 8x8 像素的模糊占位图 (base64 内联)
- small: 100px 宽度，用于小卡片/列表项
- medium: 300px 宽度，用于网格卡片
- large: 600px 宽度，用于大预览

所有缩略图使用 WebP 格式以获得最佳压缩比。
"""
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass
import io
import base64
import logging

logger = logging.getLogger(__name__)


@dataclass
class ThumbnailSizes:
    """缩略图尺寸定义"""
    BLUR: int = 8       # 模糊占位图 (极小，内联 base64)
    SMALL: int = 100    # 小卡片 (88x72 分镜卡片、参考图小图)
    MEDIUM: int = 300   # 中等卡片 (角色/道具/场景网格)
    LARGE: int = 600    # 大预览 (点击展开)


# 全局尺寸配置
THUMBNAIL_SIZES = ThumbnailSizes()

# 尺寸名称映射
SIZE_NAMES = {
    'blur': THUMBNAIL_SIZES.BLUR,
    'small': THUMBNAIL_SIZES.SMALL,
    'medium': THUMBNAIL_SIZES.MEDIUM,
    'large': THUMBNAIL_SIZES.LARGE,
}

# 质量配置
QUALITY_CONFIG = {
    'blur': 50,    # 极小图，低质量足够
    'small': 70,   # 小图中等质量
    'medium': 75,  # 中图较高质量
    'large': 80,   # 大图高质量
}


@dataclass
class ThumbnailResult:
    """缩略图生成结果"""
    blur: Optional[str] = None      # base64 数据 URL
    small: Optional[str] = None     # 文件路径
    medium: Optional[str] = None    # 文件路径
    large: Optional[str] = None     # 文件路径
    
    def to_dict(self) -> Dict[str, Optional[str]]:
        """转换为字典"""
        return {
            'blur': self.blur,
            'small': self.small,
            'medium': self.medium,
            'large': self.large,
        }
    
    def has_any(self) -> bool:
        """是否生成了任何缩略图"""
        return any([self.blur, self.small, self.medium, self.large])


class ThumbnailService:
    """
    缩略图服务
    
    提供多尺寸缩略图生成功能，用于优化前端图片加载性能。
    """
    
    @staticmethod
    def generate_all(
        source_path: Path,
        output_dir: Optional[Path] = None,
        sizes: Optional[list] = None
    ) -> ThumbnailResult:
        """
        为图片生成所有尺寸的缩略图
        
        Args:
            source_path: 原图路径
            output_dir: 输出目录，默认与原图同目录
            sizes: 要生成的尺寸列表，默认全部 ['blur', 'small', 'medium', 'large']
        
        Returns:
            ThumbnailResult 包含各尺寸缩略图路径
        """
        try:
            from PIL import Image
        except ImportError:
            logger.warning("[WARN]️ PIL/Pillow 未安装，跳过缩略图生成")
            return ThumbnailResult()
        
        if not source_path.exists():
            logger.warning(f"[WARN]️ 源图片不存在: {source_path}")
            return ThumbnailResult()
        
        if output_dir is None:
            output_dir = source_path.parent
        
        if sizes is None:
            sizes = ['blur', 'small', 'medium', 'large']
        
        result = ThumbnailResult()
        stem = source_path.stem
        
        try:
            with Image.open(source_path) as img:
                # 转换为 RGB 模式（处理 RGBA/P 等模式）
                rgb_img = ThumbnailService._convert_to_rgb(img)
                original_w, original_h = rgb_img.size
                
                # 1. 生成 Blur 占位图 (8x8，base64 内联)
                if 'blur' in sizes:
                    result.blur = ThumbnailService._generate_blur(rgb_img)
                
                # 2. 生成 Small 缩略图 (100px)
                if 'small' in sizes and original_w > THUMBNAIL_SIZES.SMALL:
                    result.small = ThumbnailService._generate_sized(
                        rgb_img, output_dir, stem, 'small',
                        THUMBNAIL_SIZES.SMALL, QUALITY_CONFIG['small']
                    )
                
                # 3. 生成 Medium 缩略图 (300px)
                if 'medium' in sizes and original_w > THUMBNAIL_SIZES.MEDIUM:
                    result.medium = ThumbnailService._generate_sized(
                        rgb_img, output_dir, stem, 'medium',
                        THUMBNAIL_SIZES.MEDIUM, QUALITY_CONFIG['medium']
                    )
                
                # 4. 生成 Large 缩略图 (600px)
                if 'large' in sizes and original_w > THUMBNAIL_SIZES.LARGE:
                    result.large = ThumbnailService._generate_sized(
                        rgb_img, output_dir, stem, 'large',
                        THUMBNAIL_SIZES.LARGE, QUALITY_CONFIG['large']
                    )
                
                if result.has_any():
                    generated = [k for k, v in result.to_dict().items() if v]
                    logger.info(f"[OK] 已生成缩略图: {stem} ({', '.join(generated)})")
                
        except Exception as e:
            logger.error(f"❌ 生成缩略图失败: {source_path} - {e}")
        
        return result
    
    @staticmethod
    def _convert_to_rgb(img) -> 'Image.Image':
        """将图片转换为 RGB 模式"""
        from PIL import Image
        
        if img.mode in ('RGBA', 'LA', 'P'):
            # 创建白色背景
            background = Image.new('RGB', img.size, (255, 255, 255))
            if img.mode == 'P':
                img = img.convert('RGBA')
            if img.mode in ('RGBA', 'LA'):
                # 使用 alpha 通道作为 mask
                if img.mode == 'LA':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1])
            return background
        elif img.mode != 'RGB':
            return img.convert('RGB')
        return img
    
    @staticmethod
    def _generate_blur(img) -> Optional[str]:
        """生成 8x8 模糊占位图 (base64)"""
        try:
            from PIL import Image
            
            # 缩放到 8x8
            blur_img = img.resize((8, 8), Image.Resampling.BILINEAR)
            
            # 转为 WebP 并编码为 base64
            buffer = io.BytesIO()
            blur_img.save(buffer, format='WEBP', quality=QUALITY_CONFIG['blur'])
            blur_b64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            return f'data:image/webp;base64,{blur_b64}'
            
        except Exception as e:
            logger.debug(f"生成 blur 缩略图失败: {e}")
            return None
    
    @staticmethod
    def _generate_sized(
        img,
        output_dir: Path,
        stem: str,
        size_name: str,
        target_width: int,
        quality: int
    ) -> Optional[str]:
        """生成指定尺寸的缩略图"""
        try:
            from PIL import Image
            
            original_w, original_h = img.size
            
            # 计算等比例缩放后的高度
            ratio = target_width / original_w
            target_height = int(original_h * ratio)
            
            # 缩放
            resized = img.resize((target_width, target_height), Image.Resampling.LANCZOS)
            
            # 保存为 WebP
            # 使用后缀命名规则: filename_thumb_s.webp, filename_thumb_m.webp, etc.
            suffix_map = {'small': 's', 'medium': 'm', 'large': 'l'}
            suffix = suffix_map.get(size_name, size_name[0])
            thumb_path = output_dir / f"{stem}_thumb_{suffix}.webp"
            
            resized.save(thumb_path, 'WEBP', quality=quality)
            
            return str(thumb_path)
            
        except Exception as e:
            logger.debug(f"生成 {size_name} 缩略图失败: {e}")
            return None
    
    @staticmethod
    def generate_single(
        source_path: Path,
        size: str = 'medium',
        output_dir: Optional[Path] = None
    ) -> Optional[str]:
        """
        生成单个尺寸的缩略图
        
        Args:
            source_path: 原图路径
            size: 尺寸名称 ('blur', 'small', 'medium', 'large')
            output_dir: 输出目录
        
        Returns:
            缩略图路径或 base64 (blur)，失败返回 None
        """
        result = ThumbnailService.generate_all(source_path, output_dir, sizes=[size])
        return getattr(result, size, None)
    
    @staticmethod
    def get_thumbnail_paths(
        original_path: str,
        check_exists: bool = True
    ) -> ThumbnailResult:
        """
        根据原图路径推断缩略图路径
        
        Args:
            original_path: 原图路径
            check_exists: 是否检查文件存在
        
        Returns:
            ThumbnailResult 包含各尺寸缩略图路径（不包含 blur）
        """
        if not original_path:
            return ThumbnailResult()
        
        path = Path(original_path)
        stem = path.stem
        parent = path.parent
        
        result = ThumbnailResult()
        
        # 推断各尺寸路径
        paths = {
            'small': parent / f"{stem}_thumb_s.webp",
            'medium': parent / f"{stem}_thumb_m.webp",
            'large': parent / f"{stem}_thumb_l.webp",
        }
        
        for size_name, thumb_path in paths.items():
            if not check_exists or thumb_path.exists():
                setattr(result, size_name, str(thumb_path))
        
        return result
    
    @staticmethod
    def cleanup_thumbnails(original_path: str) -> int:
        """
        清理原图对应的所有缩略图
        
        Args:
            original_path: 原图路径
        
        Returns:
            删除的文件数量
        """
        if not original_path:
            return 0
        
        path = Path(original_path)
        stem = path.stem
        parent = path.parent
        
        deleted = 0
        suffixes = ['_thumb_s.webp', '_thumb_m.webp', '_thumb_l.webp', '_thumb.webp']
        
        for suffix in suffixes:
            thumb_path = parent / f"{stem}{suffix}"
            if thumb_path.exists():
                try:
                    thumb_path.unlink()
                    deleted += 1
                    logger.debug(f"🗑️ 已删除缩略图: {thumb_path}")
                except Exception as e:
                    logger.warning(f"删除缩略图失败: {thumb_path} - {e}")
        
        return deleted


# 便捷函数
def generate_thumbnails(
    source_path: str | Path,
    output_dir: Optional[str | Path] = None,
    sizes: Optional[list] = None
) -> ThumbnailResult:
    """
    生成多尺寸缩略图的便捷函数
    
    Args:
        source_path: 原图路径
        output_dir: 输出目录
        sizes: 要生成的尺寸列表
    
    Returns:
        ThumbnailResult
    """
    source = Path(source_path) if isinstance(source_path, str) else source_path
    output = Path(output_dir) if output_dir else None
    return ThumbnailService.generate_all(source, output, sizes)
