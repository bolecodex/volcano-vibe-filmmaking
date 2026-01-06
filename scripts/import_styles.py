# -*- coding: utf-8 -*-
"""
导入风格模版数据到数据库

从 styles/style.json 读取风格数据，保存到 style_templates 表
"""
import json
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from backend.models.project_db import (
    StyleTemplate,
    get_project_database,
)


def load_styles_from_json(json_path: Path) -> list:
    """从 JSON 文件加载风格数据"""
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data.get('styles', [])


def import_styles_to_db(styles: list, update_existing: bool = True) -> dict:
    """
    将风格数据导入数据库
    
    Args:
        styles: 风格数据列表
        update_existing: 是否更新已存在的记录（按名称匹配）
        
    Returns:
        导入结果统计
    """
    db = get_project_database()
    session = db.get_session()
    
    stats = {
        'created': 0,
        'updated': 0,
        'skipped': 0,
        'errors': []
    }
    
    try:
        for style_data in styles:
            name = style_data.get('name')
            if not name:
                stats['errors'].append(f"缺少名称的风格数据: {style_data}")
                continue
            
            # 查找是否已存在
            existing = session.query(StyleTemplate).filter(
                StyleTemplate.name == name
            ).first()
            
            if existing:
                if update_existing:
                    # 更新现有记录
                    existing.description = style_data.get('description')
                    existing.preview_image_path = style_data.get('image')
                    # 将 description 作为 style_prompt（因为它包含风格描述）
                    existing.style_prompt = style_data.get('description')
                    existing.category = 'anime'  # 默认分类为动漫
                    existing.is_builtin = True
                    existing.is_public = True
                    stats['updated'] += 1
                    print(f"✅ 更新风格: {name}")
                else:
                    stats['skipped'] += 1
                    print(f"⏭️  跳过已存在的风格: {name}")
            else:
                # 创建新记录
                new_style = StyleTemplate(
                    name=name,
                    description=style_data.get('description'),
                    style_prompt=style_data.get('description'),  # 使用描述作为风格提示词
                    preview_image_path=style_data.get('image'),
                    category='anime',  # 默认分类为动漫
                    is_builtin=True,
                    is_public=True,
                )
                session.add(new_style)
                stats['created'] += 1
                print(f"✨ 创建风格: {name}")
        
        session.commit()
        print(f"\n📊 导入完成:")
        print(f"   - 新建: {stats['created']}")
        print(f"   - 更新: {stats['updated']}")
        print(f"   - 跳过: {stats['skipped']}")
        if stats['errors']:
            print(f"   - 错误: {len(stats['errors'])}")
            for err in stats['errors']:
                print(f"     ⚠️  {err}")
                
    except Exception as e:
        session.rollback()
        print(f"❌ 导入失败: {e}")
        raise
    finally:
        session.close()
    
    return stats


def list_all_styles():
    """列出数据库中所有风格模版"""
    db = get_project_database()
    session = db.get_session()
    
    try:
        styles = session.query(StyleTemplate).all()
        print(f"\n📋 数据库中的风格模版 (共 {len(styles)} 个):")
        print("-" * 60)
        for style in styles:
            print(f"  [{style.id}] {style.name}")
            print(f"      描述: {style.description[:50]}..." if style.description and len(style.description) > 50 else f"      描述: {style.description}")
            print(f"      预览图: {style.preview_image_path}")
            print(f"      内置: {'是' if style.is_builtin else '否'}")
            print()
    finally:
        session.close()


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='导入风格模版数据到数据库')
    parser.add_argument('--list', '-l', action='store_true', help='列出所有风格')
    parser.add_argument('--no-update', action='store_true', help='不更新已存在的记录')
    parser.add_argument('--json', type=str, default=None, help='指定 JSON 文件路径')
    
    args = parser.parse_args()
    
    if args.list:
        list_all_styles()
        return
    
    # 确定 JSON 文件路径
    if args.json:
        json_path = Path(args.json)
    else:
        json_path = project_root / 'styles' / 'style.json'
    
    if not json_path.exists():
        print(f"❌ 文件不存在: {json_path}")
        sys.exit(1)
    
    print(f"📁 读取风格数据: {json_path}")
    
    # 加载数据
    styles = load_styles_from_json(json_path)
    print(f"📖 找到 {len(styles)} 个风格定义")
    
    # 导入数据库
    update_existing = not args.no_update
    import_styles_to_db(styles, update_existing=update_existing)
    
    # 显示结果
    list_all_styles()


if __name__ == '__main__':
    main()

