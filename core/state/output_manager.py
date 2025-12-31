"""
统一输出管理器
管理所有 Agent 的输出文件和状态

使用示例:
    from schemas.output_manager import OutputManager, ArtifactType, OutputPhase
    
    # 初始化管理器（使用当前工作目录）
    output_mgr = OutputManager()
    
    # 或指定工作目录
    output_mgr = OutputManager("/path/to/novel_project")
    
    # 初始化项目（首次使用）
    output_mgr.init_project("三体改编", source_novel="三体.txt")
    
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
    STYLE_ANCHOR = "style_anchor"
    PLOT_STRUCTURE = "plot_structure"
    WORLDBUILDING = "worldbuilding"
    STORYLINES = "storylines"
    SCENES = "scenes"  # 场景提取
    ANALYSIS_REPORT = "analysis_report"
    VIRAL_MOMENTS = "viral_moments"  # 爆点识别结果
    
    # Phase 2 - 剧本阶段
    SCREENPLAY = "screenplay"
    DIALOGUES = "dialogues"
    EPISODE_STRUCTURE = "episode_structure"
    SCREENPLAY_REPORT = "screenplay_report"
    SHORT_DRAMA = "short_drama"  # 短剧适配结果
    VIDEO_CLIPS = "video_clips"  # 短视频切片规划
    
    # Phase 2.5 - 配音阶段
    VOICE_PROFILES = "voice_profiles"
    VOICE_SCRIPTS = "voice_scripts"
    
    # Phase 3 - 视觉阶段
    STORYBOARDS = "storyboards"
    STORYBOARD = "storyboard"  # 单数形式兼容
    CHARACTER_DESIGNS = "character_designs"
    SCENE_RENDERS = "scene_renders"
    VISUAL_REPORT = "visual_report"
    ANIME_ENHANCED_STORYBOARD = "anime_enhanced_storyboard"  # 动漫特效增强分镜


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
    
    工作目录即项目目录，一个小说项目对应一个工作目录。
    
    目录结构:
        ./                          # 工作目录（项目根目录）
        ├── manifest.json           # 项目清单
        ├── phase1_analysis/        # 分析阶段输出
        │   ├── chapters/           # 章节文件
        │   ├── characters.json
        │   └── ...
        ├── phase2_screenplay/      # 剧本阶段输出
        ├── phase3_visual/          # 视觉阶段输出
        │   ├── storyboards/
        │   ├── character_designs/
        │   └── scene_renders/
        ├── reviews/                # 审核记录
        └── state/                  # 状态检查点
    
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
        ArtifactType.STYLE_ANCHOR: OutputPhase.ANALYSIS,
        ArtifactType.PLOT_STRUCTURE: OutputPhase.ANALYSIS,
        ArtifactType.WORLDBUILDING: OutputPhase.ANALYSIS,
        ArtifactType.STORYLINES: OutputPhase.ANALYSIS,
        ArtifactType.SCENES: OutputPhase.ANALYSIS,
        ArtifactType.ANALYSIS_REPORT: OutputPhase.ANALYSIS,
        ArtifactType.VIRAL_MOMENTS: OutputPhase.ANALYSIS,
        # Phase 2
        ArtifactType.SCREENPLAY: OutputPhase.SCREENPLAY,
        ArtifactType.DIALOGUES: OutputPhase.SCREENPLAY,
        ArtifactType.EPISODE_STRUCTURE: OutputPhase.SCREENPLAY,
        ArtifactType.SCREENPLAY_REPORT: OutputPhase.SCREENPLAY,
        ArtifactType.SHORT_DRAMA: OutputPhase.SCREENPLAY,
        ArtifactType.VIDEO_CLIPS: OutputPhase.SCREENPLAY,
        # Phase 2.5 - 配音
        ArtifactType.VOICE_PROFILES: OutputPhase.SCREENPLAY,
        ArtifactType.VOICE_SCRIPTS: OutputPhase.SCREENPLAY,
        # Phase 3
        ArtifactType.STORYBOARDS: OutputPhase.VISUAL,
        ArtifactType.STORYBOARD: OutputPhase.VISUAL,
        ArtifactType.CHARACTER_DESIGNS: OutputPhase.VISUAL,
        ArtifactType.SCENE_RENDERS: OutputPhase.VISUAL,
        ArtifactType.VISUAL_REPORT: OutputPhase.VISUAL,
        ArtifactType.ANIME_ENHANCED_STORYBOARD: OutputPhase.VISUAL,
    }
    
    # 目录类型的产出物
    DIRECTORY_ARTIFACTS = {
        ArtifactType.CHAPTERS,
        ArtifactType.STORYBOARDS,
        ArtifactType.CHARACTER_DESIGNS,
        ArtifactType.SCENE_RENDERS,
    }
    
    def __init__(self, work_dir: Optional[str] = None):
        """
        初始化输出管理器
        
        Args:
            work_dir: 工作目录，默认为当前工作目录 (os.getcwd())
        """
        if work_dir:
            self.root_dir = Path(work_dir).resolve()
        else:
            self.root_dir = Path.cwd()
        
        self.root_dir.mkdir(parents=True, exist_ok=True)
    
    @property
    def manifest_path(self) -> Path:
        """清单文件路径"""
        return self.root_dir / "manifest.json"
    
    @property
    def is_initialized(self) -> bool:
        """项目是否已初始化"""
        return self.manifest_path.exists()
    
    # ============ 项目管理 ============
    
    def init_project(
        self, 
        project_name: str, 
        source_novel: str = "",
        settings: Optional[Dict] = None,
        force: bool = False
    ) -> ProjectManifest:
        """
        初始化项目（在当前工作目录创建项目结构）
        
        Args:
            project_name: 项目名称
            source_novel: 源小说文件路径
            settings: 项目设置
            force: 强制重新初始化（会覆盖现有清单）
            
        Returns:
            项目清单
        """
        if self.is_initialized and not force:
            print(f"⚠️ 项目已存在，使用 force=True 强制重新初始化")
            return self.load_manifest()
        
        # 创建目录结构
        directories = [
            self.root_dir / OutputPhase.ANALYSIS.value / "chapters",
            self.root_dir / OutputPhase.SCREENPLAY.value,
            self.root_dir / OutputPhase.VISUAL.value / "storyboards",
            self.root_dir / OutputPhase.VISUAL.value / "character_designs",
            self.root_dir / OutputPhase.VISUAL.value / "scene_renders",
            self.root_dir / OutputPhase.REVIEW.value,
            self.root_dir / OutputPhase.STATE.value,
        ]
        
        for d in directories:
            d.mkdir(parents=True, exist_ok=True)
        
        # 创建清单
        manifest: ProjectManifest = {
            "project_name": project_name,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "source_novel": source_novel,
            "current_phase": OutputPhase.ANALYSIS.value,
            "artifacts": [],
            "review_history": [],
            "settings": settings or {}
        }
        
        self._save_manifest(manifest)
        
        print(f"✅ 项目已初始化: {project_name}")
        print(f"   目录: {self.root_dir}")
        
        return manifest
    
    def load_manifest(self) -> ProjectManifest:
        """
        加载项目清单
        
        Returns:
            项目清单
        """
        if not self.is_initialized:
            raise ValueError(f"项目未初始化，请先调用 init_project()")
        
        manifest = self._load_manifest()
        
        print(f"✅ 已加载项目: {manifest['project_name']}")
        print(f"   当前阶段: {manifest['current_phase']}")
        print(f"   产出物数量: {len(manifest['artifacts'])}")
        
        return manifest
    
    def ensure_initialized(self, project_name: str = "unnamed_project", **kwargs) -> ProjectManifest:
        """
        确保项目已初始化，如果未初始化则自动初始化
        
        Args:
            project_name: 项目名称（仅在需要初始化时使用）
            **kwargs: 传递给 init_project 的其他参数
            
        Returns:
            项目清单
        """
        if self.is_initialized:
            return self._load_manifest()
        return self.init_project(project_name, **kwargs)
    
    # ============ 产出物管理 ============
    
    def save_artifact(
        self,
        artifact_type: ArtifactType,
        data: Any,
        agent_name: str,
        metadata: Optional[Dict] = None,
        filename: Optional[str] = None
    ) -> Artifact:
        """
        保存 Agent 产出物
        
        Args:
            artifact_type: 产出物类型
            data: 数据内容 (dict, list, str)
            agent_name: 产生该数据的 Agent 名称
            metadata: 额外元数据
            filename: 自定义文件名（用于目录类型的产出物）
            
        Returns:
            产出物记录
        """
        self._ensure_project()
        
        phase = self.ARTIFACT_PHASE_MAP[artifact_type]
        manifest = self._load_manifest()
        
        # 确定文件路径
        phase_dir = self.root_dir / phase.value
        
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
            filepath=str(filepath.relative_to(self.root_dir)),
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
        
        self._save_manifest(manifest)
        
        print(f"💾 已保存: {artifact_type.value} (v{version}) by {agent_name}")
        
        return artifact
    
    def save_file(
        self,
        artifact_type: ArtifactType,
        filename: str,
        content: Union[str, bytes],
        agent_name: str,
        metadata: Optional[Dict] = None
    ) -> str:
        """
        保存文件到产出物目录（用于图片、文本文件等）
        
        Args:
            artifact_type: 产出物类型（必须是目录类型）
            filename: 文件名
            content: 文件内容
            agent_name: Agent 名称
            metadata: 元数据
            
        Returns:
            文件路径
        """
        if artifact_type not in self.DIRECTORY_ARTIFACTS:
            raise ValueError(f"{artifact_type} 不是目录类型的产出物")
        
        self._ensure_project()
        
        phase = self.ARTIFACT_PHASE_MAP[artifact_type]
        subdir = self.root_dir / phase.value / artifact_type.value
        subdir.mkdir(parents=True, exist_ok=True)
        
        filepath = subdir / filename
        
        # 保存文件
        mode = 'wb' if isinstance(content, bytes) else 'w'
        encoding = None if isinstance(content, bytes) else 'utf-8'
        with open(filepath, mode, encoding=encoding) as f:
            f.write(content)
        
        # 更新索引
        self._update_directory_index(artifact_type, agent_name, metadata)
        
        print(f"💾 已保存文件: {filepath.relative_to(self.root_dir)}")
        
        return str(filepath)
    
    def _update_directory_index(
        self, 
        artifact_type: ArtifactType,
        agent_name: str,
        metadata: Optional[Dict] = None
    ):
        """更新目录类型产出物的索引"""
        phase = self.ARTIFACT_PHASE_MAP[artifact_type]
        subdir = self.root_dir / phase.value / artifact_type.value
        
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
            metadata=metadata
        )
    
    def load_artifact(
        self,
        artifact_type: ArtifactType,
        version: Optional[int] = None
    ) -> Optional[Dict]:
        """
        加载产出物
        
        Args:
            artifact_type: 产出物类型
            version: 指定版本（默认最新）
            
        Returns:
            包含产出物信息和数据的字典
        """
        if not self.is_initialized:
            return None
        
        manifest = self._load_manifest()
        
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
        
        filepath = self.root_dir / artifact_info["filepath"]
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
        binary: bool = False
    ) -> Optional[Union[str, bytes]]:
        """
        加载目录中的单个文件
        
        Args:
            artifact_type: 产出物类型
            filename: 文件名
            binary: 是否以二进制模式读取
            
        Returns:
            文件内容
        """
        phase = self.ARTIFACT_PHASE_MAP[artifact_type]
        filepath = self.root_dir / phase.value / artifact_type.value / filename
        
        if not filepath.exists():
            return None
        
        mode = 'rb' if binary else 'r'
        encoding = None if binary else 'utf-8'
        with open(filepath, mode, encoding=encoding) as f:
            return f.read()
    
    def list_artifacts(
        self,
        phase: Optional[OutputPhase] = None
    ) -> List[Dict]:
        """
        列出产出物
        
        Args:
            phase: 筛选阶段
            
        Returns:
            产出物列表
        """
        if not self.is_initialized:
            return []
        
        manifest = self._load_manifest()
        artifacts = manifest["artifacts"]
        
        if phase:
            artifacts = [a for a in artifacts if a["phase"] == phase.value]
        
        return artifacts
    
    def get_artifact_path(
        self,
        artifact_type: ArtifactType
    ) -> Optional[Path]:
        """获取产出物文件路径"""
        result = self.load_artifact(artifact_type)
        if result:
            return Path(result["filepath"])
        return None
    
    def get_phase_dir(self, phase: OutputPhase) -> Path:
        """获取阶段目录路径"""
        return self.root_dir / phase.value
    
    # ============ 审核管理 ============
    
    def save_review(
        self,
        phase: OutputPhase,
        status: Union[str, ReviewStatus],
        feedback: str,
        reviewer: str = "human"
    ) -> Dict:
        """
        保存审核记录
        
        Args:
            phase: 审核的阶段
            status: 审核状态
            feedback: 审核反馈
            reviewer: 审核者
            
        Returns:
            审核记录
        """
        self._ensure_project()
        
        if isinstance(status, ReviewStatus):
            status = status.value
        
        manifest = self._load_manifest()
        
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
            self.root_dir / "reviews" / 
            f"review_{phase.value}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        review_file.parent.mkdir(parents=True, exist_ok=True)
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
        self._save_manifest(manifest)
        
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
        phase: Optional[OutputPhase] = None
    ) -> List[Dict]:
        """获取审核历史"""
        if not self.is_initialized:
            return []
        
        manifest = self._load_manifest()
        history = manifest["review_history"]
        
        if phase:
            history = [r for r in history if r["phase"] == phase.value]
        
        return sorted(history, key=lambda x: x["timestamp"], reverse=True)
    
    # ============ 状态管理 ============
    
    def save_checkpoint(
        self,
        state: Dict,
        name: Optional[str] = None
    ) -> str:
        """
        保存状态检查点
        
        Args:
            state: 状态数据
            name: 检查点名称
            
        Returns:
            检查点文件路径
        """
        self._ensure_project()
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        name_part = f"_{name}" if name else ""
        checkpoint_file = (
            self.root_dir / "state" /
            f"checkpoint{name_part}_{timestamp}.json"
        )
        checkpoint_file.parent.mkdir(parents=True, exist_ok=True)
        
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
        name: Optional[str] = None
    ) -> Optional[Dict]:
        """
        加载检查点
        
        Args:
            name: 检查点名称（None 表示最新）
            
        Returns:
            检查点数据
        """
        state_dir = self.root_dir / "state"
        
        if not state_dir.exists():
            return None
        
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
    
    def list_checkpoints(self) -> List[Dict]:
        """列出所有检查点"""
        state_dir = self.root_dir / "state"
        
        if not state_dir.exists():
            return []
        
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
    
    def get_project_summary(self) -> Dict:
        """获取项目摘要"""
        if not self.is_initialized:
            return {"initialized": False, "root_dir": str(self.root_dir)}
        
        manifest = self._load_manifest()
        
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
            "initialized": True,
            "root_dir": str(self.root_dir),
            "project_name": manifest["project_name"],
            "created_at": manifest["created_at"],
            "updated_at": manifest["updated_at"],
            "current_phase": manifest["current_phase"],
            "total_artifacts": len(manifest["artifacts"]),
            "total_reviews": len(manifest["review_history"]),
            "phase_stats": phase_stats
        }
    
    def export_project(self, output_path: str) -> str:
        """导出项目为压缩包"""
        self._ensure_project()
        
        output_file = Path(output_path)
        
        # 创建压缩包
        shutil.make_archive(
            str(output_file.with_suffix('')),
            'zip',
            self.root_dir
        )
        
        final_path = str(output_file.with_suffix('.zip'))
        print(f"📦 项目已导出: {final_path}")
        
        return final_path
    
    def set_current_phase(self, phase: OutputPhase):
        """手动设置当前阶段"""
        self._ensure_project()
        manifest = self._load_manifest()
        manifest["current_phase"] = phase.value
        manifest["updated_at"] = datetime.now().isoformat()
        self._save_manifest(manifest)
        print(f"📌 当前阶段已设置为: {phase.value}")
    
    def get_current_phase(self) -> Optional[OutputPhase]:
        """获取当前阶段"""
        if not self.is_initialized:
            return None
        manifest = self._load_manifest()
        phase_value = manifest.get("current_phase")
        if phase_value:
            return OutputPhase(phase_value)
        return None
    
    # ============ 私有方法 ============
    
    def _ensure_project(self):
        """确保项目已初始化"""
        if not self.is_initialized:
            raise ValueError(f"项目未初始化，请先调用 init_project()")
    
    def _save_manifest(self, manifest: ProjectManifest):
        """保存清单文件"""
        with open(self.manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
    
    def _load_manifest(self) -> ProjectManifest:
        """加载清单文件"""
        with open(self.manifest_path, 'r', encoding='utf-8') as f:
            return json.load(f)


# ============ 工具函数 ============

def create_output_manager(work_dir: Optional[str] = None) -> OutputManager:
    """创建输出管理器实例"""
    return OutputManager(work_dir)


# 全局单例（可选使用）
_default_manager: Optional[OutputManager] = None


def get_output_manager(work_dir: Optional[str] = None) -> OutputManager:
    """获取或创建默认输出管理器"""
    global _default_manager
    if _default_manager is None:
        _default_manager = OutputManager(work_dir)
    return _default_manager
