"""
[SAVE] CheckpointManager - 执行检查点管理器

用于保存和恢复 NovelAnalyzerOrchestrator 的执行状态，
支持中断恢复和执行记录追溯。

使用示例:
    from agents.novel_analyzer.checkpoint import CheckpointManager
    
    manager = CheckpointManager()
    
    # 创建检查点
    checkpoint = manager.create_checkpoint(execution_id, source_file, content)
    
    # 保存阶段结果
    manager.save_phase_result(execution_id, "phase1", result_dict)
    
    # 恢复检查点
    checkpoint = manager.find_incomplete_by_source(source_file, content_hash)
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import AnalysisPhase


class ExecutionCheckpoint:
    """
    执行检查点 - 用于中断恢复
    
    存储单次分析执行的完整状态，包括：
    - 执行标识和元信息
    - 各阶段的执行结果
    - 当前进度和完成状态
    - 故事信息（标题、概要）用于项目列表展示
    - 任务输出目录（UUID 目录路径）
    """
    
    def __init__(
        self,
        execution_id: str,
        source_file: Optional[str] = None,
        content_hash: str = "",
        created_at: Optional[str] = None,
        updated_at: Optional[str] = None,
        current_phase: str = "idle",
        completed_phases: Optional[List[str]] = None,
        phase_results: Optional[Dict[str, Any]] = None,
        is_completed: bool = False,
        content_length: int = 0,
        error_message: Optional[str] = None,
        # 故事信息（用于项目列表展示）
        story_title: Optional[str] = None,
        story_summary: Optional[str] = None,
        # 任务输出目录
        task_output_dir: Optional[str] = None,
    ):
        self.execution_id = execution_id
        self.source_file = source_file
        self.content_hash = content_hash
        self.created_at = created_at or datetime.utcnow().isoformat() + "Z"
        self.updated_at = updated_at or self.created_at
        self.current_phase = current_phase
        self.completed_phases = completed_phases or []
        self.phase_results = phase_results or {}
        self.is_completed = is_completed
        self.content_length = content_length
        self.error_message = error_message
        # 故事信息
        self.story_title = story_title
        self.story_summary = story_summary
        # 任务输出目录
        self.task_output_dir = task_output_dir
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "execution_id": self.execution_id,
            "source_file": self.source_file,
            "content_hash": self.content_hash,
            "content_length": self.content_length,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "current_phase": self.current_phase,
            "completed_phases": self.completed_phases,
            "phase_results": self.phase_results,
            "is_completed": self.is_completed,
            "error_message": self.error_message,
            # 故事信息
            "story_title": self.story_title,
            "story_summary": self.story_summary,
            # 任务输出目录
            "task_output_dir": self.task_output_dir,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExecutionCheckpoint":
        """从字典创建"""
        return cls(
            execution_id=data.get("execution_id", ""),
            source_file=data.get("source_file"),
            content_hash=data.get("content_hash", ""),
            content_length=data.get("content_length", 0),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
            current_phase=data.get("current_phase", "idle"),
            completed_phases=data.get("completed_phases", []),
            phase_results=data.get("phase_results", {}),
            is_completed=data.get("is_completed", False),
            error_message=data.get("error_message"),
            # 故事信息
            story_title=data.get("story_title"),
            story_summary=data.get("story_summary"),
            # 任务输出目录
            task_output_dir=data.get("task_output_dir"),
        )
    
    def get_summary(self) -> Dict[str, Any]:
        """获取检查点摘要（用于项目列表展示）"""
        return {
            "execution_id": self.execution_id,
            "source_file": self.source_file,
            "current_phase": self.current_phase,
            "completed_phases": self.completed_phases,
            "is_completed": self.is_completed,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            # 故事信息（用于项目列表展示）
            "story_title": self.story_title,
            "story_summary": self.story_summary,
            # 任务输出目录
            "task_output_dir": self.task_output_dir,
        }


class CheckpointManager:
    """
    执行检查点管理器
    
    负责：
    - 创建和保存执行检查点
    - 加载和恢复检查点
    - 查找未完成的检查点
    - 清理过期检查点
    """
    
    def __init__(self, checkpoint_dir: str = "./.novel_analyzer_checkpoints"):
        """
        初始化检查点管理器
        
        Args:
            checkpoint_dir: 检查点存储目录
        """
        self.checkpoint_dir = Path(checkpoint_dir)
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
    
    # ========================================================================
    # 核心方法
    # ========================================================================
    
    def create_checkpoint(
        self,
        execution_id: str,
        source_file: Optional[str],
        content: str,
        task_output_dir: Optional[str] = None,
    ) -> ExecutionCheckpoint:
        """
        创建新的执行检查点
        
        Args:
            execution_id: 执行 ID（UUID）
            source_file: 源文件路径
            content: 小说内容
            task_output_dir: 任务输出目录（UUID 目录路径）
            
        Returns:
            创建的检查点对象
        """
        content_hash = self._compute_content_hash(content)
        
        checkpoint = ExecutionCheckpoint(
            execution_id=execution_id,
            source_file=source_file,
            content_hash=content_hash,
            content_length=len(content),
            current_phase=AnalysisPhase.LOADING.value,
            completed_phases=[],
            phase_results={},
            is_completed=False,
            task_output_dir=task_output_dir,
        )
        
        self._save_checkpoint(checkpoint)
        return checkpoint
    
    def save_phase_result(
        self,
        execution_id: str,
        phase: str,
        result: Dict[str, Any],
        next_phase: Optional[str] = None,
    ) -> Optional[ExecutionCheckpoint]:
        """
        保存某个 Phase 的执行结果
        
        Args:
            execution_id: 执行 ID
            phase: 阶段名称 (e.g., "phase1", "phase2")
            result: 阶段执行结果
            next_phase: 下一阶段（可选）
            
        Returns:
            更新后的检查点，如果失败返回 None
        """
        checkpoint = self.load_checkpoint(execution_id)
        if not checkpoint:
            return None
        
        # 更新结果
        checkpoint.phase_results[phase] = result
        
        # 更新完成阶段
        if phase not in checkpoint.completed_phases:
            checkpoint.completed_phases.append(phase)
        
        # 更新当前阶段
        if next_phase:
            checkpoint.current_phase = next_phase
        
        # 更新时间戳
        checkpoint.updated_at = datetime.utcnow().isoformat() + "Z"
        
        self._save_checkpoint(checkpoint)
        return checkpoint
    
    def load_checkpoint(self, execution_id: str) -> Optional[ExecutionCheckpoint]:
        """
        加载检查点
        
        Args:
            execution_id: 执行 ID
            
        Returns:
            检查点对象，如果不存在返回 None
        """
        checkpoint_path = self._get_checkpoint_path(execution_id)
        if not checkpoint_path.exists():
            return None
        
        try:
            with open(checkpoint_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return ExecutionCheckpoint.from_dict(data)
        except Exception:
            return None
    
    def find_incomplete_by_source(
        self,
        source_file: Optional[str],
        content_hash: str,
    ) -> Optional[ExecutionCheckpoint]:
        """
        根据源文件和内容 hash 查找未完成的检查点
        
        用于自动恢复：当用户再次分析同一个文件时，
        检测是否存在之前未完成的执行。
        
        Args:
            source_file: 源文件路径
            content_hash: 内容 hash
            
        Returns:
            未完成的检查点，如果不存在返回 None
        """
        for checkpoint_file in self.checkpoint_dir.glob("*.checkpoint.json"):
            try:
                with open(checkpoint_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                checkpoint = ExecutionCheckpoint.from_dict(data)
                
                # 检查是否匹配且未完成
                if (
                    not checkpoint.is_completed
                    and checkpoint.content_hash == content_hash
                ):
                    # 如果 source_file 匹配或者都为 None
                    if source_file == checkpoint.source_file or (
                        source_file is None and checkpoint.source_file is None
                    ):
                        return checkpoint
            except Exception:
                continue
        
        return None
    
    def mark_completed(self, execution_id: str) -> Optional[ExecutionCheckpoint]:
        """
        标记执行完成
        
        Args:
            execution_id: 执行 ID
            
        Returns:
            更新后的检查点
        """
        checkpoint = self.load_checkpoint(execution_id)
        if not checkpoint:
            return None
        
        checkpoint.is_completed = True
        checkpoint.current_phase = AnalysisPhase.COMPLETED.value
        checkpoint.updated_at = datetime.utcnow().isoformat() + "Z"
        
        self._save_checkpoint(checkpoint)
        return checkpoint
    
    def mark_failed(
        self,
        execution_id: str,
        error_message: str,
    ) -> Optional[ExecutionCheckpoint]:
        """
        标记执行失败
        
        Args:
            execution_id: 执行 ID
            error_message: 错误信息
            
        Returns:
            更新后的检查点
        """
        checkpoint = self.load_checkpoint(execution_id)
        if not checkpoint:
            return None
        
        checkpoint.current_phase = AnalysisPhase.FAILED.value
        checkpoint.error_message = error_message
        checkpoint.updated_at = datetime.utcnow().isoformat() + "Z"
        
        self._save_checkpoint(checkpoint)
        return checkpoint
    
    def update_story_info(
        self,
        execution_id: str,
        story_title: Optional[str] = None,
        story_summary: Optional[str] = None,
    ) -> Optional[ExecutionCheckpoint]:
        """
        更新故事信息（标题和概要）
        
        在 Phase 1 完成后调用，用于保存从 HighlightAgent 获取的故事信息，
        以便在项目列表中展示。
        
        Args:
            execution_id: 执行 ID
            story_title: 故事标题
            story_summary: 故事概要
            
        Returns:
            更新后的检查点
        """
        checkpoint = self.load_checkpoint(execution_id)
        if not checkpoint:
            return None
        
        if story_title is not None:
            checkpoint.story_title = story_title
        if story_summary is not None:
            checkpoint.story_summary = story_summary
        
        checkpoint.updated_at = datetime.utcnow().isoformat() + "Z"
        
        self._save_checkpoint(checkpoint)
        return checkpoint
    
    def delete_checkpoint(self, execution_id: str) -> bool:
        """
        删除检查点
        
        Args:
            execution_id: 执行 ID
            
        Returns:
            是否成功删除
        """
        checkpoint_path = self._get_checkpoint_path(execution_id)
        if checkpoint_path.exists():
            try:
                checkpoint_path.unlink()
                return True
            except Exception:
                return False
        return False
    
    def list_all_checkpoints(self) -> List[ExecutionCheckpoint]:
        """
        列出所有检查点
        
        Returns:
            检查点列表
        """
        checkpoints = []
        for checkpoint_file in self.checkpoint_dir.glob("*.checkpoint.json"):
            try:
                with open(checkpoint_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                checkpoints.append(ExecutionCheckpoint.from_dict(data))
            except Exception:
                continue
        
        # 按创建时间排序（最新的在前）
        checkpoints.sort(key=lambda c: c.created_at, reverse=True)
        return checkpoints
    
    def list_incomplete_checkpoints(self) -> List[ExecutionCheckpoint]:
        """
        列出所有未完成的检查点
        
        Returns:
            未完成的检查点列表
        """
        return [cp for cp in self.list_all_checkpoints() if not cp.is_completed]
    
    def cleanup_completed(self, older_than_days: int = 7) -> int:
        """
        清理指定天数前已完成的检查点
        
        Args:
            older_than_days: 清理多少天前的检查点
            
        Returns:
            清理的检查点数量
        """
        from datetime import timedelta
        
        cutoff_time = datetime.utcnow() - timedelta(days=older_than_days)
        cleaned_count = 0
        
        for checkpoint in self.list_all_checkpoints():
            if checkpoint.is_completed:
                try:
                    updated_at = datetime.fromisoformat(
                        checkpoint.updated_at.replace("Z", "+00:00")
                    ).replace(tzinfo=None)
                    
                    if updated_at < cutoff_time:
                        if self.delete_checkpoint(checkpoint.execution_id):
                            cleaned_count += 1
                except Exception:
                    continue
        
        return cleaned_count
    
    def cleanup_failed(self) -> int:
        """
        清理所有失败的检查点
        
        Returns:
            清理的检查点数量
        """
        cleaned_count = 0
        
        for checkpoint in self.list_all_checkpoints():
            if checkpoint.current_phase == AnalysisPhase.FAILED.value:
                if self.delete_checkpoint(checkpoint.execution_id):
                    cleaned_count += 1
        
        return cleaned_count
    
    # ========================================================================
    # 内部方法
    # ========================================================================
    
    def _get_checkpoint_path(self, execution_id: str) -> Path:
        """获取检查点文件路径"""
        return self.checkpoint_dir / f"{execution_id}.checkpoint.json"
    
    def _save_checkpoint(self, checkpoint: ExecutionCheckpoint) -> bool:
        """保存检查点到文件"""
        checkpoint_path = self._get_checkpoint_path(checkpoint.execution_id)
        try:
            with open(checkpoint_path, 'w', encoding='utf-8') as f:
                json.dump(checkpoint.to_dict(), f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False
    
    def _compute_content_hash(self, content: str) -> str:
        """计算内容的 MD5 hash"""
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    def get_checkpoint_dir(self) -> str:
        """获取检查点目录路径"""
        return str(self.checkpoint_dir)

