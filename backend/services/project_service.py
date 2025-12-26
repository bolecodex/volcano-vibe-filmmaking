"""
项目服务
负责项目文件夹的创建、打开、管理
"""
import os
import json
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
import uuid

# 添加父目录到路径以导入 schemas
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from schemas.output_manager import OutputManager, OutputPhase


class ProjectService:
    """
    项目服务
    
    管理项目文件夹的创建、打开、状态检查等操作
    """
    
    # 默认项目根目录（用户主目录下的 NovelProjects）
    DEFAULT_PROJECTS_ROOT = Path.home() / "NovelProjects"
    
    # 最近项目记录文件
    RECENT_PROJECTS_FILE = Path.home() / ".novel_anime_studio" / "recent_projects.json"
    
    def __init__(self, projects_root: Optional[str] = None):
        """
        初始化项目服务
        
        Args:
            projects_root: 项目根目录，默认为 ~/NovelProjects
        """
        self.projects_root = Path(projects_root) if projects_root else self.DEFAULT_PROJECTS_ROOT
        self.projects_root.mkdir(parents=True, exist_ok=True)
        
        # 确保配置目录存在
        self.RECENT_PROJECTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        
        # 当前打开的项目路径（同一时间只能打开一个项目）
        self._current_project_path: Optional[Path] = None
    
    def check_project_status(self, path: str) -> Dict[str, Any]:
        """
        检查项目文件夹状态
        
        Args:
            path: 项目路径
            
        Returns:
            项目状态信息
        """
        project_path = Path(path)
        
        if not project_path.exists():
            return {
                "exists": False,
                "has_manifest": False,
                "has_source": False,
                "phase": None,
                "progress": 0
            }
        
        manifest_path = project_path / "manifest.json"
        source_path = project_path / "source"
        
        has_manifest = manifest_path.exists()
        has_source = source_path.exists() and any(source_path.iterdir()) if source_path.exists() else False
        
        phase = None
        progress = 0
        
        if has_manifest:
            try:
                with open(manifest_path, 'r', encoding='utf-8') as f:
                    manifest = json.load(f)
                    phase = manifest.get("current_phase")
                    # 简单进度计算
                    artifacts_count = len(manifest.get("artifacts", []))
                    progress = min(artifacts_count * 10, 100)
            except Exception:
                pass
        
        return {
            "exists": True,
            "has_manifest": has_manifest,
            "has_source": has_source,
            "phase": phase,
            "progress": progress
        }
    
    def create_project(
        self,
        name: str,
        path: Optional[str] = None,
        settings: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        创建新项目
        
        Args:
            name: 项目名称
            path: 项目路径（可选，默认在 projects_root 下创建）
            settings: 项目设置
            
        Returns:
            创建结果
        """
        # 确定项目路径
        if path:
            project_path = Path(path)
        else:
            # 生成唯一目录名（名称 + 短UUID）
            safe_name = "".join(c for c in name if c.isalnum() or c in (' ', '-', '_')).strip()
            unique_suffix = str(uuid.uuid4())[:4]
            dir_name = f"{safe_name}_{unique_suffix}"
            project_path = self.projects_root / dir_name
        
        # 检查是否已存在
        if project_path.exists():
            status = self.check_project_status(str(project_path))
            if status["has_manifest"]:
                return {
                    "success": False,
                    "message": f"项目已存在: {project_path}",
                    "project_path": str(project_path)
                }
        
        # 创建目录结构
        project_path.mkdir(parents=True, exist_ok=True)
        
        # 使用 OutputManager 初始化项目
        output_mgr = OutputManager(str(project_path))
        manifest = output_mgr.init_project(
            project_name=name,
            source_novel="",
            settings=settings or {},
            force=True
        )
        
        # 创建 source 目录
        source_dir = project_path / "source"
        source_dir.mkdir(exist_ok=True)
        
        # 添加到最近项目
        self._add_to_recent(str(project_path), name)
        
        return {
            "success": True,
            "message": f"项目创建成功: {name}",
            "project_path": str(project_path),
            "project": {
                "name": name,
                "path": str(project_path),
                "created_at": manifest["created_at"],
                "updated_at": manifest["updated_at"],
                "current_phase": manifest["current_phase"],
                "source_novel": None,
                "artifact_count": 0
            }
        }
    
    def open_project(self, path: str) -> Dict[str, Any]:
        """
        打开已有项目
        
        Args:
            path: 项目路径
            
        Returns:
            项目信息
        """
        project_path = Path(path)
        
        if not project_path.exists():
            return {
                "success": False,
                "message": f"项目路径不存在: {path}",
                "project": None
            }
        
        manifest_path = project_path / "manifest.json"
        
        if not manifest_path.exists():
            return {
                "success": False,
                "message": f"无效的项目目录（缺少 manifest.json）: {path}",
                "project": None
            }
        
        # 加载 manifest
        try:
            with open(manifest_path, 'r', encoding='utf-8') as f:
                manifest = json.load(f)
        except Exception as e:
            return {
                "success": False,
                "message": f"读取项目配置失败: {e}",
                "project": None
            }
        
        # 检查是否已有其他项目打开（项目隔离）
        if self._current_project_path is not None:
            if self._current_project_path.resolve() != project_path.resolve():
                return {
                    "success": False,
                    "message": f"已有项目打开: {self._current_project_path}。请先关闭当前项目再打开新项目。",
                    "project": None
                }
            # 如果是同一个项目，直接返回当前状态
            return self._get_current_project_status()
        
        # 设置当前工作目录和当前项目路径
        os.chdir(str(project_path.resolve()))
        self._current_project_path = project_path
        
        # 添加到最近项目
        self._add_to_recent(str(project_path), manifest.get("project_name", "Unknown"))
        
        return {
            "success": True,
            "message": "项目打开成功",
            "project": {
                "name": manifest.get("project_name", "Unknown"),
                "path": str(project_path),
                "created_at": manifest.get("created_at"),
                "updated_at": manifest.get("updated_at"),
                "current_phase": manifest.get("current_phase", "phase1_analysis"),
                "source_novel": manifest.get("source_novel"),
                "artifact_count": len(manifest.get("artifacts", []))
            },
            "project_path": str(project_path)
        }
    
    def open_project_directory(
        self,
        path: str
    ) -> Dict[str, Any]:
        """
        打开项目目录（统一接口）
        
        行为：
        - 检查是否已有其他项目打开（项目隔离，同一时间只能打开一个）
        - 检查目录是否存在
        - 如果目录已有 manifest.json → 加载已有项目
        - 如果目录为空或没有 manifest.json → 返回空项目状态
        - 将目录设置为当前工作目录
        
        Args:
            path: 项目目录路径
            
        Returns:
            项目信息，包含目录状态（是否为空、是否有数据）
        """
        project_path = Path(path).resolve()
        
        # 检查是否已有其他项目打开（项目隔离）
        if self._current_project_path is not None:
            if self._current_project_path.resolve() != project_path.resolve():
                return {
                    "success": False,
                    "message": f"已有项目打开: {self._current_project_path}。请先关闭当前项目再打开新项目。",
                    "project": None,
                    "is_empty": False,
                    "has_data": False,
                    "current_project_path": str(self._current_project_path)
                }
            # 如果是同一个项目，直接返回当前状态
            return self._get_current_project_status()
        
        # 检查目录是否存在
        if not project_path.exists():
            return {
                "success": False,
                "message": f"目录不存在: {path}",
                "project": None,
                "is_empty": True,
                "has_data": False
            }
        
        # 检查目录是否为空
        existing_files = list(project_path.iterdir())
        ignored_files = {'.DS_Store', 'Thumbs.db', '.gitkeep', 'desktop.ini'}
        meaningful_files = [f for f in existing_files if f.name not in ignored_files]
        is_empty = len(meaningful_files) == 0
        
        manifest_path = project_path / "manifest.json"
        has_manifest = manifest_path.exists()
        
        # 如果已有 manifest.json，加载项目
        if has_manifest:
            result = self.open_project(str(project_path))
            result["is_empty"] = False
            result["has_data"] = True
            # 设置当前项目路径
            self._current_project_path = project_path
            return result
        
        # 目录存在但没有 manifest.json
        # 检查是否有其他数据文件
        has_data = False
        if not is_empty:
            # 检查是否有 source 目录或小说文件
            has_source_dir = (project_path / "source").exists()
            has_novel_files = any(f.suffix.lower() in ['.txt', '.md'] for f in meaningful_files if f.is_file())
            has_phase_dirs = any(f.is_dir() and f.name.startswith('phase') for f in meaningful_files)
            has_data = has_source_dir or has_novel_files or has_phase_dirs
        
        # 设置当前工作目录和当前项目路径
        os.chdir(str(project_path.resolve()))
        self._current_project_path = project_path
        
        return {
            "success": True,
            "message": "目录已打开",
            "project": None if not has_data else {
                "name": project_path.name or "未命名项目",
                "path": str(project_path),
                "created_at": None,
                "updated_at": None,
                "current_phase": "input",
                "source_novel": None,
                "artifact_count": 0
            },
            "is_empty": is_empty,
            "has_data": has_data,
            "project_path": str(project_path)
        }
    
    def get_recent_projects(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        获取最近打开的项目列表（只读取信息，不打开项目）
        
        Args:
            limit: 返回数量限制
            
        Returns:
            项目列表
        """
        if not self.RECENT_PROJECTS_FILE.exists():
            return []
        
        try:
            with open(self.RECENT_PROJECTS_FILE, 'r', encoding='utf-8') as f:
                recent = json.load(f)
        except Exception:
            return []
        
        projects = []
        for item in recent[:limit]:
            path = item.get("path")
            if path and Path(path).exists():
                # 只读取项目信息，不打开项目
                project_info = self._read_project_info(path)
                if project_info:
                    projects.append(project_info)
        
        return projects
    
    def _read_project_info(self, path: str) -> Optional[Dict[str, Any]]:
        """
        读取项目信息（不打开项目）
        
        Args:
            path: 项目路径
            
        Returns:
            项目信息或 None
        """
        project_path = Path(path)
        
        if not project_path.exists():
            return None
        
        manifest_path = project_path / "manifest.json"
        if not manifest_path.exists():
            return None
        
        try:
            with open(manifest_path, 'r', encoding='utf-8') as f:
                manifest = json.load(f)
            
            return {
                "name": manifest.get("project_name", "Unknown"),
                "path": str(project_path),
                "created_at": manifest.get("created_at"),
                "updated_at": manifest.get("updated_at"),
                "current_phase": manifest.get("current_phase", "phase1_analysis"),
                "source_novel": manifest.get("source_novel"),
                "artifact_count": len(manifest.get("artifacts", []))
            }
        except Exception:
            return None
    
    def upload_novel(
        self,
        file_content: bytes,
        filename: str,
        encoding: str = "utf-8"
    ) -> Dict[str, Any]:
        """
        上传小说文件到当前打开的项目
        
        Args:
            file_content: 文件内容
            filename: 文件名
            encoding: 文件编码
            
        Returns:
            上传结果
        """
        # 检查是否有打开的项目
        if self._current_project_path is None:
            return {
                "success": False,
                "message": "没有打开的项目，请先打开项目",
                "file_path": None
            }
        
        project_dir = self._current_project_path
        
        if not project_dir.exists():
            return {
                "success": False,
                "message": f"项目路径不存在: {project_dir}",
                "file_path": None
            }
        
        # 确保 source 目录存在
        source_dir = project_dir / "source"
        source_dir.mkdir(exist_ok=True)
        
        # 保存文件
        file_path = source_dir / filename
        
        try:
            # 尝试解码并重新编码为 UTF-8
            try:
                text_content = file_content.decode(encoding)
            except UnicodeDecodeError:
                # 尝试其他常见编码
                for enc in ['gbk', 'gb2312', 'gb18030', 'big5', 'utf-16']:
                    try:
                        text_content = file_content.decode(enc)
                        encoding = enc
                        break
                    except UnicodeDecodeError:
                        continue
                else:
                    return {
                        "success": False,
                        "message": "无法识别文件编码，请确保文件为有效的文本文件",
                        "file_path": None
                    }
            
            # 保存为 UTF-8
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(text_content)
            
            # 更新或创建 manifest
            manifest_path = project_dir / "manifest.json"
            if manifest_path.exists():
                # 更新现有 manifest
                with open(manifest_path, 'r', encoding='utf-8') as f:
                    manifest = json.load(f)
                
                manifest["source_novel"] = f"source/{filename}"
                manifest["updated_at"] = datetime.now().isoformat()
                
                with open(manifest_path, 'w', encoding='utf-8') as f:
                    json.dump(manifest, f, ensure_ascii=False, indent=2)
            else:
                # 创建新的 manifest（初始化项目）
                project_name = project_dir.name or "未命名项目"
                output_mgr = OutputManager(str(project_dir))
                manifest = output_mgr.init_project(
                    project_name=project_name,
                    source_novel=f"source/{filename}",
                    settings={},
                    force=True
                )
            
            return {
                "success": True,
                "message": f"文件上传成功: {filename}",
                "file_path": str(file_path),
                "file_size": len(text_content.encode('utf-8')),
                "encoding": encoding
            }
            
        except Exception as e:
            return {
                "success": False,
                "message": f"文件保存失败: {e}",
                "file_path": None
            }
    
    def get_project_info(self, project_path: str) -> Optional[Dict[str, Any]]:
        """
        获取项目详细信息
        
        Args:
            project_path: 项目路径
            
        Returns:
            项目信息或 None
        """
        result = self.open_project(project_path)
        if result["success"]:
            return result["project"]
        return None
    
    def close_project(self) -> Dict[str, Any]:
        """
        关闭当前打开的项目
        
        Returns:
            关闭结果
        """
        if self._current_project_path is None:
            return {
                "success": False,
                "message": "没有打开的项目"
            }
        
        closed_path = str(self._current_project_path)
        self._current_project_path = None
        
        # 恢复到默认工作目录（用户主目录）
        os.chdir(str(Path.home()))
        
        return {
            "success": True,
            "message": f"项目已关闭: {closed_path}",
            "closed_project_path": closed_path
        }
    
    def get_current_project(self) -> Optional[Dict[str, Any]]:
        """
        获取当前打开的项目信息
        
        Returns:
            当前项目信息，如果没有打开的项目则返回 None
        """
        if self._current_project_path is None:
            return None
        
        return self._get_current_project_status()
    
    def delete_project(self, project_path: str, delete_files: bool = False) -> Dict[str, Any]:
        """
        删除项目（从最近列表中移除，可选删除文件）
        
        Args:
            project_path: 项目路径
            delete_files: 是否删除项目文件
            
        Returns:
            删除结果
        """
        # 如果删除的是当前打开的项目，先关闭
        if self._current_project_path and self._current_project_path.resolve() == Path(project_path).resolve():
            self.close_project()
        
        # 从最近项目中移除
        self._remove_from_recent(project_path)
        
        if delete_files:
            project_dir = Path(project_path)
            if project_dir.exists():
                try:
                    shutil.rmtree(project_dir)
                except Exception as e:
                    return {
                        "success": False,
                        "message": f"删除项目文件失败: {e}"
                    }
        
        return {
            "success": True,
            "message": "项目已删除"
        }
    
    # ============ 私有方法 ============
    
    def _get_current_project_status(self) -> Dict[str, Any]:
        """
        获取当前项目的状态信息
        
        Returns:
            当前项目状态
        """
        if self._current_project_path is None:
            return {
                "success": False,
                "message": "没有打开的项目",
                "project": None
            }
        
        project_path = self._current_project_path
        manifest_path = project_path / "manifest.json"
        
        if manifest_path.exists():
            # 有 manifest，加载项目信息
            try:
                with open(manifest_path, 'r', encoding='utf-8') as f:
                    manifest = json.load(f)
                
                return {
                    "success": True,
                    "message": "当前项目",
                    "project": {
                        "name": manifest.get("project_name", "Unknown"),
                        "path": str(project_path),
                        "created_at": manifest.get("created_at"),
                        "updated_at": manifest.get("updated_at"),
                        "current_phase": manifest.get("current_phase", "phase1_analysis"),
                        "source_novel": manifest.get("source_novel"),
                        "artifact_count": len(manifest.get("artifacts", []))
                    },
                    "project_path": str(project_path)
                }
            except Exception as e:
                return {
                    "success": False,
                    "message": f"读取项目配置失败: {e}",
                    "project": None
                }
        else:
            # 没有 manifest，返回基本信息
            existing_files = list(project_path.iterdir())
            ignored_files = {'.DS_Store', 'Thumbs.db', '.gitkeep', 'desktop.ini'}
            meaningful_files = [f for f in existing_files if f.name not in ignored_files]
            is_empty = len(meaningful_files) == 0
            
            has_data = False
            if not is_empty:
                has_source_dir = (project_path / "source").exists()
                has_novel_files = any(f.suffix.lower() in ['.txt', '.md'] for f in meaningful_files if f.is_file())
                has_phase_dirs = any(f.is_dir() and f.name.startswith('phase') for f in meaningful_files)
                has_data = has_source_dir or has_novel_files or has_phase_dirs
            
            return {
                "success": True,
                "message": "当前项目",
                "project": None if not has_data else {
                    "name": project_path.name or "未命名项目",
                    "path": str(project_path),
                    "created_at": None,
                    "updated_at": None,
                    "current_phase": "input",
                    "source_novel": None,
                    "artifact_count": 0
                },
                "project_path": str(project_path),
                "is_empty": is_empty,
                "has_data": has_data
            }
    
    def _add_to_recent(self, path: str, name: str):
        """添加到最近项目列表"""
        recent = []
        
        if self.RECENT_PROJECTS_FILE.exists():
            try:
                with open(self.RECENT_PROJECTS_FILE, 'r', encoding='utf-8') as f:
                    recent = json.load(f)
            except Exception:
                recent = []
        
        # 移除已存在的同路径项目
        recent = [r for r in recent if r.get("path") != path]
        
        # 添加到开头
        recent.insert(0, {
            "path": path,
            "name": name,
            "opened_at": datetime.now().isoformat()
        })
        
        # 限制数量
        recent = recent[:20]
        
        # 保存
        with open(self.RECENT_PROJECTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(recent, f, ensure_ascii=False, indent=2)
    
    def _remove_from_recent(self, path: str):
        """从最近项目列表中移除"""
        if not self.RECENT_PROJECTS_FILE.exists():
            return
        
        try:
            with open(self.RECENT_PROJECTS_FILE, 'r', encoding='utf-8') as f:
                recent = json.load(f)
            
            recent = [r for r in recent if r.get("path") != path]
            
            with open(self.RECENT_PROJECTS_FILE, 'w', encoding='utf-8') as f:
                json.dump(recent, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


# 全局单例
_project_service: Optional[ProjectService] = None


def get_project_service() -> ProjectService:
    """获取项目服务单例"""
    global _project_service
    if _project_service is None:
        _project_service = ProjectService()
    return _project_service

