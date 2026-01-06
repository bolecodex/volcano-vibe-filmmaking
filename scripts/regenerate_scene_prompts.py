# -*- coding: utf-8 -*-
"""
🔧 重新生成场景和分镜 prompt 脚本

用于修复使用了错误风格的场景和分镜 prompt
"""

import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def regenerate_prompts(project_id: str):
    """
    重新生成项目的场景和分镜 prompt
    
    Args:
        project_id: 项目 UUID
    """
    from backend.models.project_db import (
        Project, Scene, SceneCameraAngle, Shot, StyleAnchor, StyleTemplate,
        get_project_database
    )
    from backend.db_tools.base_tools import resolve_project_id
    
    # 解析项目 ID
    result = resolve_project_id(project_id)
    if not result:
        print(f"❌ 项目不存在: {project_id}")
        return
    
    db_id, project_name = result
    print(f"📁 项目: {project_name} (db_id={db_id})")
    
    # 获取数据库会话
    db = get_project_database()
    session = db.get_session()
    
    try:
        # 获取项目的风格锚点
        anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == db_id
        ).first()
        
        if not anchor:
            print("❌ 项目没有设置风格锚点")
            return
        
        # 获取风格描述
        style_description = ""
        if anchor.template_id:
            template = session.query(StyleTemplate).filter(
                StyleTemplate.id == anchor.template_id
            ).first()
            if template and template.description:
                style_description = template.description
                print(f"🎨 风格: {template.name}")
                print(f"   描述: {style_description[:60]}...")
        
        if not style_description:
            if anchor.art_style:
                style_description = anchor.art_style
            elif anchor.style_prompt:
                style_description = anchor.style_prompt
            elif anchor.base_style:
                style_description = f"{anchor.base_style}风格"
        
        if not style_description:
            print("❌ 无法获取风格描述")
            return
        
        # 获取所有场景
        scenes = session.query(Scene).filter(
            Scene.project_id == db_id
        ).all()
        
        print(f"\n📍 找到 {len(scenes)} 个场景")
        
        # 更新每个场景的 prompt
        updated_count = 0
        for scene in scenes:
            if scene.prompt:
                # 替换 prompt 中的风格部分
                old_prompt = scene.prompt
                
                # 找到 "风格：" 行并替换
                lines = old_prompt.split('\n')
                new_lines = []
                for line in lines:
                    if line.startswith('风格：') or line.startswith('风格:'):
                        new_lines.append(f"风格：{style_description}")
                    else:
                        new_lines.append(line)
                
                new_prompt = '\n'.join(new_lines)
                
                if new_prompt != old_prompt:
                    scene.prompt = new_prompt
                    updated_count += 1
                    print(f"   ✅ 更新场景 [{scene.id}] {scene.name}")
                    
                    # 同时更新场景的多角度镜头
                    angles = session.query(SceneCameraAngle).filter(
                        SceneCameraAngle.scene_id == scene.id
                    ).all()
                    for angle in angles:
                        if angle.prompt:
                            angle_lines = angle.prompt.split('\n')
                            new_angle_lines = []
                            for line in angle_lines:
                                if line.startswith('风格：') or line.startswith('风格:'):
                                    new_angle_lines.append(f"风格：{style_description}")
                                else:
                                    new_angle_lines.append(line)
                            angle.prompt = '\n'.join(new_angle_lines)
        
        # 获取所有分镜（通过场景关联）
        scene_ids = [s.id for s in scenes]
        shots = session.query(Shot).filter(
            Shot.scene_id.in_(scene_ids)
        ).all() if scene_ids else []
        
        print(f"📍 找到 {len(shots)} 个分镜")
        
        shot_updated_count = 0
        for shot in shots:
            # 分镜使用 image_prompt 字段
            if shot.image_prompt:
                old_prompt = shot.image_prompt
                
                lines = old_prompt.split('\n')
                new_lines = []
                for line in lines:
                    if line.startswith('风格：') or line.startswith('风格:'):
                        new_lines.append(f"风格：{style_description}")
                    else:
                        new_lines.append(line)
                
                new_prompt = '\n'.join(new_lines)
                
                if new_prompt != old_prompt:
                    shot.image_prompt = new_prompt
                    shot_updated_count += 1
                    print(f"   ✅ 更新分镜 [{shot.id}] 镜头{shot.shot_number}")
        
        if updated_count > 0 or shot_updated_count > 0:
            session.commit()
            print(f"\n✅ 已更新 {updated_count} 个场景和 {shot_updated_count} 个分镜的 prompt")
        else:
            print("\n⚠️ 没有需要更新的数据")
            
    except Exception as e:
        session.rollback()
        print(f"❌ 更新失败: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python regenerate_scene_prompts.py <project_uuid>")
        print("示例: python regenerate_scene_prompts.py 1b3c5672-afa1-452e-ab41-d7b2c21e31ad")
        sys.exit(1)
    
    project_id = sys.argv[1]
    regenerate_prompts(project_id)

