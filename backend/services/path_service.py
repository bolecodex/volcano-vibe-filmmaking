# -*- coding: utf-8 -*-
"""
路径管理服务

统一管理所有文件路径相关逻辑，包括：
- 输出目录管理
- 临时文件目录
- 素材存储路径
- 路径验证和磁盘信息

支持：
- 相对路径和绝对路径
- 开发环境和打包环境
- 路径配置的动态更新
"""

import os
import sys
import shutil
import logging
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class DiskInfo:
    """磁盘信息"""
    total: int  # 总空间（字节）
    used: int   # 已用空间（字节）
    free: int   # 可用空间（字节）
    percent_used: float  # 使用百分比
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total": self.total,
            "used": self.used,
            "free": self.free,
            "percent_used": self.percent_used,
            "total_gb": round(self.total / (1024**3), 2),
            "used_gb": round(self.used / (1024**3), 2),
            "free_gb": round(self.free / (1024**3), 2),
        }


class PathService:
    """
    统一路径管理服务
    
    使用方式：
        from backend.services.path_service import path_service
        
        # 获取输出根目录
        output_root = path_service.get_output_root()
        
        # 获取素材存储路径
        asset_path = path_service.get_asset_storage_path(
            project_id="abc123",
            owner_type="character",
            owner_id=1
        )
    """
    
    _instance: Optional['PathService'] = None
    
    def __new__(cls) -> 'PathService':
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._project_root: Optional[Path] = None
        self._output_root_cache: Optional[Path] = None
        logger.info("[PathService] 初始化完成")
    
    # ========================================================================
    #                         基础路径获取
    # ========================================================================
    
    def get_project_root(self) -> Path:
        """
        获取项目根目录
        
        支持以下优先级:
        1. 环境变量 PROJECT_ROOT
        2. 打包环境: 当前工作目录
        3. 开发环境: 代码所在的项目根目录
        """
        if self._project_root is not None:
            return self._project_root
        
        # 优先使用环境变量
        env_root = os.environ.get('PROJECT_ROOT')
        if env_root:
            self._project_root = Path(env_root)
            return self._project_root
        
        # 检查是否是打包环境
        is_frozen = getattr(sys, 'frozen', False)
        
        if is_frozen:
            # 打包环境：使用当前工作目录
            self._project_root = Path.cwd()
        else:
            # 开发环境：使用项目根目录
            # 从 backend/services/path_service.py 向上找三级
            self._project_root = Path(__file__).parent.parent.parent
        
        return self._project_root
    
    def get_output_root(self) -> Path:
        """
        获取主输出目录
        
        支持以下优先级:
        1. 数据库配置 output_base_dir（如果是绝对路径，直接使用）
        2. 数据库配置 output_base_dir（如果是相对路径，相对于项目根目录）
        3. 环境变量 OUTPUT_DIR
        4. 默认：项目根目录下的 output 目录
        
        Returns:
            输出根目录的 Path 对象
        """
        # 尝试从数据库获取配置
        try:
            from backend.services.settings_service import get_setting
            configured_path = get_setting('output_base_dir', '')
            
            if configured_path:
                path = Path(configured_path)
                if path.is_absolute():
                    # 绝对路径直接使用
                    result = path
                else:
                    # 相对路径，基于项目根目录
                    result = self.get_project_root() / configured_path
                
                # 确保目录存在
                result.mkdir(parents=True, exist_ok=True)
                return result
        except Exception as e:
            logger.warning(f"[WARN] 读取 output_base_dir 配置失败: {e}")
        
        # 环境变量
        env_output = os.environ.get('OUTPUT_DIR')
        if env_output:
            result = Path(env_output)
            result.mkdir(parents=True, exist_ok=True)
            return result
        
        # 默认路径
        result = self.get_project_root() / "output"
        result.mkdir(parents=True, exist_ok=True)
        return result
    
    def get_temp_download_dir(self) -> Path:
        """
        获取下载临时目录
        
        Returns:
            临时下载目录的 Path 对象
        """
        try:
            from backend.services.settings_service import get_setting
            configured_path = get_setting('temp_download_dir', '')
            
            if configured_path:
                path = Path(configured_path)
                if path.is_absolute():
                    result = path
                else:
                    result = self.get_project_root() / configured_path
                result.mkdir(parents=True, exist_ok=True)
                return result
        except Exception as e:
            logger.warning(f"[WARN] 读取 temp_download_dir 配置失败: {e}")
        
        # 默认路径
        result = Path("/tmp/novel_split_downloads")
        result.mkdir(parents=True, exist_ok=True)
        return result
    
    def get_processed_dir(self) -> Path:
        """
        获取处理后文件目录
        """
        try:
            from backend.services.settings_service import get_setting
            configured_path = get_setting('processed_dir', '')
            
            if configured_path:
                path = Path(configured_path)
                if path.is_absolute():
                    result = path
                else:
                    result = self.get_project_root() / configured_path
                result.mkdir(parents=True, exist_ok=True)
                return result
        except Exception as e:
            logger.warning(f"[WARN] 读取 processed_dir 配置失败: {e}")
        
        # 默认路径
        result = self.get_output_root() / "processed"
        result.mkdir(parents=True, exist_ok=True)
        return result
    
    def get_temp_processing_dir(self) -> Path:
        """
        获取处理临时目录
        """
        try:
            from backend.services.settings_service import get_setting
            configured_path = get_setting('temp_processing_dir', '')
            
            if configured_path:
                path = Path(configured_path)
                if path.is_absolute():
                    result = path
                else:
                    result = self.get_project_root() / configured_path
                result.mkdir(parents=True, exist_ok=True)
                return result
        except Exception as e:
            logger.warning(f"[WARN] 读取 temp_processing_dir 配置失败: {e}")
        
        # 默认路径
        result = self.get_output_root() / "temp"
        result.mkdir(parents=True, exist_ok=True)
        return result
    
    def get_data_dir(self) -> Path:
        """
        获取数据目录（数据库和配置文件）
        """
        # 环境变量优先
        env_data = os.environ.get('DATA_DIR')
        if env_data:
            result = Path(env_data)
            result.mkdir(parents=True, exist_ok=True)
            return result
        
        try:
            from backend.services.settings_service import get_setting
            configured_path = get_setting('data_dir', '')
            
            if configured_path:
                path = Path(configured_path)
                if path.is_absolute():
                    result = path
                else:
                    result = self.get_project_root() / configured_path
                result.mkdir(parents=True, exist_ok=True)
                return result
        except Exception as e:
            logger.warning(f"[WARN] 读取 data_dir 配置失败: {e}")
        
        # 默认路径
        result = self.get_project_root() / "data"
        result.mkdir(parents=True, exist_ok=True)
        return result
    
    # ========================================================================
    #                         项目相关路径
    # ========================================================================
    
    def get_project_output_dir(self, project_id: str) -> Path:
        """
        获取项目的输出目录
        
        Args:
            project_id: 项目UUID
            
        Returns:
            项目输出目录的 Path 对象
        """
        # 使用项目ID的前8位作为目录名（更简洁）
        project_short_id = project_id[:8] if project_id else "unknown"
        
        result = self.get_output_root() / project_short_id
        result.mkdir(parents=True, exist_ok=True)
        return result
    
    def get_asset_storage_path(
        self,
        project_id: str,
        owner_type: str,
        owner_id: int,
        asset_type: str = "image"
    ) -> Path:
        """
        获取素材的本地存储路径
        
        路径结构: {output_root}/{project_id[:8]}/assets/{owner_type}/{owner_id}/
        
        Args:
            project_id: 项目UUID
            owner_type: 所属实体类型 (character/prop/scene/shot)
            owner_id: 所属实体ID
            asset_type: 素材类型 (image/video/audio)
        
        Returns:
            存储目录的 Path 对象
        """
        project_dir = self.get_project_output_dir(project_id)
        
        storage_dir = project_dir / "assets" / owner_type / str(owner_id)
        storage_dir.mkdir(parents=True, exist_ok=True)
        
        return storage_dir
    
    def get_downloads_dir(self, project_id: Optional[str] = None) -> Path:
        """
        获取下载保存目录
        
        Args:
            project_id: 可选的项目ID
            
        Returns:
            下载目录的 Path 对象
        """
        if project_id:
            result = self.get_project_output_dir(project_id) / "downloads"
        else:
            result = self.get_output_root() / "downloads"
        
        result.mkdir(parents=True, exist_ok=True)
        return result
    
    # ========================================================================
    #                         路径工具方法
    # ========================================================================
    
    def resolve_path(self, path: str, base: Optional[Path] = None) -> Path:
        """
        解析路径（支持相对路径和绝对路径）
        
        Args:
            path: 路径字符串
            base: 基准目录（默认为项目根目录）
            
        Returns:
            解析后的绝对路径
        """
        p = Path(path)
        if p.is_absolute():
            return p
        
        if base is None:
            base = self.get_project_root()
        
        return base / path
    
    def get_relative_path(self, absolute_path: Path) -> str:
        """
        获取相对于输出根目录的相对路径
        
        用于生成静态文件 URL
        
        Args:
            absolute_path: 绝对路径
            
        Returns:
            相对路径字符串
        """
        output_root = self.get_output_root()
        try:
            return str(absolute_path.relative_to(output_root))
        except ValueError:
            # 如果不在输出根目录下，返回原路径
            return str(absolute_path)
    
    def path_to_static_url(self, local_path: str) -> Optional[str]:
        """
        将本地路径转换为静态文件 URL
        
        支持以下情况：
        1. 当前 output_root 下的文件：直接计算相对路径
        2. 历史路径（output 目录已变化）：从路径中提取 output 后的相对部分
        3. 相对路径：直接作为静态 URL 使用
        
        Args:
            local_path: 本地文件路径（绝对路径或相对路径）
            
        Returns:
            静态文件 URL 或 None
        """
        if not local_path:
            return None
        
        # 如果已经是 URL，直接返回
        if local_path.startswith('http://') or local_path.startswith('https://'):
            return local_path
        
        # 如果已经是静态 URL 格式，直接返回
        if local_path.startswith('/static/'):
            return local_path
        
        path = Path(local_path)
        output_root = self.get_output_root()
        
        # 方法1：尝试计算相对于当前 output_root 的路径
        try:
            relative = path.relative_to(output_root)
            return f"/static/output/{relative.as_posix()}"
        except ValueError:
            pass
        
        # 方法2：从路径中提取 output 后的部分（兼容目录变化）
        # 支持格式：/any/path/output/project_id/assets/... 或 /any/path/output/project_id/...
        path_str = str(path).replace('\\', '/')
        
        # 尝试匹配 output 目录后的路径
        import re
        # 匹配 output/ 后面的内容（项目短ID/assets/...）
        match = re.search(r'/output/([a-f0-9-]{8}(?:-[a-f0-9-]+)?/.+)$', path_str, re.IGNORECASE)
        if match:
            return f"/static/output/{match.group(1)}"
        
        # 备用：简单分割 output
        if '/output/' in path_str:
            parts = path_str.split('/output/')
            if len(parts) > 1 and parts[-1]:
                return f"/static/output/{parts[-1]}"
        
        # 方法3：如果是相对路径格式（不以 / 开头），假设是相对于 output 的路径
        if not path.is_absolute():
            return f"/static/output/{path.as_posix()}"
        
        return None
    
    def static_url_to_path(self, static_url: str) -> Optional[Path]:
        """
        将静态文件 URL 转换为本地路径
        
        Args:
            static_url: 静态文件 URL（如 /static/output/xxx）
            
        Returns:
            本地文件路径
        """
        if not static_url:
            return None
        
        if static_url.startswith("/static/output/"):
            relative = static_url[len("/static/output/"):]
            return self.get_output_root() / relative
        
        if static_url.startswith("/static/data/"):
            relative = static_url[len("/static/data/"):]
            return self.get_data_dir() / relative
        
        return None
    
    # ========================================================================
    #                         路径验证和磁盘信息
    # ========================================================================
    
    def validate_path(self, path: str) -> Tuple[bool, str]:
        """
        验证路径是否可用
        
        检查：
        - 路径是否有效
        - 是否有写入权限
        - 磁盘空间是否充足（至少 1GB）
        
        Args:
            path: 要验证的路径
            
        Returns:
            (是否有效, 错误信息或成功信息)
        """
        try:
            p = Path(path)
            
            # 检查路径格式
            if not path or path.strip() == "":
                return False, "路径不能为空"
            
            # 尝试创建目录
            try:
                p.mkdir(parents=True, exist_ok=True)
            except PermissionError:
                return False, f"没有权限创建目录: {path}"
            except OSError as e:
                return False, f"无法创建目录: {e}"
            
            # 检查写入权限
            test_file = p / ".write_test"
            try:
                test_file.write_text("test")
                test_file.unlink()
            except PermissionError:
                return False, f"没有写入权限: {path}"
            except OSError as e:
                return False, f"写入测试失败: {e}"
            
            # 检查磁盘空间
            disk_info = self.get_disk_info(str(p))
            free_gb = disk_info.free / (1024**3)
            if disk_info.free < 1024 * 1024 * 1024:  # 1GB
                return False, f"磁盘空间不足: 仅剩 {free_gb:.2f} GB"
            
            return True, f"路径有效，可用空间: {free_gb:.2f} GB"
            
        except Exception as e:
            return False, f"验证失败: {str(e)}"
    
    def get_disk_info(self, path: str) -> DiskInfo:
        """
        获取路径所在磁盘的使用信息
        
        Args:
            path: 路径
            
        Returns:
            DiskInfo 对象
        """
        try:
            p = Path(path)
            # 如果路径不存在，使用父目录
            while not p.exists() and p.parent != p:
                p = p.parent
            
            usage = shutil.disk_usage(str(p))
            return DiskInfo(
                total=usage.total,
                used=usage.used,
                free=usage.free,
                percent_used=round(usage.used / usage.total * 100, 2)
            )
        except Exception as e:
            logger.error(f"获取磁盘信息失败: {e}")
            return DiskInfo(total=0, used=0, free=0, percent_used=0)
    
    def get_all_paths_info(self) -> Dict[str, Any]:
        """
        获取所有配置路径的信息
        
        Returns:
            包含所有路径及其磁盘信息的字典
        """
        output_root = self.get_output_root()
        temp_download = self.get_temp_download_dir()
        processed = self.get_processed_dir()
        temp_processing = self.get_temp_processing_dir()
        data = self.get_data_dir()
        
        return {
            "output_root": {
                "path": str(output_root),
                "exists": output_root.exists(),
                "disk_info": self.get_disk_info(str(output_root)).to_dict()
            },
            "temp_download": {
                "path": str(temp_download),
                "exists": temp_download.exists(),
                "disk_info": self.get_disk_info(str(temp_download)).to_dict()
            },
            "processed": {
                "path": str(processed),
                "exists": processed.exists(),
                "disk_info": self.get_disk_info(str(processed)).to_dict()
            },
            "temp_processing": {
                "path": str(temp_processing),
                "exists": temp_processing.exists(),
                "disk_info": self.get_disk_info(str(temp_processing)).to_dict()
            },
            "data": {
                "path": str(data),
                "exists": data.exists(),
                "disk_info": self.get_disk_info(str(data)).to_dict()
            },
            "project_root": str(self.get_project_root()),
        }
    
    def invalidate_cache(self):
        """
        使路径缓存失效
        
        当配置变更时调用
        """
        self._output_root_cache = None
        logger.info("[PathService] 路径缓存已清除")


# 全局单例实例
path_service = PathService()


# ============================================================================
#                         便捷函数（向后兼容）
# ============================================================================

def get_output_root() -> Path:
    """获取输出根目录"""
    return path_service.get_output_root()


def get_project_output_dir(project_id: str) -> Path:
    """获取项目输出目录"""
    return path_service.get_project_output_dir(project_id)


def get_asset_storage_path(
    project_id: str,
    owner_type: str,
    owner_id: int,
    asset_type: str = "image"
) -> Path:
    """获取素材存储路径"""
    return path_service.get_asset_storage_path(
        project_id=project_id,
        owner_type=owner_type,
        owner_id=owner_id,
        asset_type=asset_type
    )


def get_temp_download_dir() -> Path:
    """获取下载临时目录"""
    return path_service.get_temp_download_dir()


def validate_path(path: str) -> Tuple[bool, str]:
    """验证路径"""
    return path_service.validate_path(path)


def get_disk_info(path: str) -> Dict[str, Any]:
    """获取磁盘信息"""
    return path_service.get_disk_info(path).to_dict()
