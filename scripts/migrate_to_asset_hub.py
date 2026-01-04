#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据迁移脚本：将现有图片数据迁移到统一素材中心 (Asset Hub)

迁移内容：
1. Character.front_image_* -> assets 表（角色头像）
2. Scene.image_* -> assets 表（场景图片）
3. StoryboardShot.image_* -> assets 表（分镜图片）
4. ShotImageHistory -> assets 表（分镜图片历史）
5. 生成 asset_entity_links 关联记录

使用方式：
    python scripts/migrate_to_asset_hub.py [--dry-run]

参数：
    --dry-run: 只显示将要执行的操作，不实际修改数据库
"""
import sys
import os
import uuid
import argparse
from pathlib import Path
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.models.analysis_db import (
    get_database, NovelAnalysis, Character, Scene,
    StoryboardShot, ShotCharacter, ShotImageHistory
)
from backend.models.asset_db import Asset, AssetEntityLink, PromptTemplate


def generate_uuid() -> str:
    """生成 UUID 字符串"""
    return str(uuid.uuid4())


def migrate_character_images(session, dry_run: bool = False) -> dict:
    """
    迁移角色图片到 assets 表
    
    将 Character.front_image_url/front_image_path 迁移为 Asset 记录
    """
    stats = {
        "total": 0,
        "migrated": 0,
        "skipped": 0,
        "errors": []
    }
    
    # 查询所有有图片的角色
    characters = session.query(Character).filter(
        Character.front_image_url.isnot(None) | Character.front_image_path.isnot(None)
    ).all()
    
    stats["total"] = len(characters)
    print(f"\n📷 发现 {len(characters)} 个角色有图片需要迁移")
    
    for char in characters:
        try:
            # 检查是否已经迁移过
            existing = session.query(Asset).filter(
                Asset.owner_type == "character",
                Asset.owner_id == char.id,
                Asset.asset_category == "portrait"
            ).first()
            
            if existing:
                stats["skipped"] += 1
                print(f"  ⏭️  角色 [{char.id}] {char.name} - 已存在，跳过")
                continue
            
            # 获取分析记录的 analysis_id
            analysis = session.query(NovelAnalysis).filter(
                NovelAnalysis.id == char.analysis_id
            ).first()
            analysis_uuid = analysis.analysis_id if analysis else None
            
            if not dry_run:
                # 创建 Asset 记录
                asset = Asset(
                    id=generate_uuid(),
                    asset_type="image",
                    asset_subtype="character",
                    asset_category="portrait",
                    owner_type="character",
                    owner_id=char.id,
                    analysis_id=analysis_uuid,
                    file_path=char.front_image_path,
                    file_url=char.front_image_url,
                    file_format="png",  # 假设为 PNG
                    generation_mode="txt2img",
                    prompt_cn=char.prompt,
                    status="completed" if (char.front_image_url or char.front_image_path) else "pending",
                    version=1,
                    is_current=True,
                    created_at=char.generated_at or char.created_at,
                    updated_at=datetime.utcnow(),
                )
                
                # 解析生成参数
                if char.generation_params:
                    asset.generation_params = char.generation_params
                
                session.add(asset)
                
                # 创建 owner 关联
                link = AssetEntityLink(
                    asset_id=asset.id,
                    entity_type="character",
                    entity_id=char.id,
                    relation_type="owner",
                )
                session.add(link)
            
            stats["migrated"] += 1
            print(f"  ✅ 角色 [{char.id}] {char.name} - {'将迁移' if dry_run else '已迁移'}")
            
        except Exception as e:
            stats["errors"].append(f"角色 {char.id} ({char.name}): {str(e)}")
            print(f"  ❌ 角色 [{char.id}] {char.name} - 错误: {str(e)}")
    
    if not dry_run:
        session.commit()
    
    return stats


def migrate_scene_images(session, dry_run: bool = False) -> dict:
    """
    迁移场景图片到 assets 表
    """
    stats = {
        "total": 0,
        "migrated": 0,
        "skipped": 0,
        "errors": []
    }
    
    # 查询所有有图片的场景
    scenes = session.query(Scene).filter(
        Scene.image_url.isnot(None) | Scene.image_path.isnot(None)
    ).all()
    
    stats["total"] = len(scenes)
    print(f"\n🏞️  发现 {len(scenes)} 个场景有图片需要迁移")
    
    for scene in scenes:
        try:
            # 检查是否已经迁移过
            existing = session.query(Asset).filter(
                Asset.owner_type == "scene",
                Asset.owner_id == scene.id,
                Asset.asset_category == "background"
            ).first()
            
            if existing:
                stats["skipped"] += 1
                print(f"  ⏭️  场景 [{scene.id}] {scene.name} - 已存在，跳过")
                continue
            
            # 获取分析记录的 analysis_id
            analysis = session.query(NovelAnalysis).filter(
                NovelAnalysis.id == scene.analysis_id
            ).first()
            analysis_uuid = analysis.analysis_id if analysis else None
            
            if not dry_run:
                asset = Asset(
                    id=generate_uuid(),
                    asset_type="image",
                    asset_subtype="scene",
                    asset_category="background",
                    owner_type="scene",
                    owner_id=scene.id,
                    analysis_id=analysis_uuid,
                    file_path=scene.image_path,
                    file_url=scene.image_url,
                    file_format="png",
                    generation_mode="txt2img",
                    prompt_cn=scene.prompt,
                    status="completed" if (scene.image_url or scene.image_path) else "pending",
                    version=1,
                    is_current=True,
                    created_at=scene.generated_at or scene.created_at,
                    updated_at=datetime.utcnow(),
                )
                
                if scene.generation_params:
                    asset.generation_params = scene.generation_params
                
                session.add(asset)
                
                link = AssetEntityLink(
                    asset_id=asset.id,
                    entity_type="scene",
                    entity_id=scene.id,
                    relation_type="owner",
                )
                session.add(link)
            
            stats["migrated"] += 1
            print(f"  ✅ 场景 [{scene.id}] {scene.name} - {'将迁移' if dry_run else '已迁移'}")
            
        except Exception as e:
            stats["errors"].append(f"场景 {scene.id} ({scene.name}): {str(e)}")
            print(f"  ❌ 场景 [{scene.id}] {scene.name} - 错误: {str(e)}")
    
    if not dry_run:
        session.commit()
    
    return stats


def migrate_shot_images(session, dry_run: bool = False) -> dict:
    """
    迁移分镜图片到 assets 表
    """
    stats = {
        "total": 0,
        "migrated": 0,
        "skipped": 0,
        "errors": []
    }
    
    # 查询所有有图片的镜头
    shots = session.query(StoryboardShot).filter(
        StoryboardShot.image_url.isnot(None) | StoryboardShot.image_path.isnot(None)
    ).all()
    
    stats["total"] = len(shots)
    print(f"\n🎬 发现 {len(shots)} 个镜头有图片需要迁移")
    
    for shot in shots:
        try:
            # 检查是否已经迁移过
            existing = session.query(Asset).filter(
                Asset.owner_type == "shot",
                Asset.owner_id == shot.id,
                Asset.asset_category == "keyframe",
                Asset.is_current == True
            ).first()
            
            if existing:
                stats["skipped"] += 1
                print(f"  ⏭️  镜头 [{shot.id}] - 已存在，跳过")
                continue
            
            # 获取镜头中的角色
            shot_chars = session.query(ShotCharacter).filter(
                ShotCharacter.shot_id == shot.id
            ).all()
            
            if not dry_run:
                asset = Asset(
                    id=generate_uuid(),
                    asset_type="image",
                    asset_subtype="shot",
                    asset_category="keyframe",
                    owner_type="shot",
                    owner_id=shot.id,
                    file_path=shot.image_path,
                    file_url=shot.image_url,
                    file_format="png",
                    generation_mode="txt2img",
                    prompt_cn=shot.image_prompt,
                    status="completed" if (shot.image_url or shot.image_path) else "pending",
                    version=1,
                    is_current=True,
                    created_at=shot.generated_at or shot.created_at,
                    updated_at=datetime.utcnow(),
                )
                
                if shot.generation_params:
                    asset.generation_params = shot.generation_params
                
                session.add(asset)
                
                # 创建角色关联
                for sc in shot_chars:
                    if sc.character_id:
                        link = AssetEntityLink(
                            asset_id=asset.id,
                            entity_type="character",
                            entity_id=sc.character_id,
                            relation_type="appears_in",
                        )
                        link.extra_metadata = {"character_name": sc.character_name}
                        session.add(link)
            
            stats["migrated"] += 1
            char_names = [sc.character_name for sc in shot_chars]
            print(f"  ✅ 镜头 [{shot.id}] - {'将迁移' if dry_run else '已迁移'} (角色: {', '.join(char_names) or '无'})")
            
        except Exception as e:
            stats["errors"].append(f"镜头 {shot.id}: {str(e)}")
            print(f"  ❌ 镜头 [{shot.id}] - 错误: {str(e)}")
    
    if not dry_run:
        session.commit()
    
    return stats


def migrate_shot_image_history(session, dry_run: bool = False) -> dict:
    """
    迁移分镜图片历史记录到 assets 表
    
    将 ShotImageHistory 表中的记录转换为 Asset 的版本记录
    """
    stats = {
        "total": 0,
        "migrated": 0,
        "skipped": 0,
        "errors": []
    }
    
    # 查询所有历史记录
    histories = session.query(ShotImageHistory).order_by(
        ShotImageHistory.shot_id,
        ShotImageHistory.version
    ).all()
    
    stats["total"] = len(histories)
    print(f"\n📚 发现 {len(histories)} 条分镜图片历史记录需要迁移")
    
    # 按 shot_id 分组处理
    current_shot_id = None
    parent_asset_id = None
    
    for history in histories:
        try:
            # 检查是否已经迁移过（通过检查是否存在相同版本的 Asset）
            existing = session.query(Asset).filter(
                Asset.owner_type == "shot",
                Asset.owner_id == history.shot_id,
                Asset.asset_category == "keyframe",
                Asset.version == history.version
            ).first()
            
            if existing:
                stats["skipped"] += 1
                # 更新 parent_asset_id 以便后续版本能正确关联
                if history.shot_id != current_shot_id:
                    parent_asset_id = None
                    current_shot_id = history.shot_id
                parent_asset_id = existing.id
                continue
            
            # 新的镜头，重置 parent_id
            if history.shot_id != current_shot_id:
                parent_asset_id = None
                current_shot_id = history.shot_id
            
            if not dry_run:
                asset = Asset(
                    id=generate_uuid(),
                    asset_type="image",
                    asset_subtype="shot",
                    asset_category="keyframe",
                    owner_type="shot",
                    owner_id=history.shot_id,
                    file_path=history.image_path,
                    file_url=history.image_url,
                    thumbnail_path=history.image_thumbnail,
                    file_size=history.file_size,
                    width=history.image_width,
                    height=history.image_height,
                    file_format="png",
                    generation_mode=history.generation_type or "txt2img",
                    prompt_cn=history.prompt_used,
                    status=history.status or "completed",
                    error_message=history.error_message,
                    version=history.version,
                    is_current=history.is_current,
                    parent_id=parent_asset_id,
                    created_by=history.created_by,
                    created_at=history.created_at,
                    updated_at=datetime.utcnow(),
                )
                
                if history.generation_params:
                    asset.generation_params = history.generation_params
                
                session.add(asset)
                session.flush()  # 获取 asset.id
                
                # 更新 parent_id 供下一个版本使用
                parent_asset_id = asset.id
            
            stats["migrated"] += 1
            print(f"  ✅ 镜头 [{history.shot_id}] 版本 {history.version} - {'将迁移' if dry_run else '已迁移'}")
            
        except Exception as e:
            stats["errors"].append(f"镜头 {history.shot_id} 版本 {history.version}: {str(e)}")
            print(f"  ❌ 镜头 [{history.shot_id}] 版本 {history.version} - 错误: {str(e)}")
    
    if not dry_run:
        session.commit()
    
    return stats


def create_default_prompt_templates(session, dry_run: bool = False) -> dict:
    """
    创建默认的提示词模板
    """
    stats = {
        "total": 0,
        "created": 0,
        "skipped": 0,
    }
    
    default_templates = [
        {
            "name": "角色头像默认模板",
            "asset_type": "image",
            "asset_subtype": "character",
            "asset_category": "portrait",
            "template_cn": "{character_description}，头像，正面，{style}风格，高质量，精细画面",
            "template_en": "{character_description}, portrait, frontal view, {style} style, high quality, detailed",
            "negative_template": "低质量, 模糊, 变形, 多余肢体",
            "is_default": True,
        },
        {
            "name": "角色全身图默认模板",
            "asset_type": "image",
            "asset_subtype": "character",
            "asset_category": "full_body",
            "template_cn": "{character_description}，全身照，站立姿势，{style}风格，高质量，精细画面",
            "template_en": "{character_description}, full body, standing pose, {style} style, high quality, detailed",
            "negative_template": "低质量, 模糊, 变形, 截断",
            "is_default": True,
        },
        {
            "name": "场景背景默认模板",
            "asset_type": "image",
            "asset_subtype": "scene",
            "asset_category": "background",
            "template_cn": "{scene_description}，{atmosphere}氛围，{time_of_day}，{style}风格，宽屏构图",
            "template_en": "{scene_description}, {atmosphere} atmosphere, {time_of_day}, {style} style, wide composition",
            "negative_template": "人物, 低质量, 模糊",
            "is_default": True,
        },
        {
            "name": "分镜关键帧默认模板",
            "asset_type": "image",
            "asset_subtype": "shot",
            "asset_category": "keyframe",
            "template_cn": "{shot_description}，{camera_angle}，{composition}，电影级画面，{style}风格",
            "template_en": "{shot_description}, {camera_angle}, {composition}, cinematic, {style} style",
            "negative_template": "低质量, 模糊, 变形",
            "is_default": True,
        },
    ]
    
    stats["total"] = len(default_templates)
    print(f"\n📝 准备创建 {len(default_templates)} 个默认提示词模板")
    
    for template_data in default_templates:
        # 检查是否已存在
        existing = session.query(PromptTemplate).filter(
            PromptTemplate.name == template_data["name"]
        ).first()
        
        if existing:
            stats["skipped"] += 1
            print(f"  ⏭️  {template_data['name']} - 已存在，跳过")
            continue
        
        if not dry_run:
            template = PromptTemplate(
                id=generate_uuid(),
                name=template_data["name"],
                asset_type=template_data["asset_type"],
                asset_subtype=template_data["asset_subtype"],
                asset_category=template_data["asset_category"],
                template_cn=template_data["template_cn"],
                template_en=template_data.get("template_en"),
                negative_template=template_data.get("negative_template"),
                is_default=template_data.get("is_default", False),
                is_active=True,
            )
            session.add(template)
        
        stats["created"] += 1
        print(f"  ✅ {template_data['name']} - {'将创建' if dry_run else '已创建'}")
    
    if not dry_run:
        session.commit()
    
    return stats


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="将现有图片数据迁移到统一素材中心 (Asset Hub)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只显示将要执行的操作，不实际修改数据库"
    )
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("🚀 Asset Hub 数据迁移工具")
    print("=" * 60)
    
    if args.dry_run:
        print("\n⚠️  DRY RUN 模式 - 不会实际修改数据库\n")
    
    # 获取数据库连接
    db = get_database()
    session = db.get_session()
    
    try:
        # 执行迁移
        all_stats = {}
        
        # 1. 迁移角色图片
        all_stats["characters"] = migrate_character_images(session, args.dry_run)
        
        # 2. 迁移场景图片
        all_stats["scenes"] = migrate_scene_images(session, args.dry_run)
        
        # 3. 迁移分镜图片
        all_stats["shots"] = migrate_shot_images(session, args.dry_run)
        
        # 4. 迁移分镜图片历史
        all_stats["shot_history"] = migrate_shot_image_history(session, args.dry_run)
        
        # 5. 创建默认提示词模板
        all_stats["templates"] = create_default_prompt_templates(session, args.dry_run)
        
        # 打印汇总
        print("\n" + "=" * 60)
        print("📊 迁移统计汇总")
        print("=" * 60)
        
        total_migrated = 0
        total_skipped = 0
        total_errors = 0
        
        for category, stats in all_stats.items():
            migrated = stats.get("migrated", stats.get("created", 0))
            skipped = stats.get("skipped", 0)
            errors = len(stats.get("errors", []))
            
            total_migrated += migrated
            total_skipped += skipped
            total_errors += errors
            
            print(f"\n{category}:")
            print(f"  总数: {stats.get('total', 0)}")
            print(f"  迁移: {migrated}")
            print(f"  跳过: {skipped}")
            if errors:
                print(f"  错误: {errors}")
                for err in stats.get("errors", []):
                    print(f"    - {err}")
        
        print(f"\n总计: 迁移 {total_migrated} 条, 跳过 {total_skipped} 条, 错误 {total_errors} 条")
        
        if args.dry_run:
            print("\n⚠️  这是 DRY RUN - 没有实际修改数据库")
            print("   使用不带 --dry-run 参数重新运行以执行实际迁移")
        else:
            print("\n✅ 迁移完成!")
        
    except Exception as e:
        print(f"\n❌ 迁移过程中发生错误: {str(e)}")
        import traceback
        traceback.print_exc()
        session.rollback()
        return 1
    finally:
        session.close()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

