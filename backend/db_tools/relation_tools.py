# -*- coding: utf-8 -*-
"""
🔗 关联管理工具

管理镜头-角色、镜头-道具、场景-角色、角色-角色等关联关系
"""

import json
from typing import Optional

from langchain_core.tools import tool

from .base_tools import (
    get_db_session, get_current_db_id,
    now_datetime, Character, Prop, Scene, Shot,
    ShotCharacter, ShotProp, SceneCharacter, CharacterRelation
)


@tool
def add_shot_character(
    shot_id: int,
    character_id: int,
    position_hint: str = "center",
    action: str = "",
    expression: str = "",
    is_main_focus: bool = False
) -> str:
    """
    添加分镜角色
    
    Args:
        shot_id: 分镜ID
        character_id: 角色ID
        position_hint: 位置提示 left/center/right/background
        action: 角色动作
        expression: 表情
        is_main_focus: 是否为主焦点
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        # 验证分镜和角色存在
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        if not shot:
            return f"❌ 未找到ID为 {shot_id} 的分镜"
        
        character = session.query(Character).filter(Character.id == character_id).first()
        if not character:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        # 检查是否已关联
        existing = session.query(ShotCharacter).filter(
            ShotCharacter.shot_id == shot_id,
            ShotCharacter.character_id == character_id
        ).first()
        
        if existing:
            return f"[WARN]️ 角色 '{character.name}' 已在该分镜中"
        
        shot_char = ShotCharacter(
            shot_id=shot_id,
            character_id=character_id,
            position_hint=position_hint,
            action=action if action else None,
            expression=expression if expression else None,
            is_main_focus=is_main_focus
        )
        session.add(shot_char)
        session.commit()
        
        return f"[OK] 已将角色 '{character.name}' 添加到分镜 #{shot.shot_number}"
    except Exception as e:
        session.rollback()
        return f"❌ 添加失败: {str(e)}"
    finally:
        session.close()


@tool
def remove_shot_character(shot_id: int, character_id: int) -> str:
    """
    移除分镜角色
    
    Args:
        shot_id: 分镜ID
        character_id: 角色ID
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        shot_char = session.query(ShotCharacter).filter(
            ShotCharacter.shot_id == shot_id,
            ShotCharacter.character_id == character_id
        ).first()
        
        if not shot_char:
            return f"❌ 该分镜中不存在ID为 {character_id} 的角色"
        
        session.delete(shot_char)
        session.commit()
        
        return f"[OK] 已从分镜中移除角色"
    except Exception as e:
        session.rollback()
        return f"❌ 移除失败: {str(e)}"
    finally:
        session.close()


@tool
def add_shot_prop(
    shot_id: int,
    prop_id: int,
    position_hint: str = "",
    state: str = "",
    is_main_focus: bool = False
) -> str:
    """
    添加分镜道具
    
    Args:
        shot_id: 分镜ID
        prop_id: 道具ID
        position_hint: 位置提示
        state: 道具状态描述
        is_main_focus: 是否为主焦点
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        # 验证分镜和道具存在
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        if not shot:
            return f"❌ 未找到ID为 {shot_id} 的分镜"
        
        prop = session.query(Prop).filter(Prop.id == prop_id).first()
        if not prop:
            return f"❌ 未找到ID为 {prop_id} 的道具"
        
        # 检查是否已关联
        existing = session.query(ShotProp).filter(
            ShotProp.shot_id == shot_id,
            ShotProp.prop_id == prop_id
        ).first()
        
        if existing:
            return f"[WARN]️ 道具 '{prop.name}' 已在该分镜中"
        
        shot_prop = ShotProp(
            shot_id=shot_id,
            prop_id=prop_id,
            position_hint=position_hint if position_hint else None,
            state=state if state else None,
            is_main_focus=is_main_focus
        )
        session.add(shot_prop)
        session.commit()
        
        return f"[OK] 已将道具 '{prop.name}' 添加到分镜 #{shot.shot_number}"
    except Exception as e:
        session.rollback()
        return f"❌ 添加失败: {str(e)}"
    finally:
        session.close()


@tool
def remove_shot_prop(shot_id: int, prop_id: int) -> str:
    """
    移除分镜道具
    
    Args:
        shot_id: 分镜ID
        prop_id: 道具ID
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        shot_prop = session.query(ShotProp).filter(
            ShotProp.shot_id == shot_id,
            ShotProp.prop_id == prop_id
        ).first()
        
        if not shot_prop:
            return f"❌ 该分镜中不存在ID为 {prop_id} 的道具"
        
        session.delete(shot_prop)
        session.commit()
        
        return f"[OK] 已从分镜中移除道具"
    except Exception as e:
        session.rollback()
        return f"❌ 移除失败: {str(e)}"
    finally:
        session.close()


@tool
def add_scene_character(
    scene_id: int,
    character_id: int,
    role_in_scene: str = ""
) -> str:
    """
    添加场景角色
    
    Args:
        scene_id: 场景ID
        character_id: 角色ID
        role_in_scene: 角色在场景中的作用
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        # 验证场景和角色存在
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        if not scene:
            return f"❌ 未找到ID为 {scene_id} 的场景"
        
        character = session.query(Character).filter(Character.id == character_id).first()
        if not character:
            return f"❌ 未找到ID为 {character_id} 的角色"
        
        # 检查是否已关联
        existing = session.query(SceneCharacter).filter(
            SceneCharacter.scene_id == scene_id,
            SceneCharacter.character_id == character_id
        ).first()
        
        if existing:
            return f"[WARN]️ 角色 '{character.name}' 已在该场景中"
        
        scene_char = SceneCharacter(
            scene_id=scene_id,
            character_id=character_id,
            role_in_scene=role_in_scene if role_in_scene else None
        )
        session.add(scene_char)
        session.commit()
        
        return f"[OK] 已将角色 '{character.name}' 添加到场景 '{scene.name}'"
    except Exception as e:
        session.rollback()
        return f"❌ 添加失败: {str(e)}"
    finally:
        session.close()


@tool
def remove_scene_character(scene_id: int, character_id: int) -> str:
    """
    移除场景角色
    
    Args:
        scene_id: 场景ID
        character_id: 角色ID
        
    Returns:
        操作结果
    """
    session = get_db_session()
    
    try:
        scene_char = session.query(SceneCharacter).filter(
            SceneCharacter.scene_id == scene_id,
            SceneCharacter.character_id == character_id
        ).first()
        
        if not scene_char:
            return f"❌ 该场景中不存在ID为 {character_id} 的角色"
        
        session.delete(scene_char)
        session.commit()
        
        return f"[OK] 已从场景中移除角色"
    except Exception as e:
        session.rollback()
        return f"❌ 移除失败: {str(e)}"
    finally:
        session.close()


@tool
def add_character_relation(
    character_id_1: int,
    character_id_2: int,
    relation_type: str,
    relation_label: str = "",
    description: str = "",
    is_bidirectional: bool = True
) -> str:
    """
    添加角色关系
    
    Args:
        character_id_1: 角色1 ID
        character_id_2: 角色2 ID
        relation_type: 关系类型 family/friend/lover/rival/enemy/master/student
        relation_label: 关系标签（如：父子/师徒/死敌）
        description: 关系描述
        is_bidirectional: 是否双向
        
    Returns:
        操作结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        # 验证两个角色存在
        char1 = session.query(Character).filter(Character.id == character_id_1).first()
        if not char1:
            return f"❌ 未找到ID为 {character_id_1} 的角色"
        
        char2 = session.query(Character).filter(Character.id == character_id_2).first()
        if not char2:
            return f"❌ 未找到ID为 {character_id_2} 的角色"
        
        if character_id_1 == character_id_2:
            return "❌ 不能创建角色与自己的关系"
        
        # 检查是否已存在关系
        existing = session.query(CharacterRelation).filter(
            CharacterRelation.project_id == db_id,
            ((CharacterRelation.character_id_1 == character_id_1) & 
             (CharacterRelation.character_id_2 == character_id_2)) |
            ((CharacterRelation.character_id_1 == character_id_2) & 
             (CharacterRelation.character_id_2 == character_id_1))
        ).first()
        
        if existing:
            return f"[WARN]️ 角色 '{char1.name}' 和 '{char2.name}' 之间已存在关系"
        
        relation = CharacterRelation(
            project_id=db_id,
            character_id_1=character_id_1,
            character_id_2=character_id_2,
            relation_type=relation_type,
            relation_label=relation_label if relation_label else None,
            description=description if description else None,
            is_bidirectional=is_bidirectional
        )
        session.add(relation)
        session.commit()
        
        direction = "双向" if is_bidirectional else "单向"
        return f"[OK] 已创建 '{char1.name}' 和 '{char2.name}' 的{direction}关系: {relation_label or relation_type}"
    except Exception as e:
        session.rollback()
        return f"❌ 添加失败: {str(e)}"
    finally:
        session.close()


@tool
def query_character_relations(character_id: Optional[int] = None) -> str:
    """
    查询角色关系
    
    Args:
        character_id: 角色ID（可选，不填则查询所有关系）
        
    Returns:
        关系列表
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        query = session.query(CharacterRelation).filter(
            CharacterRelation.project_id == db_id
        )
        
        if character_id:
            query = query.filter(
                (CharacterRelation.character_id_1 == character_id) |
                (CharacterRelation.character_id_2 == character_id)
            )
        
        results = query.all()
        
        if not results:
            return "📭 暂无角色关系数据"
        
        relation_emoji = {
            "family": "👨‍👩‍👧",
            "friend": "🤝",
            "lover": "💕",
            "rival": "⚔️",
            "enemy": "💢",
            "master": "👨‍🏫",
            "student": "📚"
        }
        
        output = f"🔗 角色关系列表 (共 {len(results)} 条)\n"
        output += "=" * 50 + "\n\n"
        
        for rel in results:
            emoji = relation_emoji.get(rel.relation_type, "🔗")
            char1 = rel.character_1
            char2 = rel.character_2
            char1_name = char1.name if char1 else f"ID:{rel.character_id_1}"
            char2_name = char2.name if char2 else f"ID:{rel.character_id_2}"
            
            direction = "↔️" if rel.is_bidirectional else "→"
            label = rel.relation_label or rel.relation_type
            
            output += f"{emoji} {char1_name} {direction} {char2_name}: {label}\n"
            if rel.description:
                output += f"   [LOG] {rel.description}\n"
            output += "\n"
        
        return output
    finally:
        session.close()


@tool
def delete_character_relation(
    character_id_1: int,
    character_id_2: int,
    confirm: bool = False
) -> str:
    """
    删除角色关系
    
    Args:
        character_id_1: 角色1 ID
        character_id_2: 角色2 ID
        confirm: 确认删除
        
    Returns:
        操作结果
    """
    db_id = get_current_db_id()
    if not db_id:
        return "❌ 未设置项目上下文"
    
    session = get_db_session()
    
    try:
        relation = session.query(CharacterRelation).filter(
            CharacterRelation.project_id == db_id,
            ((CharacterRelation.character_id_1 == character_id_1) & 
             (CharacterRelation.character_id_2 == character_id_2)) |
            ((CharacterRelation.character_id_1 == character_id_2) & 
             (CharacterRelation.character_id_2 == character_id_1))
        ).first()
        
        if not relation:
            return f"❌ 未找到这两个角色之间的关系"
        
        if not confirm:
            return f"[WARN]️ 确认删除该角色关系？请设置 confirm=True"
        
        session.delete(relation)
        session.commit()
        
        return f"[OK] 角色关系已删除"
    except Exception as e:
        session.rollback()
        return f"❌ 删除失败: {str(e)}"
    finally:
        session.close()


# 工具列表导出
RELATION_TOOLS = [
    add_shot_character,
    remove_shot_character,
    add_shot_prop,
    remove_shot_prop,
    add_scene_character,
    remove_scene_character,
    add_character_relation,
    query_character_relations,
]

