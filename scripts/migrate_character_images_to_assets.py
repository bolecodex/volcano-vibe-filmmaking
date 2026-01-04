# -*- coding: utf-8 -*-
"""
角色图片数据迁移脚本

将现有 Character 表中的图片数据迁移到 Asset 表
支持 Asset Hub 统一素材管理架构

使用方法：
    python scripts/migrate_character_images_to_assets.py
"""
import sys
import uuid
from pathlib import Path
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from backend.models.analysis_db import (
    get_database, Character, NovelAnalysis
)
from backend.models.asset_db import Asset, AssetEntityLink


def migrate_character_images():
    """
    将现有角色图片迁移到 Asset 表
    """
    db = get_database()
    session = db.get_session()
    
    try:
        # 获取所有有图片的角色
        characters = session.query(Character).filter(
            Character.front_image_path.isnot(None)
        ).all()
        
        print(f"找到 {len(characters)} 个有图片的角色需要迁移")
        
        migrated_count = 0
        skipped_count = 0
        
        for char in characters:
            # 检查是否已经有 Asset 记录
            existing_asset = session.query(Asset).filter(
                Asset.owner_type == "character",
                Asset.owner_id == char.id,
                Asset.asset_type == "image",
            ).first()
            
            if existing_asset:
                print(f"  - 跳过 '{char.name}' (ID: {char.id}): 已有 Asset 记录")
                skipped_count += 1
                continue
            
            # 获取 analysis_uuid
            analysis = session.query(NovelAnalysis).filter(
                NovelAnalysis.id == char.analysis_id
            ).first()
            
            analysis_uuid = analysis.analysis_id if analysis else None
            
            # 解析 generation_params
            generation_params = None
            model_id = None
            prompt_used = char.prompt
            
            if char.generation_params:
                import json
                try:
                    params = json.loads(char.generation_params)
                    model_id = params.get("model_id")
                    generation_params = json.dumps({
                        k: v for k, v in params.items() 
                        if k not in ("model_id", "model_version", "prompt", "asset_id")
                    })
                except:
                    pass
            
            # 创建 Asset 记录
            asset = Asset(
                id=str(uuid.uuid4()),
                asset_type="image",
                asset_subtype="character",
                asset_category="portrait",
                owner_type="character",
                owner_id=char.id,
                analysis_id=analysis_uuid,
                file_path=char.front_image_path,
                file_url=char.front_image_url,
                file_format="png",
                generation_mode="txt2img",
                model_id=model_id,
                prompt_cn=prompt_used,
                status="completed",
                version=1,
                is_current=True,
                created_by="migration",
                created_at=char.generated_at or char.updated_at or datetime.utcnow(),
            )
            
            if generation_params:
                asset.generation_params = generation_params
            
            session.add(asset)
            migrated_count += 1
            print(f"  ✓ 迁移 '{char.name}' (ID: {char.id}) -> Asset {asset.id}")
        
        session.commit()
        
        print(f"\n迁移完成:")
        print(f"  - 成功迁移: {migrated_count} 个角色")
        print(f"  - 跳过（已存在）: {skipped_count} 个角色")
        
        return {
            "success": True,
            "migrated": migrated_count,
            "skipped": skipped_count
        }
        
    except Exception as e:
        session.rollback()
        print(f"\n迁移失败: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }
    finally:
        session.close()


def verify_migration():
    """
    验证迁移结果
    """
    db = get_database()
    session = db.get_session()
    
    try:
        # 统计 Character 表中有图片的数量
        chars_with_images = session.query(Character).filter(
            Character.front_image_path.isnot(None)
        ).count()
        
        # 统计 Asset 表中角色图片数量
        assets_count = session.query(Asset).filter(
            Asset.owner_type == "character",
            Asset.asset_type == "image",
        ).count()
        
        print(f"\n验证结果:")
        print(f"  - Character 表有图片的角色: {chars_with_images}")
        print(f"  - Asset 表中的角色图片: {assets_count}")
        
        if assets_count >= chars_with_images:
            print("  ✓ 迁移验证通过")
        else:
            print(f"  ⚠ 可能有 {chars_with_images - assets_count} 个角色未迁移")
        
        return {
            "characters_with_images": chars_with_images,
            "assets_count": assets_count
        }
        
    finally:
        session.close()


if __name__ == "__main__":
    print("=" * 50)
    print("角色图片迁移到 Asset Hub")
    print("=" * 50)
    
    result = migrate_character_images()
    
    if result["success"]:
        verify_migration()
    
    print("\n完成!")

