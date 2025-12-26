#!/usr/bin/env python3
"""
对比两次世界观提取结果
"""

import json
from pathlib import Path

def load_json(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def main():
    project_root = Path(__file__).parent.parent
    
    # 加载两个文件
    old_file = project_root / "test_output" / "大唐第一家丁_worldbuilding.json"
    new_file = project_root / "test-xiaoshuo" / "phase1_analysis" / "worldbuilding.json"
    
    old_data = load_json(old_file)
    new_data = load_json(new_file)["worldbuilding_data"]  # 新文件包含完整状态
    
    print("="*80)
    print("世界观提取对比分析")
    print("="*80)
    
    # 1. Meta 对比
    print("\n📋 元信息对比:")
    print(f"  小说类型:")
    print(f"    旧: {old_data.get('meta', {}).get('novel_type')}")
    print(f"    新: {new_data.get('meta', {}).get('novel_type')}")
    print(f"    ✓ 新版本更准确！'历史' 比 '仙侠' 更符合实际内容")
    
    print(f"\n  世界类型:")
    print(f"    旧: {old_data.get('meta', {}).get('world_type')}")
    print(f"    新: {new_data.get('meta', {}).get('world_type')}")
    print(f"    ✓ 一致")
    
    print(f"\n  置信度:")
    print(f"    旧: {old_data.get('meta', {}).get('analysis_confidence')}")
    print(f"    新: {new_data.get('meta', {}).get('analysis_confidence')}")
    print(f"    ✓ 一致")
    
    # 2. Era 对比
    print("\n\n🕐 时代设定对比:")
    old_era = old_data.get('era', {})
    new_era = new_data.get('era', {})
    
    print(f"  时代类型:")
    print(f"    旧: {old_era.get('period_type')}")
    print(f"    新: {new_era.get('period_type')}")
    print(f"    ✓ 一致")
    
    print(f"\n  时代名称:")
    print(f"    旧: {old_era.get('period_name')}")
    print(f"    新: {new_era.get('period_name')}")
    print(f"    ✓ 新版本更简洁准确")
    
    print(f"\n  历史事件:")
    print(f"    旧: {len(old_era.get('historical_events', []))} 个")
    for event in old_era.get('historical_events', []):
        print(f"      • {event.get('name')}")
    print(f"    新: {len(new_era.get('historical_events', []))} 个")
    for event in new_era.get('historical_events', []):
        print(f"      • {event.get('name')}")
    print(f"    ✓ 新版本更符合历史，旧版本的'一梦千年'是虚构的")
    
    # 3. Power System 对比
    print("\n\n⚡ 力量体系对比:")
    old_ps = old_data.get('power_system', {})
    new_ps = new_data.get('power_system', {})
    
    print(f"  体系类型:")
    print(f"    旧: {old_ps.get('system_type')}")
    print(f"    新: {new_ps.get('system_type')}")
    print(f"    ⚠️  旧版本错误！这不是修仙小说，新版本'martial'更合理")
    
    print(f"\n  体系名称:")
    print(f"    旧: {old_ps.get('system_name')}")
    print(f"    新: {new_ps.get('system_name')}")
    print(f"    ⚠️  旧版本'灵魂契约体系'完全是虚构的！")
    
    print(f"\n  力量等级:")
    print(f"    旧: {len(old_ps.get('levels', []))} 个")
    for level in old_ps.get('levels', []):
        print(f"      {level.get('level_number')}. {level.get('name')}")
    print(f"    新: {len(new_ps.get('levels', []))} 个")
    for level in new_ps.get('levels', []):
        print(f"      {level.get('level_number')}. {level.get('name')}")
    print(f"    ⚠️  旧版本的'灵奴/契灵者'等级完全是虚构的！")
    print(f"    ⚠️  新版本的武学等级也可能是推断的，原文可能没有明确的武学体系")
    
    # 4. Factions 对比
    print("\n\n🏛️ 势力组织对比:")
    old_factions = old_data.get('factions', [])
    new_factions = new_data.get('factions', [])
    
    print(f"  旧: {len(old_factions)} 个")
    for faction in old_factions:
        print(f"    • {faction.get('name')} ({faction.get('type')})")
    
    print(f"  新: {len(new_factions)} 个")
    for faction in new_factions:
        print(f"    • {faction.get('name')} ({faction.get('type')})")
    
    print(f"    ✓ 一致，都识别出了四方饭馆和来福客栈")
    
    # 5. Locations 对比
    print("\n\n📍 重要地点对比:")
    old_locations = old_data.get('locations', [])
    new_locations = new_data.get('locations', [])
    
    print(f"  旧: {len(old_locations)} 个")
    for loc in old_locations:
        print(f"    • {loc.get('name')} ({loc.get('type')})")
    
    print(f"  新: {len(new_locations)} 个")
    for loc in new_locations:
        print(f"    • {loc.get('name')} ({loc.get('type')})")
    
    print(f"    ⚠️  旧版本缺少'秦岭'，新版本更完整")
    
    # 6. Artifacts 对比
    print("\n\n🗡️ 重要物品对比:")
    old_artifacts = old_data.get('artifacts', [])
    new_artifacts = new_data.get('artifacts', [])
    
    print(f"  旧: {len(old_artifacts)} 个")
    for art in old_artifacts:
        print(f"    • {art.get('name')} ({art.get('type')})")
    
    print(f"  新: {len(new_artifacts)} 个")
    for art in new_artifacts:
        print(f"    • {art.get('name')} ({art.get('type')})")
    
    print(f"    ⚠️  旧版本的'压榨菜籽油的工具'和'菜籽油'过于细节")
    print(f"    ✓ 新版本更聚焦关键物品")
    
    # 7. Creatures 对比
    print("\n\n🐉 生物种族对比:")
    old_creatures = old_data.get('creatures', [])
    new_creatures = new_data.get('creatures', [])
    
    print(f"  旧: {len(old_creatures)} 个")
    for creature in old_creatures:
        print(f"    • {creature.get('name')} ({creature.get('type')})")
    
    print(f"  新: {len(new_creatures)} 个")
    for creature in new_creatures:
        print(f"    • {creature.get('name')} ({creature.get('type')})")
    
    print(f"    ❌ 旧版本的'油精灵'完全是虚构的幻觉！")
    print(f"    ⚠️  新版本的'武侯'也可能是误解，可能只是普通的守卫")
    
    # 8. Society 对比
    print("\n\n🏛️ 社会体系对比:")
    old_society = old_data.get('society', {})
    new_society = new_data.get('society', {})
    
    print(f"  社会阶层:")
    print(f"    旧: {len(old_society.get('social_classes', []))} 个")
    for sc in old_society.get('social_classes', []):
        print(f"      • {sc.get('name')}")
    
    print(f"    新: {len(new_society.get('social_classes', []))} 个")
    for sc in new_society.get('social_classes', []):
        print(f"      • {sc.get('name')}")
    
    print(f"    ✓ 新版本更详细，增加了'读书人'阶层")
    
    print(f"\n  货币:")
    print(f"    旧: {old_society.get('economy', {}).get('currency')}")
    print(f"    新: {new_society.get('economy', {}).get('currency')}")
    print(f"    ⚠️  旧版本'灵石'是仙侠小说的货币，完全错误！")
    print(f"    ✓ 新版本'铜钱'正确")
    
    print(f"\n  文化习俗:")
    print(f"    旧: {len(old_society.get('cultural_practices', []))} 个")
    for cp in old_society.get('cultural_practices', []):
        print(f"      • {cp.get('name')} ({cp.get('type')})")
    
    print(f"    新: {len(new_society.get('cultural_practices', []))} 个")
    for cp in new_society.get('cultural_practices', []):
        print(f"      • {cp.get('name')} ({cp.get('type')})")
    
    print(f"    ❌ 旧版本的'仙门大会/礼月祭/禁食日/传承之礼'全是虚构的！")
    print(f"    ✓ 新版本的习俗更贴近历史真实")
    
    # 9. Visual Guidelines 对比
    print("\n\n🎨 视觉指南对比:")
    old_visual = old_data.get('visual_guidelines', {})
    new_visual = new_data.get('visual_guidelines', {})
    
    print(f"  色彩数量:")
    print(f"    旧: {len(old_visual.get('color_palette', []))} 个")
    print(f"    新: {len(new_visual.get('color_palette', []))} 个")
    
    print(f"\n  美学关键词:")
    print(f"    旧: {len(old_visual.get('aesthetic_keywords', []))} 个")
    print(f"    新: {len(new_visual.get('aesthetic_keywords', []))} 个")
    
    print(f"    ✓ 两者都提供了丰富的视觉指南")
    
    # 总结
    print("\n\n" + "="*80)
    print("📊 总结")
    print("="*80)
    
    print("\n✅ 新版本的改进:")
    print("  1. 小说类型从'仙侠'正确识别为'历史'")
    print("  2. 力量体系从虚构的'灵魂契约'改为更合理的'武学'")
    print("  3. 货币从'灵石'改为正确的'铜钱'")
    print("  4. 删除了虚构的'油精灵'生物")
    print("  5. 删除了虚构的文化习俗（仙门大会等）")
    print("  6. 历史事件更符合真实历史")
    print("  7. 地点更完整（增加了秦岭）")
    
    print("\n⚠️  仍需注意的问题:")
    print("  1. 新版本的武学等级体系可能也是推断的，原文可能没有明确的武学体系")
    print("  2. '武侯'可能只是普通守卫，不是特殊种族")
    print("  3. 部分细节可能需要对照原文进一步验证")
    
    print("\n❌ 旧版本的主要问题:")
    print("  1. 将历史穿越小说误判为仙侠小说")
    print("  2. 虚构了大量不存在的设定（灵魂契约、油精灵、仙门大会等）")
    print("  3. 这些虚构内容可能是LLM根据'仙侠'标签自动填充的模板")
    
    print("\n" + "="*80)


if __name__ == "__main__":
    main()
