#!/usr/bin/env python3
"""
简化的世界观提取测试脚本
"""

import json
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def main():
    print("🌍 世界观提取测试")
    print("="*80)
    
    # 设置路径
    work_dir = project_root / "test-xiaoshuo"
    novel_file = work_dir / "《大唐第一家丁》作者：君如意.txt"
    
    if not novel_file.exists():
        print(f"❌ 小说文件不存在: {novel_file}")
        return
    
    # Step 1: 章节切割
    print(f"\n📖 Step 1: 章节切割")
    from agents.splitter_agent import ChapterSplitterAgent
    
    try:
        chapter_agent = ChapterSplitterAgent(work_dir=str(work_dir))
        result = chapter_agent.process_quick(novel_file=str(novel_file))
        print(f"  ✓ 章节切割完成")
    except Exception as e:
        print(f"  ❌ 章节切割出错: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 2: 世界观提取
    print(f"\n🌍 Step 2: 世界观提取")
    from agents.worldbuilding_agent import WorldbuildingAgent
    
    try:
        wb_agent = WorldbuildingAgent(work_dir=str(work_dir))
        result = wb_agent.process_direct()
        
        # 直接读取输出文件
        output_file = work_dir / "phase1_analysis" / "worldbuilding.json"
        
        if output_file.exists():
            print(f"  ✓ 世界观提取完成")
            print(f"  输出文件: {output_file}")
            
            # 加载并显示摘要
            with open(output_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
                print(f"\n📊 提取结果摘要:")
                print(f"  小说类型: {data.get('meta', {}).get('novel_type')}")
                print(f"  世界类型: {data.get('meta', {}).get('world_type')}")
                print(f"  置信度: {data.get('meta', {}).get('analysis_confidence')}")
                print(f"  势力数量: {len(data.get('factions', []))}")
                print(f"  地点数量: {len(data.get('locations', []))}")
                print(f"  物品数量: {len(data.get('artifacts', []))}")
                print(f"  生物数量: {len(data.get('creatures', []))}")
                print(f"  力量等级: {len(data.get('power_system', {}).get('levels', []))}")
                
                # 显示一些关键信息
                print(f"\n🏛️ 势力组织:")
                for faction in data.get('factions', []):
                    print(f"  • {faction.get('name')} ({faction.get('type')})")
                
                print(f"\n📍 重要地点:")
                for loc in data.get('locations', [])[:5]:  # 只显示前5个
                    print(f"  • {loc.get('name')} ({loc.get('type')})")
                
                print(f"\n🗡️ 重要物品:")
                for art in data.get('artifacts', []):
                    print(f"  • {art.get('name')} ({art.get('type')})")
                
                print(f"\n🐉 生物种族:")
                for creature in data.get('creatures', []):
                    print(f"  • {creature.get('name')} ({creature.get('type')})")
        else:
            print(f"  ❌ 输出文件不存在: {output_file}")
            
    except Exception as e:
        print(f"  ❌ 世界观提取出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
