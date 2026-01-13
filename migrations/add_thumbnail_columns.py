"""
数据库迁移：添加多尺寸缩略图字段

为 project_assets 表添加 thumbnail_blur, thumbnail_small, thumbnail_medium, thumbnail_large 字段

使用方式：
    python -m migrations.add_thumbnail_columns
"""
import sqlite3
from pathlib import Path


def migrate():
    """执行迁移"""
    db_path = Path(__file__).parent.parent / "data" / "project.db"
    
    if not db_path.exists():
        print(f"❌ 数据库文件不存在: {db_path}")
        return False
    
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    # 检查字段是否已存在
    cursor.execute("PRAGMA table_info(project_assets)")
    columns = {row[1] for row in cursor.fetchall()}
    
    new_columns = [
        ("thumbnail_blur", "TEXT"),
        ("thumbnail_small", "TEXT"),
        ("thumbnail_medium", "TEXT"),
        ("thumbnail_large", "TEXT"),
    ]
    
    added = 0
    for col_name, col_type in new_columns:
        if col_name not in columns:
            try:
                cursor.execute(f"ALTER TABLE project_assets ADD COLUMN {col_name} {col_type}")
                print(f"✅ 已添加字段: {col_name}")
                added += 1
            except sqlite3.OperationalError as e:
                print(f"⚠️ 添加字段 {col_name} 失败: {e}")
        else:
            print(f"⏭️ 字段已存在: {col_name}")
    
    conn.commit()
    conn.close()
    
    print(f"\n✅ 迁移完成，新增 {added} 个字段")
    return True


if __name__ == "__main__":
    migrate()
