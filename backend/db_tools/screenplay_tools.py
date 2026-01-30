# -*- coding: utf-8 -*-
"""
📜 剧本管理工具

剧本的读取、编辑、改写，以及小说原文查看
"""

import json
from typing import Optional, List

from langchain_core.tools import tool

from .base_tools import (
    get_db_session, 
    get_current_db_id, 
    now_datetime,
    Project, Scene
)


@tool
def get_screenplay(
    scene_id: Optional[int] = None,
    include_stats: bool = False
) -> str:
    """
    获取剧本内容
    
    Args:
        scene_id: 场景ID（可选，不传则返回完整剧本）
        include_stats: 是否包含统计信息
        
    Returns:
        剧本内容（Markdown格式）
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        if scene_id:
            # 获取指定场景的剧本片段
            scene = session.query(Scene).filter(
                Scene.id == scene_id,
                Scene.project_id == db_id
            ).first()
            
            if not scene:
                return f"❌ 未找到场景 ID: {scene_id}"
            
            output = f"📜 场景「{scene.name}」剧本片段\n"
            output += "=" * 50 + "\n\n"
            
            if scene.source_text:
                output += scene.source_text
            else:
                output += "（该场景暂无剧本内容）"
            
            if include_stats and scene.source_text:
                char_count = len(scene.source_text)
                output += f"\n\n---\n[CHART] 字数: {char_count}"
            
            return output
        else:
            # 获取完整剧本
            project = session.query(Project).filter(Project.id == db_id).first()
            if not project:
                return "❌ 项目不存在"
            
            output = f"📜 项目「{project.name}」完整剧本\n"
            output += "=" * 50 + "\n\n"
            
            if project.screenplay:
                output += project.screenplay
            else:
                # 如果没有完整剧本，尝试拼接各场景的剧本片段
                scenes = session.query(Scene).filter(
                    Scene.project_id == db_id,
                    Scene.is_visible == True
                ).order_by(Scene.scene_number).all()
                
                if scenes:
                    has_content = False
                    for scene in scenes:
                        if scene.source_text:
                            has_content = True
                            output += f"## 场景 {scene.scene_number}: {scene.name}\n\n"
                            output += scene.source_text + "\n\n"
                    
                    if not has_content:
                        output += "（暂无剧本内容）"
                else:
                    output += "（暂无剧本内容）"
            
            if include_stats:
                total_chars = len(project.screenplay) if project.screenplay else 0
                scenes_with_text = session.query(Scene).filter(
                    Scene.project_id == db_id,
                    Scene.source_text != None,
                    Scene.source_text != ""
                ).count()
                total_scenes = session.query(Scene).filter(
                    Scene.project_id == db_id
                ).count()
                
                output += f"\n\n---\n[CHART] 统计:\n"
                output += f"   总字数: {total_chars}\n"
                output += f"   场景覆盖: {scenes_with_text}/{total_scenes}"
            
            return output
    finally:
        session.close()


@tool
def get_source_content(
    max_length: Optional[int] = None,
    scene_hint: Optional[int] = None
) -> str:
    """
    获取小说原文内容
    
    Args:
        max_length: 最大返回字数（可选，防止内容太长）
        scene_hint: 场景ID（可选，尝试定位相关原文段落）
        
    Returns:
        原文内容
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        project = session.query(Project).filter(Project.id == db_id).first()
        if not project:
            return "❌ 项目不存在"
        
        if not project.source_content:
            return f"📖 项目「{project.name}」暂无原文内容\n\n[TIP] 提示: 原文通常在创建项目时通过 source_content 字段设置"
        
        content = project.source_content
        total_length = len(content)
        
        output = f"📖 项目「{project.name}」小说原文\n"
        output += "=" * 50 + "\n\n"
        
        # 如果指定了场景，尝试定位相关内容
        if scene_hint:
            scene = session.query(Scene).filter(
                Scene.id == scene_hint,
                Scene.project_id == db_id
            ).first()
            
            if scene and scene.name:
                # 尝试在原文中找到场景名称或相关关键词
                scene_name = scene.name
                pos = content.find(scene_name)
                if pos != -1:
                    # 提取场景名称前后各 500 字
                    start = max(0, pos - 500)
                    end = min(len(content), pos + len(scene_name) + 1000)
                    content = content[start:end]
                    output += f"[TIP] 已定位到场景「{scene_name}」相关段落:\n\n"
                    if start > 0:
                        output += "...\n"
        
        # 应用长度限制
        if max_length and len(content) > max_length:
            content = content[:max_length]
            output += content + "\n\n...(已截断)"
        else:
            output += content
        
        output += f"\n\n---\n[CHART] 原文总字数: {total_length}"
        
        return output
    finally:
        session.close()


@tool
def update_screenplay(
    screenplay: str,
    append: bool = False
) -> str:
    """
    更新项目剧本内容
    
    Args:
        screenplay: 新的剧本内容
        append: 是否追加模式（True=追加到末尾，False=覆盖）
        
    Returns:
        更新结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    if not screenplay or not screenplay.strip():
        return "❌ 剧本内容不能为空"
    
    session = get_db_session()
    
    try:
        project = session.query(Project).filter(Project.id == db_id).first()
        if not project:
            return "❌ 项目不存在"
        
        old_length = len(project.screenplay) if project.screenplay else 0
        
        if append and project.screenplay:
            project.screenplay = project.screenplay + "\n\n" + screenplay
        else:
            project.screenplay = screenplay
        
        project.updated_at = now_datetime()
        session.commit()
        
        new_length = len(project.screenplay)
        
        if append:
            return f"[OK] 剧本追加成功！\n   原字数: {old_length} → 新字数: {new_length}"
        else:
            return f"[OK] 剧本更新成功！\n   字数: {new_length}"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


@tool
def update_scene_source_text(
    scene_id: int,
    source_text: str
) -> str:
    """
    更新场景的剧本片段
    
    Args:
        scene_id: 场景ID
        source_text: 新的场景剧本内容
        
    Returns:
        更新结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        scene = session.query(Scene).filter(
            Scene.id == scene_id,
            Scene.project_id == db_id
        ).first()
        
        if not scene:
            return f"❌ 未找到场景 ID: {scene_id}"
        
        old_length = len(scene.source_text) if scene.source_text else 0
        scene.source_text = source_text
        scene.updated_at = now_datetime()
        session.commit()
        
        new_length = len(source_text) if source_text else 0
        
        return f"[OK] 场景「{scene.name}」剧本片段更新成功！\n   字数: {old_length} → {new_length}"
    except Exception as e:
        session.rollback()
        return f"❌ 更新失败: {str(e)}"
    finally:
        session.close()


@tool
def rewrite_screenplay(
    instruction: str,
    scene_id: Optional[int] = None,
    reference_original: bool = True,
    style_hint: Optional[str] = None
) -> str:
    """
    使用 AI 改写剧本
    
    改写后的内容需要用户确认，然后调用 update_screenplay 或 update_scene_source_text 保存。
    
    Args:
        instruction: 改写指令（如："增加对话"、"精简内容"、"更有诗意"）
        scene_id: 场景ID（可选，不传则改写整体剧本）
        reference_original: 是否参考小说原文（默认True）
        style_hint: 风格提示（可选，如："更加戏剧化"、"电影感"）
        
    Returns:
        改写后的剧本内容（需要用户确认后保存）
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    if not instruction or not instruction.strip():
        return "❌ 请提供改写指令（如：'增加对话'、'精简内容'）"
    
    session = get_db_session()
    
    try:
        project = session.query(Project).filter(Project.id == db_id).first()
        if not project:
            return "❌ 项目不存在"
        
        # 获取当前剧本内容
        current_screenplay = ""
        scene_name = ""
        
        if scene_id:
            scene = session.query(Scene).filter(
                Scene.id == scene_id,
                Scene.project_id == db_id
            ).first()
            
            if not scene:
                return f"❌ 未找到场景 ID: {scene_id}"
            
            scene_name = scene.name
            current_screenplay = scene.source_text or ""
            
            if not current_screenplay:
                return f"❌ 场景「{scene_name}」暂无剧本内容，无法改写"
        else:
            current_screenplay = project.screenplay or ""
            
            if not current_screenplay:
                return "❌ 项目暂无剧本内容，无法改写"
        
        # 获取原文（如果需要参考）
        original_content = ""
        if reference_original and project.source_content:
            original_content = project.source_content
            # 如果是场景改写，尝试定位相关原文
            if scene_id and scene_name:
                pos = original_content.find(scene_name)
                if pos != -1:
                    start = max(0, pos - 300)
                    end = min(len(original_content), pos + 1500)
                    original_content = original_content[start:end]
        
        # 构建改写 prompt
        from core.config import get_llm_config
        
        system_prompt = """你是一个专业的剧本改写助手。请根据用户的指令改写剧本内容。

改写要求：
1. 保持剧本的基本格式（场景描述、角色动作、对话等）
2. 根据指令调整内容风格、详略程度
3. 如果提供了原文参考，可以从中汲取细节和情感
4. 输出纯剧本内容，不要添加解释"""

        user_prompt = f"""## 改写指令
{instruction}

"""
        if style_hint:
            user_prompt += f"## 风格要求\n{style_hint}\n\n"
        
        if reference_original and original_content:
            user_prompt += f"""## 小说原文参考
{original_content[:3000]}

"""
        
        user_prompt += f"""## 当前剧本内容
{current_screenplay}

请根据以上要求改写剧本，直接输出改写后的内容："""

        # 调用 LLM
        try:
            llm_config = get_llm_config()
            llm = llm_config.create_llm()
            
            from langchain_core.messages import SystemMessage, HumanMessage
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt)
            ]
            
            response = llm.invoke(messages)
            rewritten_content = response.content
            
        except Exception as e:
            return f"❌ LLM 调用失败: {str(e)}"
        
        # 构建输出
        target = f"场景「{scene_name}」" if scene_id else "整体剧本"
        ref_hint = "（参考了原文）" if reference_original and original_content else ""
        
        output = f"[LOG] {target}改写完成！{ref_hint}\n"
        output += "=" * 50 + "\n\n"
        output += f"**改写指令**: {instruction}\n"
        if style_hint:
            output += f"**风格**: {style_hint}\n"
        output += "\n---\n\n"
        output += "## 改写后的内容\n\n"
        output += rewritten_content
        output += "\n\n---\n"
        output += f"[CHART] 原字数: {len(current_screenplay)} → 新字数: {len(rewritten_content)}\n\n"
        output += "[TIP] **如满意请确认保存**:\n"
        if scene_id:
            output += f"   调用 `update_scene_source_text(scene_id={scene_id}, source_text=\"上述内容\")`"
        else:
            output += "   调用 `update_screenplay(screenplay=\"上述内容\")`"
        
        return output
        
    finally:
        session.close()


@tool
def get_screenplay_stats() -> str:
    """
    获取剧本统计信息
    
    Returns:
        统计数据（字数、场景覆盖率等）
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        project = session.query(Project).filter(Project.id == db_id).first()
        if not project:
            return "❌ 项目不存在"
        
        # 剧本统计
        screenplay_chars = len(project.screenplay) if project.screenplay else 0
        source_chars = len(project.source_content) if project.source_content else 0
        
        # 场景统计
        total_scenes = session.query(Scene).filter(
            Scene.project_id == db_id
        ).count()
        
        scenes_with_text = session.query(Scene).filter(
            Scene.project_id == db_id,
            Scene.source_text != None,
            Scene.source_text != ""
        ).count()
        
        # 各场景字数
        scenes = session.query(Scene).filter(
            Scene.project_id == db_id,
            Scene.is_visible == True
        ).order_by(Scene.scene_number).all()
        
        scene_chars_total = sum(len(s.source_text) if s.source_text else 0 for s in scenes)
        
        output = f"[CHART] 项目「{project.name}」剧本统计\n"
        output += "=" * 50 + "\n\n"
        
        output += "## 📜 剧本内容\n"
        output += f"   总剧本字数: {screenplay_chars:,}\n"
        output += f"   场景剧本总字数: {scene_chars_total:,}\n"
        
        output += "\n## 📖 原文内容\n"
        output += f"   小说原文字数: {source_chars:,}\n"
        if screenplay_chars > 0 and source_chars > 0:
            ratio = screenplay_chars / source_chars * 100
            output += f"   剧本/原文比: {ratio:.1f}%\n"
        
        output += "\n## 🎬 场景覆盖\n"
        output += f"   总场景数: {total_scenes}\n"
        output += f"   已有剧本: {scenes_with_text}\n"
        if total_scenes > 0:
            coverage = scenes_with_text / total_scenes * 100
            output += f"   覆盖率: {coverage:.1f}%\n"
        
        if scenes:
            output += "\n## [QUEUE] 各场景详情\n"
            for scene in scenes:
                chars = len(scene.source_text) if scene.source_text else 0
                status = "[OK]" if chars > 0 else "⬜"
                output += f"   {status} 场景 {scene.scene_number}: {scene.name} ({chars:,} 字)\n"
        
        return output
    finally:
        session.close()


@tool
def batch_sync_scene_source_text() -> str:
    """
    从总剧本同步内容到各场景
    
    根据场景名称尝试从总剧本中提取对应片段，同步到各场景的 source_text 字段。
    
    Returns:
        同步结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        project = session.query(Project).filter(Project.id == db_id).first()
        if not project:
            return "❌ 项目不存在"
        
        if not project.screenplay:
            return "❌ 项目暂无总剧本内容，无法同步"
        
        scenes = session.query(Scene).filter(
            Scene.project_id == db_id,
            Scene.is_visible == True
        ).order_by(Scene.scene_number).all()
        
        if not scenes:
            return "❌ 项目暂无场景"
        
        screenplay = project.screenplay
        synced = 0
        skipped = 0
        details = []
        
        for i, scene in enumerate(scenes):
            scene_name = scene.name
            
            # 尝试在剧本中找到场景标记
            # 常见格式：## 场景1: xxx 或 【场景: xxx】
            markers = [
                f"## 场景 {scene.scene_number}",
                f"## 场景{scene.scene_number}",
                f"场景 {scene.scene_number}:",
                f"【{scene_name}】",
                scene_name
            ]
            
            start_pos = -1
            for marker in markers:
                pos = screenplay.find(marker)
                if pos != -1:
                    start_pos = pos
                    break
            
            if start_pos == -1:
                skipped += 1
                details.append(f"⬜ 场景 {scene.scene_number}: {scene_name} - 未找到匹配")
                continue
            
            # 找到下一个场景的起始位置作为结束
            end_pos = len(screenplay)
            if i + 1 < len(scenes):
                next_scene = scenes[i + 1]
                next_markers = [
                    f"## 场景 {next_scene.scene_number}",
                    f"## 场景{next_scene.scene_number}",
                    f"场景 {next_scene.scene_number}:",
                    f"【{next_scene.name}】"
                ]
                for marker in next_markers:
                    pos = screenplay.find(marker, start_pos + 1)
                    if pos != -1 and pos < end_pos:
                        end_pos = pos
            
            # 提取片段
            segment = screenplay[start_pos:end_pos].strip()
            
            if segment:
                scene.source_text = segment
                scene.updated_at = now_datetime()
                synced += 1
                details.append(f"[OK] 场景 {scene.scene_number}: {scene_name} - 已同步 ({len(segment)} 字)")
            else:
                skipped += 1
                details.append(f"⬜ 场景 {scene.scene_number}: {scene_name} - 内容为空")
        
        session.commit()
        
        output = "📤 剧本同步完成\n"
        output += "=" * 50 + "\n\n"
        output += f"[OK] 成功同步: {synced} 个场景\n"
        output += f"⬜ 跳过: {skipped} 个场景\n\n"
        output += "## 详情\n"
        for detail in details:
            output += f"   {detail}\n"
        
        return output
    except Exception as e:
        session.rollback()
        return f"❌ 同步失败: {str(e)}"
    finally:
        session.close()


# 工具列表导出
SCREENPLAY_TOOLS = [
    get_screenplay,
    get_source_content,
    update_screenplay,
    update_scene_source_text,
    rewrite_screenplay,
    get_screenplay_stats,
    batch_sync_scene_source_text,
]
