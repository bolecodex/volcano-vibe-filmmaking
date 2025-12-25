"""
统一输出管理器
管理所有 Agent 的输出文件和状态

使用示例:
    from schemas.output_manager import OutputManager, ArtifactType, OutputPhase
    
    # 初始化管理器
    output_mgr = OutputManager("./output")
    
    # 创建项目
    project_id = output_mgr.create_project("三体改编", source_novel="三体.txt")
    
    # 保存产出物
    output_mgr.save_artifact(
        artifact_type=ArtifactType.CHARACTERS,
        data={"characters": [...]},
        agent_name="character_agent"
    )
    
    # 加载产出物
    data = output_mgr.load_artifact(ArtifactType.CHARACTERS)
"""
import os
import json
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Any, TypedDict, Union
from datetime import datetime
from enum import Enum
from dataclasses import dataclass, asdict, field
import uuid
import shutil


class OutputPhase(Enum):
    """输出阶段"""
    ANALYSIS = "phase1_analysis"
    SCREENPLAY = "phase2_screenplay"
    VISUAL = "phase3_visual"
    REVIEW = "reviews"
    STATE = "state"


class ArtifactType(Enum):
    """产出物类型"""
    # Phase 1 - 分析阶段
    CHAPTERS = "chapters"
    CHAPTERS_METADATA = "chapters_metadata"
    CHARACTERS = "characters"
    PLOT_STRUCTURE = "plot_structure"
    WORLDBUILDING = "worldbuilding"
    STORYLINES = "storylines"
    ANALYSIS_REPORT = "analysis_report"
    
    # Phase 2 - 剧本阶段
    SCREENPLAY = "screenplay"
    DIALOGUES = "dialogues"
    EPISODE_STRUCTURE = "episode_structure"
    SCREENPLAY_REPORT = "screenplay_report"
    
    # Phase 3 - 视觉阶段
    STORYBOARDS = "storyboards"
    CHARACTER_DESIGNS = "character_designs"
    SCENE_RENDERS = "scene_renders"
    VISUAL_REPORT = "visual_report"


class ReviewStatus(Enum):
    """审核状态"""
    PENDING = "pending"
    APPROVED = "approved"
    REVISION_REQUESTED = "revision_requested"
    REJECTED = "rejected"


@dataclass
class Artifact:
    """产出物元数据"""
    id: str
    type: str
    phase: str
    agent_name: str
    created_at: str
    updated_at: str
    version: int
    filepath: str
    file_size: int = 0
    checksum: Optional[str] = None
    metadata: Optional[Dict] = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return asdict(self)


class ProjectManifest(TypedDict):
    """项目清单"""
    project_id: str
    project_name: str
    created_at: str
    updated_at: str
    source_novel: str
    current_phase: str
    artifacts: List[Dict]
    review_history: List[Dict]
    settings: Dict


class OutputManager:
    """
    统一输出管理器
    
    负责：
    1. 管理项目输出目录结构
    2. 统一保存和读取 Agent 产出
    3. 维护项目清单 (manifest)
    4. 追踪版本和审核历史
    5. 支持状态检查点和恢复
    """
    
    # 类型到阶段的映射
    ARTIFACT_PHASE_MAP = {
        # Phase 1
        ArtifactType.CHAPTERS: OutputPhase.ANALYSIS,
        ArtifactType.CHAPTERS_METADATA: OutputPhase.ANALYSIS,
        ArtifactType.CHARACTERS: OutputPhase.ANALYSIS,
        ArtifactType.PLOT_STRUCTURE: OutputPhase.ANALYSIS,
        ArtifactType.WORLDBUILDING: OutputPhase.ANALYSIS,
        ArtifactType.STORYLINES: OutputPhase.ANALYSIS,
        ArtifactType.ANALYSIS_REPORT: OutputPhase.ANALYSIS,
        # Phase 2
        ArtifactType.SCREENPLAY: OutputPhase.SCREENPLAY,
        ArtifactType.DIALOGUES: OutputPhase.SCREENPLAY,
        ArtifactType.EPISODE_STRUCTURE: OutputPhase.SCREENPLAY,
        ArtifactType.SCREENPLAY_REPORT: OutputPhase.SCREENPLAY,
        # Phase 3
        ArtifactType.STORYBOARDS: OutputPhase.VISUAL,
        ArtifactType.CHARACTER_DESIGNS: OutputPhase.VISUAL,
        ArtifactType.SCENE_RENDERS: OutputPhase.VISUAL,
        ArtifactType.VISUAL_REPORT: OutputPhase.VISUAL,
    }
    
    # 目录类型的产出物
    DIRECTORY_ARTIFACTS = {
        ArtifactType.CHAPTERS,
        ArtifactType.STORYBOARDS,
        ArtifactType.CHARACTER_DESIGNS,
        ArtifactType.SCENE_RENDERS,
    }
    
    def __init__(self, base_dir: str = "./output"):
        """
        初始化输出管理器
        
        Args:
            base_dir: 输出根目录，默认为 ./output
        """
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._current_project: Optional[str] = None
    
    # ============ 项目管理 ============
    
    def create_project(
        self, 
        project_name: str, 
        source_novel: str = "",
        settings: Optional[Dict] = None
    ) -> str:
        """
        创建新项目
        
        Args:
            project_name: 项目名称
            source_novel: 源小说文件路径
            settings: 项目设置
            
        Returns:
            项目ID
        """
        # 生成项目ID
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        safe_name = "".join(c for c in project_name if c.isalnum() or c in '_-')
        project_id = f"{safe_name}_{timestamp}"
        
        project_dir = self.base_dir / project_id
        
        # 创建目录结构
        directories = [
            project_dir / OutputPhase.ANALYSIS.value / "chapters",
            project_dir / OutputPhase.SCREENPLAY.value,
            project_dir / OutputPhase.VISUAL.value / "storyboards",
            project_dir / OutputPhase.VISUAL.value / "character_designs",
            project_dir / OutputPhase.VISUAL.value / "scene_renders",
            project_dir / OutputPhase.REVIEW.value,
            project_dir / OutputPhase.STATE.value,
        ]
        
        for d in directories:
            d.mkdir(parents=True, exist_ok=True)
        
        # 创建清单
        manifest: ProjectManifest = {
            "project_id": project_id,
            "project_name": project_name,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "source_novel": source_novel,
            "current_phase": OutputPhase.ANALYSIS.value,
            "artifacts": [],
            "review_history": [],
            "settings": settings or {}
        }
        
        self._save_manifest(project_id, manifest)
        self._current_project = project_id
        
        print(f"✅ 项目已创建: {project_id}")
        print(f"   目录: {project_dir}")
        
        return project_id
    
    def load_project(self, project_id: str) -> ProjectManifest:
        """
        加载已有项目
        
        Args:
            project_id: 项目ID
            
        Returns:
            项目清单
        """
        if not (self.base_dir / project_id).exists():
            raise ValueError(f"项目不存在: {project_id}")
        
        manifest = self._load_manifest(project_id)
        self._current_project = project_id
        
        print(f"✅ 已加载项目: {manifest['project_name']}")
        print(f"   当前阶段: {manifest['current_phase']}")
        print(f"   产出物数量: {len(manifest['artifacts'])}")
        
        return manifest
    
    def list_projects(self) -> List[Dict]:
        """
        列出所有项目
        
        Returns:
            项目列表
        """
        projects = []
        for d in self.base_dir.iterdir():
            if d.is_dir() and (d / "manifest.json").exists():
                try:
                    manifest = self._load_manifest(d.name)
                    projects.append({
                        "project_id": manifest["project_id"],
                        "project_name": manifest["project_name"],
                        "created_at": manifest["created_at"],
                        "updated_at": manifest["updated_at"],
                        "current_phase": manifest["current_phase"],
                        "artifact_count": len(manifest["artifacts"])
                    })
                except Exception as e:
                    print(f"⚠️ 读取项目 {d.name} 失败: {e}")
        
        return sorted(projects, key=lambda x: x["created_at"], reverse=True)
    
    def delete_project(self, project_id: str, confirm: bool = False) -> bool:
        """
        删除项目
        
        Args:
            project_id: 项目ID
            confirm: 确认删除
            
        Returns:
            是否删除成功
        """
        if not confirm:
            print("⚠️ 请设置 confirm=True 确认删除")
            return False
        
        project_dir = self.base_dir / project_id
        if project_dir.exists():
            shutil.rmtree(project_dir)
            if self._current_project == project_id:
                self._current_project = None
            print(f"✅ 项目已删除: {project_id}")
            return True
        return False
    
    @property
    def current_project(self) -> Optional[str]:
        """当前项目ID"""
        return self._current_project
    
    # ============ 产出物管理 ============
    
    def save_artifact(
        self,
        artifact_type: ArtifactType,
        data: Any,
        agent_name: str,
        metadata: Optional[Dict] = None,
        project_id: Optional[str] = None,
        filename: Optional[str] = None
    ) -> Artifact:
        """
        保存 Agent 产出物
        
        Args:
            artifact_type: 产出物类型
            data: 数据内容 (dict, list, str)
            agent_name: 产生该数据的 Agent 名称
            metadata: 额外元数据
            project_id: 项目ID，默认使用当前项目
            filename: 自定义文件名（用于目录类型的产出物）
            
        Returns:
            产出物记录
        """
        pid = project_id or self._current_project
        if not pid:
            raise ValueError("未选择项目。请先调用 create_project 或 load_project")
        
        phase = self.ARTIFACT_PHASE_MAP[artifact_type]
        manifest = self._load_manifest(pid)
        
        # 确定文件路径
        phase_dir = self.base_dir / pid / phase.value
        
        if artifact_type in self.DIRECTORY_ARTIFACTS:
            # 目录类型
            subdir = phase_dir / artifact_type.value
            subdir.mkdir(parents=True, exist_ok=True)
            
            if filename:
                filepath = subdir / filename
            else:
                filepath = subdir / "index.json"
        else:
            # 单文件类型
            filepath = phase_dir / f"{artifact_type.value}.json"
        
        # 查找现有版本
        existing = next(
            (a for a in manifest["artifacts"] 
             if a["type"] == artifact_type.value and 
             (not filename or a.get("metadata", {}).get("filename") == filename)),
            None
        )
        version = (existing["version"] + 1) if existing else 1
        
        # 序列化数据
        if isinstance(data, str):
            content = data
            filepath = filepath.with_suffix('.txt') if not filepath.suffix else filepath
        else:
            content = json.dumps(data, ensure_ascii=False, indent=2)
        
        # 保存文件
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        
        # 计算校验和
        checksum = hashlib.md5(content.encode()).hexdigest()
        
        # 创建产出物记录
        artifact = Artifact(
            id=str(uuid.uuid4())[:8],
            type=artifact_type.value,
            phase=phase.value,
            agent_name=agent_name,
            created_at=existing["created_at"] if existing else datetime.now().isoformat(),
            updated_at=datetime.now().isoformat(),
            version=version,
            filepath=str(filepath.relative_to(self.base_dir / pid)),
            file_size=len(content.encode()),
            checksum=checksum,
            metadata={**(metadata or {}), "filename": filename} if filename else metadata
        )
        
        # 更新清单
        if existing:
            manifest["artifacts"] = [
                a for a in manifest["artifacts"] 
                if not (a["type"] == artifact_type.value and 
                       (not filename or a.get("metadata", {}).get("filename") == filename))
            ]
        manifest["artifacts"].append(artifact.to_dict())
        manifest["updated_at"] = datetime.now().isoformat()
        
        self._save_manifest(pid, manifest)
        
        print(f"💾 已保存: {artifact_type.value} (v{version}) by {agent_name}")
        
        return artifact
    
    def save_file(
        self,
        artifact_type: ArtifactType,
        filename: str,
        content: Union[str, bytes],
        agent_name: str,
        metadata: Optional[Dict] = None,
        project_id: Optional[str] = None
    ) -> str:
        """
        保存文件到产出物目录（用于图片、文本文件等）
        
        Args:
            artifact_type: 产出物类型（必须是目录类型）
            filename: 文件名
            content: 文件内容
            agent_name: Agent 名称
            metadata: 元数据
            project_id: 项目ID
            
        Returns:
            文件路径
        """
        if artifact_type not in self.DIRECTORY_ARTIFACTS:
            raise ValueError(f"{artifact_type} 不是目录类型的产出物")
        
        pid = project_id or self._current_project
        if not pid:
            raise ValueError("未选择项目")
        
        phase = self.ARTIFACT_PHASE_MAP[artifact_type]
        subdir = self.base_dir / pid / phase.value / artifact_type.value
        subdir.mkdir(parents=True, exist_ok=True)
        
        filepath = subdir / filename
        
        # 保存文件
        mode = 'wb' if isinstance(content, bytes) else 'w'
        encoding = None if isinstance(content, bytes) else 'utf-8'
        with open(filepath, mode, encoding=encoding) as f:
            f.write(content)
        
        # 更新索引
        self._update_directory_index(pid, artifact_type, agent_name, metadata)
        
        print(f"💾 已保存文件: {filepath.relative_to(self.base_dir)}")
        
        return str(filepath)
    
    def _update_directory_index(
        self, 
        project_id: str, 
        artifact_type: ArtifactType,
        agent_name: str,
        metadata: Optional[Dict] = None
    ):
        """更新目录类型产出物的索引"""
        phase = self.ARTIFACT_PHASE_MAP[artifact_type]
        subdir = self.base_dir / project_id / phase.value / artifact_type.value
        
        # 收集目录中的所有文件
        files = []
        for f in subdir.iterdir():
            if f.is_file() and f.name != "index.json":
                files.append({
                    "filename": f.name,
                    "size": f.stat().st_size,
                    "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat()
                })
        
        index_data = {
            "type": artifact_type.value,
            "file_count": len(files),
            "files": sorted(files, key=lambda x: x["filename"]),
            "updated_at": datetime.now().isoformat()
        }
        
        # 保存索引
        self.save_artifact(
            artifact_type=artifact_type,
            data=index_data,
            agent_name=agent_name,
            metadata=metadata,
            project_id=project_id
        )
    
    def load_artifact(
        self,
        artifact_type: ArtifactType,
        project_id: Optional[str] = None,
        version: Optional[int] = None
    ) -> Optional[Dict]:
        """
        加载产出物
        
        Args:
            artifact_type: 产出物类型
            project_id: 项目ID
            version: 指定版本（默认最新）
            
        Returns:
            包含产出物信息和数据的字典
        """
        pid = project_id or self._current_project
        if not pid:
            return None
        
        manifest = self._load_manifest(pid)
        
        # 查找产出物记录
        matching = [
            a for a in manifest["artifacts"] 
            if a["type"] == artifact_type.value
        ]
        
        if not matching:
            return None
        
        # 按版本排序
        matching.sort(key=lambda x: x["version"], reverse=True)
        
        if version:
            artifact_info = next((a for a in matching if a["version"] == version), None)
        else:
            artifact_info = matching[0]
        
        if not artifact_info:
            return None
        
        filepath = self.base_dir / pid / artifact_info["filepath"]
        if not filepath.exists():
            return None
        
        # 读取数据
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 尝试解析 JSON
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            data = content
        
        return {
            "artifact": artifact_info,
            "data": data,
            "filepath": str(filepath)
        }
    
    def load_file(
        self,
        artifact_type: ArtifactType,
        filename: str,
        project_id: Optional[str] = None,
        binary: bool = False
    ) -> Optional[Union[str, bytes]]:
        """
        加载目录中的单个文件
        
        Args:
            artifact_type: 产出物类型
            filename: 文件名
            project_id: 项目ID
            binary: 是否以二进制模式读取
            
        Returns:
            文件内容
        """
        pid = project_id or self._current_project
        if not pid:
            return None
        
        phase = self.ARTIFACT_PHASE_MAP[artifact_type]
        filepath = self.base_dir / pid / phase.value / artifact_type.value / filename
        
        if not filepath.exists():
            return None
        
        mode = 'rb' if binary else 'r'
        encoding = None if binary else 'utf-8'
        with open(filepath, mode, encoding=encoding) as f:
            return f.read()
    
    def list_artifacts(
        self,
        phase: Optional[OutputPhase] = None,
        project_id: Optional[str] = None
    ) -> List[Dict]:
        """
        列出产出物
        
        Args:
            phase: 筛选阶段
            project_id: 项目ID
            
        Returns:
            产出物列表
        """
        pid = project_id or self._current_project
        if not pid:
            return []
        
        manifest = self._load_manifest(pid)
        artifacts = manifest["artifacts"]
        
        if phase:
            artifacts = [a for a in artifacts if a["phase"] == phase.value]
        
        return artifacts
    
    def get_artifact_path(
        self,
        artifact_type: ArtifactType,
        project_id: Optional[str] = None
    ) -> Optional[Path]:
        """获取产出物文件路径"""
        result = self.load_artifact(artifact_type, project_id)
        if result:
            return Path(result["filepath"])
        return None
    
    # ============ 审核管理 ============
    
    def save_review(
        self,
        phase: OutputPhase,
        status: Union[str, ReviewStatus],
        feedback: str,
        reviewer: str = "human",
        project_id: Optional[str] = None
    ) -> Dict:
        """
        保存审核记录
        
        Args:
            phase: 审核的阶段
            status: 审核状态
            feedback: 审核反馈
            reviewer: 审核者
            project_id: 项目ID
            
        Returns:
            审核记录
        """
        pid = project_id or self._current_project
        if not pid:
            raise ValueError("未选择项目")
        
        if isinstance(status, ReviewStatus):
            status = status.value
        
        manifest = self._load_manifest(pid)
        
        # 创建审核记录
        review = {
            "id": str(uuid.uuid4())[:8],
            "phase": phase.value,
            "status": status,
            "feedback": feedback,
            "reviewer": reviewer,
            "timestamp": datetime.now().isoformat(),
            "artifacts_reviewed": [
                a["id"] for a in manifest["artifacts"] if a["phase"] == phase.value
            ]
        }
        
        # 保存审核文件
        review_file = (
            self.base_dir / pid / "reviews" / 
            f"review_{phase.value}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(review_file, 'w', encoding='utf-8') as f:
            json.dump(review, f, ensure_ascii=False, indent=2)
        
        # 更新清单
        manifest["review_history"].append(review)
        
        # 如果审核通过，推进阶段
        if status == ReviewStatus.APPROVED.value or status == "approved":
            phase_order = [OutputPhase.ANALYSIS, OutputPhase.SCREENPLAY, OutputPhase.VISUAL]
            try:
                current_idx = phase_order.index(phase)
                if current_idx < len(phase_order) - 1:
                    manifest["current_phase"] = phase_order[current_idx + 1].value
                    print(f"✅ 审核通过，进入下一阶段: {manifest['current_phase']}")
            except ValueError:
                pass
        
        manifest["updated_at"] = datetime.now().isoformat()
        self._save_manifest(pid, manifest)
        
        status_emoji = {
            "approved": "✅",
            "revision_requested": "🔄",
            "rejected": "❌",
            "pending": "⏳"
        }.get(status, "📋")
        
        print(f"{status_emoji} 审核记录已保存: {phase.value} - {status}")
        
        return review
    
    def get_review_history(
        self,
        phase: Optional[OutputPhase] = None,
        project_id: Optional[str] = None
    ) -> List[Dict]:
        """获取审核历史"""
        pid = project_id or self._current_project
        if not pid:
            return []
        
        manifest = self._load_manifest(pid)
        history = manifest["review_history"]
        
        if phase:
            history = [r for r in history if r["phase"] == phase.value]
        
        return sorted(history, key=lambda x: x["timestamp"], reverse=True)
    
    # ============ 状态管理 ============
    
    def save_checkpoint(
        self,
        state: Dict,
        name: Optional[str] = None,
        project_id: Optional[str] = None
    ) -> str:
        """
        保存状态检查点
        
        Args:
            state: 状态数据
            name: 检查点名称
            project_id: 项目ID
            
        Returns:
            检查点文件路径
        """
        pid = project_id or self._current_project
        if not pid:
            raise ValueError("未选择项目")
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        name_part = f"_{name}" if name else ""
        checkpoint_file = (
            self.base_dir / pid / "state" /
            f"checkpoint{name_part}_{timestamp}.json"
        )
        
        checkpoint_data = {
            "timestamp": datetime.now().isoformat(),
            "name": name,
            "state": state
        }
        
        with open(checkpoint_file, 'w', encoding='utf-8') as f:
            json.dump(checkpoint_data, f, ensure_ascii=False, indent=2)
        
        print(f"💾 检查点已保存: {checkpoint_file.name}")
        
        return str(checkpoint_file)
    
    def load_checkpoint(
        self,
        name: Optional[str] = None,
        project_id: Optional[str] = None
    ) -> Optional[Dict]:
        """
        加载检查点
        
        Args:
            name: 检查点名称（None 表示最新）
            project_id: 项目ID
            
        Returns:
            检查点数据
        """
        pid = project_id or self._current_project
        if not pid:
            return None
        
        state_dir = self.base_dir / pid / "state"
        
        if name:
            # 查找指定名称的检查点
            checkpoints = list(state_dir.glob(f"checkpoint_{name}_*.json"))
        else:
            # 获取所有检查点
            checkpoints = list(state_dir.glob("checkpoint_*.json"))
        
        if not checkpoints:
            return None
        
        # 按修改时间排序，取最新
        latest = max(checkpoints, key=lambda p: p.stat().st_mtime)
        
        with open(latest, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        print(f"📂 已加载检查点: {latest.name}")
        
        return data
    
    def list_checkpoints(self, project_id: Optional[str] = None) -> List[Dict]:
        """列出所有检查点"""
        pid = project_id or self._current_project
        if not pid:
            return []
        
        state_dir = self.base_dir / pid / "state"
        checkpoints = []
        
        for f in state_dir.glob("checkpoint_*.json"):
            try:
                with open(f, 'r', encoding='utf-8') as file:
                    data = json.load(file)
                checkpoints.append({
                    "filename": f.name,
                    "filepath": str(f),
                    "name": data.get("name"),
                    "timestamp": data.get("timestamp"),
                    "size": f.stat().st_size
                })
            except Exception:
                pass
        
        return sorted(checkpoints, key=lambda x: x["timestamp"] or "", reverse=True)
    
    # ============ 便捷方法 ============
    
    def get_project_summary(self, project_id: Optional[str] = None) -> Dict:
        """获取项目摘要"""
        pid = project_id or self._current_project
        if not pid:
            return {}
        
        manifest = self._load_manifest(pid)
        
        # 按阶段统计产出物
        phase_stats = {}
        for phase in OutputPhase:
            if phase not in [OutputPhase.REVIEW, OutputPhase.STATE]:
                artifacts = [a for a in manifest["artifacts"] if a["phase"] == phase.value]
                phase_stats[phase.value] = {
                    "count": len(artifacts),
                    "types": list(set(a["type"] for a in artifacts))
                }
        
        return {
            "project_id": manifest["project_id"],
            "project_name": manifest["project_name"],
            "created_at": manifest["created_at"],
            "updated_at": manifest["updated_at"],
            "current_phase": manifest["current_phase"],
            "total_artifacts": len(manifest["artifacts"]),
            "total_reviews": len(manifest["review_history"]),
            "phase_stats": phase_stats
        }
    
    def export_project(
        self,
        output_path: str,
        project_id: Optional[str] = None
    ) -> str:
        """导出项目为压缩包"""
        pid = project_id or self._current_project
        if not pid:
            raise ValueError("未选择项目")
        
        project_dir = self.base_dir / pid
        output_file = Path(output_path)
        
        # 创建压缩包
        shutil.make_archive(
            str(output_file.with_suffix('')),
            'zip',
            project_dir
        )
        
        final_path = str(output_file.with_suffix('.zip'))
        print(f"📦 项目已导出: {final_path}")
        
        return final_path
    
    # ============ 私有方法 ============
    
    def _save_manifest(self, project_id: str, manifest: ProjectManifest):
        """保存清单文件"""
        manifest_path = self.base_dir / project_id / "manifest.json"
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
    
    def _load_manifest(self, project_id: str) -> ProjectManifest:
        """加载清单文件"""
        manifest_path = self.base_dir / project_id / "manifest.json"
        with open(manifest_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def get_project_dir(self, project_id: Optional[str] = None) -> Optional[Path]:
        """获取项目目录"""
        pid = project_id or self._current_project
        return self.base_dir / pid if pid else None


# ============ 工具函数 ============

def create_output_manager(base_dir: str = "./output") -> OutputManager:
    """创建输出管理器实例"""
    return OutputManager(base_dir)


# 全局单例（可选使用）
_default_manager: Optional[OutputManager] = None


def get_output_manager(base_dir: str = "./output") -> OutputManager:
    """获取或创建默认输出管理器"""
    global _default_manager
    if _default_manager is None:
        _default_manager = OutputManager(base_dir)
    return _default_manager

