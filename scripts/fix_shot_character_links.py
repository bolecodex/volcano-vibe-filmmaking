# -*- coding: utf-8 -*-
"""
修复分镜图片的角色关联

问题描述：
分镜图片生成后，由于 ShotCharacter.character_id 为空，
导致 AssetEntityLink 关联没有被正确创建，
使得角色素材接口无法查询到角色出镜的图片。

解决方案：
1. 遍历所有已完成的分镜 Asset
2. 根据镜头中的角色名称查找 Character 表
3. 创建缺失的 AssetEntityLink 关联
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.models.analysis_db import (
    get_database, 
    Character, 
    StoryboardShot, 
    StoryboardScene,
    ShotCharacter,
    NovelAnalysis
)
from backend.models.asset_db import Asset, AssetEntityLink
from backend.models.asset_models import RelationType


def fix_shot_character_links(analysis_uuid: str = None, dry_run: bool = True):
    """
    修复分镜图片的角色关联
    
    Args:
        analysis_uuid: 可选，只修复指定分析记录的数据
        dry_run: 如果为 True，只打印将要执行的操作，不实际修改数据库
    """
    from backend.services.asset_service import get_asset_service
    
    service = get_asset_service()
    session = service.session
    
    print("=" * 60)
    print("分镜图片角色关联修复脚本")
    print("=" * 60)
    
    if dry_run:
        print("【演练模式】仅显示将要执行的操作，不会修改数据库")
    print()
    
    # 1. 获取所有已完成的分镜 Asset
    query = session.query(Asset).filter(
        Asset.asset_subtype == 'shot',
        Asset.owner_type == 'shot',
        Asset.status == 'completed'
    )
    
    if analysis_uuid:
        query = query.filter(Asset.analysis_id == analysis_uuid)
    
    shot_assets = query.all()
    print(f"找到 {len(shot_assets)} 个已完成的分镜 Asset")
    print()
    
    fixed_count = 0
    skipped_count = 0
    error_count = 0
    
    for asset in shot_assets:
        shot_id = asset.owner_id
        
        # 获取分析记录的数据库 ID
        analysis = session.query(NovelAnalysis).filter(
            NovelAnalysis.analysis_id == asset.analysis_id
        ).first()
        
        if not analysis:
            print(f"  [警告] Asset {asset.id} 的分析记录不存在: {asset.analysis_id}")
            error_count += 1
            continue
        
        analysis_db_id = analysis.id
        
        # 获取镜头中的角色
        shot_chars = session.query(ShotCharacter).filter(
            ShotCharacter.shot_id == shot_id
        ).all()
        
        if not shot_chars:
            skipped_count += 1
            continue
        
        print(f"处理 Shot {shot_id} (Asset: {asset.id[:8]}...):")
        print(f"  角色: {[sc.character_name for sc in shot_chars]}")
        
        for sc in shot_chars:
            char_name = sc.character_name
            
            # 检查是否已有关联
            existing_link = session.query(AssetEntityLink).filter(
                AssetEntityLink.asset_id == asset.id,
                AssetEntityLink.entity_type == 'character',
                AssetEntityLink.relation_type == 'appears_in'
            ).first()
            
            if existing_link:
                print(f"    [{char_name}] 已有关联，跳过")
                continue
            
            # 查找角色 ID
            char_id = sc.character_id
            if not char_id:
                # 根据名称查找
                character = session.query(Character).filter(
                    Character.analysis_id == analysis_db_id,
                    Character.name == char_name
                ).first()
                
                if character:
                    char_id = character.id
                    # 更新 ShotCharacter 的 character_id
                    if not dry_run:
                        sc.character_id = char_id
                    print(f"    [{char_name}] 查找到角色 ID: {char_id}")
                else:
                    print(f"    [{char_name}] 未找到对应角色，跳过")
                    continue
            
            # 创建关联
            if not dry_run:
                link = AssetEntityLink(
                    asset_id=asset.id,
                    entity_type='character',
                    entity_id=char_id,
                    relation_type=RelationType.APPEARS_IN.value,
                )
                link.extra_metadata = {"character_name": char_name}
                session.add(link)
                fixed_count += 1
                print(f"    [{char_name}] 创建关联成功")
            else:
                fixed_count += 1
                print(f"    [{char_name}] [演练] 将创建关联")
        
        print()
    
    if not dry_run:
        session.commit()
        print("数据库已更新")
    
    print("=" * 60)
    print("修复完成")
    print(f"  修复关联数: {fixed_count}")
    print(f"  跳过(无角色): {skipped_count}")
    print(f"  错误: {error_count}")
    print("=" * 60)
    
    return {
        "fixed": fixed_count,
        "skipped": skipped_count,
        "errors": error_count
    }


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="修复分镜图片的角色关联")
    parser.add_argument("--analysis-id", type=str, help="只修复指定分析记录的数据")
    parser.add_argument("--execute", action="store_true", help="实际执行修复（默认为演练模式）")
    
    args = parser.parse_args()
    
    fix_shot_character_links(
        analysis_uuid=args.analysis_id,
        dry_run=not args.execute
    )

