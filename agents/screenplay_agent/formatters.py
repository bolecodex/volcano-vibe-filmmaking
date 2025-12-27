"""
📝 剧本格式转换器

支持多种剧本格式的导出：
- JSON: 结构化数据格式
- Fountain: 标准剧本文本格式
- PDF: 可打印格式（待实现）
- FDX: Final Draft格式（待实现）
"""

from typing import List
from pathlib import Path

from core.domain import (
    ScreenplayData,
    Episode,
    Scene,
    SceneHeading,
    Dialogue,
    Transition,
)


def format_to_fountain(screenplay: ScreenplayData) -> str:
    """
    将剧本数据转换为 Fountain 格式
    
    Fountain 格式规范:
    - 场景标题: INT./EXT. 地点 - 时间
    - 角色名: 全大写，居中
    - 对白: 角色名下方
    - 表演指示: (括号内)
    - 转场: 右对齐，全大写
    """
    lines = []
    
    # 标题页
    lines.append("=" * 60)
    lines.append(f"Title: {screenplay.meta.title or '未命名剧本'}")
    if screenplay.meta.original_work:
        lines.append(f"Original Work: {screenplay.meta.original_work}")
    lines.append(f"Genre: {screenplay.meta.genre or '未分类'}")
    lines.append(f"Episodes: {screenplay.meta.target_episodes}")
    lines.append(f"Episode Duration: {screenplay.meta.episode_duration} minutes")
    lines.append(f"Adaptation Style: {screenplay.meta.adaptation_style}")
    lines.append("=" * 60)
    lines.append("")
    
    # 遍历所有集
    for episode in screenplay.episodes:
        lines.append("=" * 60)
        lines.append(f"EPISODE {episode.episode_number}: {episode.title}")
        lines.append("=" * 60)
        lines.append("")
        
        # 集概要
        if episode.summary:
            lines.append(f"SUMMARY: {episode.summary}")
            lines.append("")
        
        # 章节覆盖
        if episode.chapter_coverage:
            chapters_str = ", ".join([f"第{ch}章" for ch in episode.chapter_coverage])
            lines.append(f"CHAPTERS COVERED: {chapters_str}")
            lines.append("")
        
        # 场景列表
        for scene in episode.scenes:
            # 场景标题
            heading = scene.heading
            scene_line = f"{heading.int_ext}. {heading.location}"
            if heading.sub_location:
                scene_line += f" - {heading.sub_location}"
            scene_line += f" - {heading.time}"
            lines.append(scene_line)
            lines.append("")
            
            # 场景描述
            if scene.description:
                lines.append(scene.description)
                lines.append("")
            
            # 动作描写
            for action in scene.action_lines:
                lines.append(action)
            
            if scene.action_lines:
                lines.append("")
            
            # 对白
            for dialogue in scene.dialogues:
                # 角色名（全大写，居中）
                character = dialogue.character.upper()
                lines.append(character)
                
                # 表演指示（如果有）
                if dialogue.parenthetical:
                    lines.append(f"({dialogue.parenthetical})")
                
                # 对白内容
                lines.append(dialogue.line)
                lines.append("")
            
            # 技术备注（如果有）
            if scene.technical_notes:
                tech = scene.technical_notes
                if tech.camera_suggestions:
                    lines.append("[CAMERA NOTES]")
                    for cam_note in tech.camera_suggestions:
                        lines.append(f"  - {cam_note}")
                    lines.append("")
                
                if tech.music_notes:
                    lines.append(f"[MUSIC]: {tech.music_notes}")
                    lines.append("")
                
                if tech.sound_notes:
                    lines.append(f"[SOUND]: {tech.sound_notes}")
                    lines.append("")
            
            # 转场（如果有）
            # 转场通常在场景之间，这里暂时跳过，在全局优化时处理
        
        # 集末悬念
        if episode.end_hook:
            lines.append("")
            lines.append(f"[END HOOK - {episode.end_hook.type.upper()}]")
            lines.append(episode.end_hook.description)
            lines.append("")
        
        lines.append("")
        lines.append("-" * 60)
        lines.append("")
    
    return "\n".join(lines)


def format_episode_to_fountain(episode: Episode) -> str:
    """
    将单集转换为 Fountain 格式
    """
    lines = []
    
    # 集标题
    lines.append("=" * 60)
    lines.append(f"EPISODE {episode.episode_number}: {episode.title}")
    lines.append("=" * 60)
    lines.append("")
    
    # 集概要
    if episode.summary:
        lines.append(f"SUMMARY: {episode.summary}")
        lines.append("")
    
    # 章节覆盖
    if episode.chapter_coverage:
        chapters_str = ", ".join([f"第{ch}章" for ch in episode.chapter_coverage])
        lines.append(f"CHAPTERS COVERED: {chapters_str}")
        lines.append("")
    
    # 场景列表
    for scene in episode.scenes:
        # 场景标题
        heading = scene.heading
        scene_line = f"{heading.int_ext}. {heading.location}"
        if heading.sub_location:
            scene_line += f" - {heading.sub_location}"
        scene_line += f" - {heading.time}"
        lines.append(scene_line)
        lines.append("")
        
        # 场景描述
        if scene.description:
            lines.append(scene.description)
            lines.append("")
        
        # 动作描写
        for action in scene.action_lines:
            lines.append(action)
        
        if scene.action_lines:
            lines.append("")
        
        # 对白
        for dialogue in scene.dialogues:
            # 角色名（全大写）
            character = dialogue.character.upper()
            lines.append(character)
            
            # 表演指示
            if dialogue.parenthetical:
                lines.append(f"({dialogue.parenthetical})")
            
            # 对白内容
            lines.append(dialogue.line)
            lines.append("")
        
        # 技术备注
        if scene.technical_notes:
            tech = scene.technical_notes
            if tech.camera_suggestions:
                lines.append("[CAMERA NOTES]")
                for cam_note in tech.camera_suggestions:
                    lines.append(f"  - {cam_note}")
                lines.append("")
            
            if tech.music_notes:
                lines.append(f"[MUSIC]: {tech.music_notes}")
                lines.append("")
            
            if tech.sound_notes:
                lines.append(f"[SOUND]: {tech.sound_notes}")
                lines.append("")
    
    # 集末悬念
    if episode.end_hook:
        lines.append("")
        lines.append(f"[END HOOK - {episode.end_hook.type.upper()}]")
        lines.append(episode.end_hook.description)
        lines.append("")
    
    return "\n".join(lines)

