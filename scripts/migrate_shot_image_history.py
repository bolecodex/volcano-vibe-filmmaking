#!/usr/bin/env python3
"""
分镜头图片历史记录表迁移脚本

功能:
1. 创建 shot_image_history 表（如果不存在）
2. 将现有的 storyboard_shots 表中已生成的图片迁移为历史记录 v1

使用方法:
    python scripts/migrate_shot_image_history.py

注意:
- 此脚本是幂等的，可以安全地多次运行
- 已迁移的记录不会重复创建
"""
import sys
import json
from pathlib import Path
from datetime import datetime

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import inspect, text
from backend.models.analysis_db import (
    Base, StoryboardShot, ShotImageHistory, get_database
)


def check_table_exists(engine, table_name: str) -> bool:
    """检查表是否存在"""
    inspector = inspect(engine)
    return table_name in inspector.get_table_names()


def create_history_table(engine):
    """创建历史记录表"""
    if check_table_exists(engine, 'shot_image_history'):
        print("✓ shot_image_history 表已存在")
        return False
    
    # 只创建 ShotImageHistory 表
    ShotImageHistory.__table__.create(engine, checkfirst=True)
    print("✓ 已创建 shot_image_history 表")
    return True


def migrate_existing_images(db):
    """
    将现有的已生成图片迁移为历史记录
    
    只迁移 image_status='completed' 且有 image_path 的记录
    """
    session = db.get_session()
    migrated_count = 0
    skipped_count = 0
    
    try:
        # 查询所有已完成的镜头图片
        shots = session.query(StoryboardShot).filter(
            StoryboardShot.image_status == 'completed',
            StoryboardShot.image_path.isnot(None)
        ).all()
        
        print(f"  找到 {len(shots)} 个已完成的镜头图片需要迁移")
        
        for shot in shots:
            # 检查是否已有历史记录
            existing = session.query(ShotImageHistory).filter(
                ShotImageHistory.shot_id == shot.id
            ).first()
            
            if existing:
                skipped_count += 1
                continue
            
            # 解析 generation_params
            gen_params = None
            generation_type = None
            reference_characters = None
            prompt_used = None
            
            if shot.generation_params:
                try:
                    gen_params = json.loads(shot.generation_params)
                    generation_type = gen_params.get('generation_type')
                    reference_characters = gen_params.get('reference_characters')
                    prompt_used = gen_params.get('prompt')
                except json.JSONDecodeError:
                    pass
            
            # 获取文件信息
            file_size = None
            image_width = None
            image_height = None
            
            if shot.image_path:
                try:
                    image_file = Path(shot.image_path)
                    if image_file.exists():
                        file_size = image_file.stat().st_size
                        try:
                            from PIL import Image
                            with Image.open(image_file) as img:
                                image_width, image_height = img.size
                        except ImportError:
                            pass
                        except Exception:
                            pass
                except Exception:
                    pass
            
            # 创建历史记录
            history = ShotImageHistory(
                shot_id=shot.id,
                version=1,
                is_current=True,
                image_url=shot.image_url,
                image_path=shot.image_path,
                generation_type=generation_type,
                generation_params=shot.generation_params,
                reference_characters=json.dumps(reference_characters, ensure_ascii=False) if reference_characters else None,
                prompt_used=prompt_used or shot.image_prompt,
                status='completed',
                file_size=file_size,
                image_width=image_width,
                image_height=image_height,
                created_by='migration',
                created_at=shot.generated_at or shot.updated_at or datetime.utcnow(),
                note='从现有数据迁移'
            )
            session.add(history)
            migrated_count += 1
        
        session.commit()
        print(f"  ✓ 迁移完成: {migrated_count} 条新记录, {skipped_count} 条已存在跳过")
        
    except Exception as e:
        session.rollback()
        print(f"  ✗ 迁移失败: {str(e)}")
        raise
    finally:
        session.close()
    
    return migrated_count


def verify_migration(db):
    """验证迁移结果"""
    session = db.get_session()
    
    try:
        # 统计信息
        total_shots = session.query(StoryboardShot).count()
        completed_shots = session.query(StoryboardShot).filter(
            StoryboardShot.image_status == 'completed'
        ).count()
        history_records = session.query(ShotImageHistory).count()
        current_versions = session.query(ShotImageHistory).filter(
            ShotImageHistory.is_current == True
        ).count()
        
        print("\n迁移验证结果:")
        print(f"  - 总镜头数: {total_shots}")
        print(f"  - 已完成图片: {completed_shots}")
        print(f"  - 历史记录数: {history_records}")
        print(f"  - 当前版本数: {current_versions}")
        
        # 检查一致性
        if completed_shots == current_versions:
            print("  ✓ 数据一致性检查通过")
        else:
            print(f"  ⚠ 警告: 已完成图片数({completed_shots}) != 当前版本数({current_versions})")
        
    finally:
        session.close()


def main():
    print("=" * 60)
    print("分镜头图片历史记录表迁移脚本")
    print("=" * 60)
    print()
    
    # 获取数据库实例
    print("1. 连接数据库...")
    db = get_database()
    print(f"   数据库路径: {db.db_path}")
    
    # 创建表
    print("\n2. 检查/创建 shot_image_history 表...")
    created = create_history_table(db.engine)
    
    # 迁移数据
    print("\n3. 迁移现有图片数据...")
    migrate_existing_images(db)
    
    # 验证
    print("\n4. 验证迁移结果...")
    verify_migration(db)
    
    print("\n" + "=" * 60)
    print("迁移完成!")
    print("=" * 60)


if __name__ == "__main__":
    main()

