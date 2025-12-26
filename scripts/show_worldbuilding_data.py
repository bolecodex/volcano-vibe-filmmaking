#!/usr/bin/env python3
"""
展示世界观提取数据的详细内容
"""

import json
from pathlib import Path

def print_section(title, symbol="="):
    print(f"\n{symbol*80}")
    print(f"{title}")
    print(f"{symbol*80}")

def print_subsection(title):
    print(f"\n{'─'*80}")
    print(f"📌 {title}")
    print(f"{'─'*80}")

def main():
    project_root = Path(__file__).parent.parent
    
    # 加载新生成的数据
    new_file = project_root / "test-xiaoshuo" / "phase1_analysis" / "worldbuilding.json"
    
    with open(new_file, 'r', encoding='utf-8') as f:
        full_data = json.load(f)
    
    data = full_data["worldbuilding_data"]
    
    print_section("🌍 世界观提取数据详细展示", "=")
    
    # 1. 元信息
    print_subsection("元信息 (Meta)")
    meta = data.get('meta', {})
    print(f"  小说类型: {meta.get('novel_type')}")
    print(f"  世界类型: {meta.get('world_type')}")
    print(f"  分析置信度: {meta.get('analysis_confidence')}")
    print(f"  提取备注: {meta.get('extraction_notes', [])}")
    
    # 2. 时代设定
    print_subsection("时代设定 (Era)")
    era = data.get('era', {})
    print(f"  时代类型: {era.get('period_type')}")
    print(f"  时代名称: {era.get('period_name')}")
    print(f"  时间描述: {era.get('time_description', '')[:200]}...")
    print(f"\n  历史事件 ({len(era.get('historical_events', []))} 个):")
    for i, event in enumerate(era.get('historical_events', []), 1):
        print(f"    {i}. {event.get('name')} ({event.get('time')})")
        print(f"       描述: {event.get('description', '')[:100]}...")
        print(f"       影响: {event.get('impact', '')[:100]}...")
    
    # 3. 地理设定
    print_subsection("地理设定 (Geography)")
    geo = data.get('geography', {})
    print(f"  世界范围: {geo.get('world_scope', '')[:200]}...")
    print(f"\n  主要区域 ({len(geo.get('main_regions', []))} 个):")
    for region in geo.get('main_regions', []):
        print(f"    • {region.get('name')} ({region.get('type')})")
        print(f"      描述: {region.get('description', '')[:100]}...")
        print(f"      气候: {region.get('climate')}")
    
    print(f"\n  特殊地点 ({len(geo.get('special_locations', []))} 个):")
    for loc in geo.get('special_locations', []):
        print(f"    • {loc.get('name')} ({loc.get('type')})")
        print(f"      区域: {loc.get('region')}")
        print(f"      描述: {loc.get('description', '')[:100]}...")
        print(f"      首次出现: 第{loc.get('first_appearance')}章")
    
    # 4. 社会体系
    print_subsection("社会体系 (Society)")
    society = data.get('society', {})
    print(f"  政治结构: {society.get('political_structure', '')[:200]}...")
    
    print(f"\n  社会阶层 ({len(society.get('social_classes', []))} 个):")
    for sc in society.get('social_classes', []):
        print(f"    • {sc.get('name')} ({sc.get('population_ratio')})")
        print(f"      特征: {sc.get('characteristics', '')[:100]}...")
    
    economy = society.get('economy', {})
    print(f"\n  经济体系:")
    print(f"    货币: {economy.get('currency')}")
    print(f"    贸易商品: {', '.join(economy.get('trade_goods', []))}")
    print(f"    常见职业: {', '.join(economy.get('occupations', []))}")
    
    print(f"\n  文化习俗 ({len(society.get('cultural_practices', []))} 个):")
    for cp in society.get('cultural_practices', []):
        print(f"    • {cp.get('name')} ({cp.get('type')})")
        print(f"      {cp.get('description', '')[:150]}...")
    
    # 5. 力量体系
    print_subsection("力量体系 (Power System)")
    ps = data.get('power_system', {})
    print(f"  体系类型: {ps.get('system_type')}")
    print(f"  体系名称: {ps.get('system_name')}")
    print(f"  力量来源: {ps.get('power_source')}")
    
    print(f"\n  等级体系 ({len(ps.get('levels', []))} 个):")
    for level in ps.get('levels', []):
        print(f"    {level.get('level_number')}. {level.get('name')}")
        print(f"       描述: {level.get('description')}")
        print(f"       能力: {', '.join(level.get('abilities', []))}")
        print(f"       要求: {level.get('requirements', '')[:100]}...")
    
    print(f"\n  特殊能力 ({len(ps.get('special_abilities', []))} 个):")
    for ability in ps.get('special_abilities', []):
        print(f"    • {ability.get('name')} ({ability.get('type')})")
        print(f"      效果: {ability.get('effect')}")
        print(f"      使用者: {ability.get('user')}")
    
    print(f"\n  规则与限制 ({len(ps.get('rules_and_limits', []))} 条):")
    for i, rule in enumerate(ps.get('rules_and_limits', []), 1):
        print(f"    {i}. {rule}")
    
    # 6. 势力组织
    print_subsection("势力组织 (Factions)")
    factions = data.get('factions', [])
    print(f"  共 {len(factions)} 个势力:")
    for faction in factions:
        print(f"\n    🏛️ {faction.get('name')} ({faction.get('type')})")
        print(f"       描述: {faction.get('description')}")
        print(f"       势力等级: {faction.get('power_level')}")
        print(f"       领地: {faction.get('territory')}")
        print(f"       领导者: {faction.get('leader')}")
        print(f"       关键成员: {', '.join(faction.get('key_members', []))}")
        print(f"       盟友: {', '.join(faction.get('allies', [])) or '无'}")
        print(f"       敌对: {', '.join(faction.get('enemies', []))}")
        print(f"       标志元素: {', '.join(faction.get('signature_elements', []))}")
    
    # 7. 重要地点
    print_subsection("重要地点 (Locations)")
    locations = data.get('locations', [])
    print(f"  共 {len(locations)} 个地点:")
    for loc in locations:
        print(f"\n    📍 {loc.get('name')} ({loc.get('type')})")
        print(f"       区域: {loc.get('region')}")
        print(f"       描述: {loc.get('description')}")
        print(f"       视觉: {loc.get('visual_description')}")
        print(f"       氛围: {loc.get('atmosphere')}")
        print(f"       重要性: {loc.get('significance', '')[:100]}...")
        print(f"       首次出现: 第{loc.get('first_appearance')}章")
    
    # 8. 重要物品
    print_subsection("重要物品 (Artifacts)")
    artifacts = data.get('artifacts', [])
    print(f"  共 {len(artifacts)} 个物品:")
    for art in artifacts:
        print(f"\n    🗡️ {art.get('name')} ({art.get('type')})")
        print(f"       稀有度: {art.get('rarity')}")
        print(f"       描述: {art.get('description')}")
        print(f"       视觉: {art.get('visual_description', '')[:100]}...")
        print(f"       能力: {', '.join(art.get('abilities', []))}")
        print(f"       拥有者: {art.get('owner')}")
        print(f"       重要性: {art.get('significance', '')[:100]}...")
    
    # 9. 生物种族
    print_subsection("生物种族 (Creatures)")
    creatures = data.get('creatures', [])
    print(f"  共 {len(creatures)} 个种族:")
    for creature in creatures:
        print(f"\n    🐉 {creature.get('name')} ({creature.get('type')})")
        print(f"       描述: {creature.get('description')}")
        print(f"       视觉: {creature.get('visual_description', '')[:100]}...")
        print(f"       能力: {', '.join(creature.get('abilities', []))}")
        print(f"       栖息地: {creature.get('habitat')}")
        print(f"       与人类关系: {creature.get('relation_to_humans', '')[:100]}...")
    
    # 10. 语言术语
    print_subsection("语言术语 (Language & Terms)")
    lang = data.get('language_and_terms', {})
    
    print(f"  称谓体系 ({len(lang.get('honorifics', []))} 个):")
    for hon in lang.get('honorifics', []):
        print(f"    • {hon.get('term')} - {hon.get('usage')} ({hon.get('social_level')})")
    
    print(f"\n  专有名词 ({len(lang.get('special_terms', []))} 个):")
    for term in lang.get('special_terms', []):
        print(f"    • {term.get('term')}: {term.get('meaning', '')[:100]}...")
    
    print(f"\n  语言风格:")
    print(f"    {lang.get('speech_style', '')[:200]}...")
    
    # 11. 视觉指南
    print_subsection("视觉指南 (Visual Guidelines)")
    visual = data.get('visual_guidelines', {})
    print(f"  整体美学: {visual.get('overall_aesthetic', '')[:200]}...")
    print(f"  建筑风格: {visual.get('architecture_style', '')[:200]}...")
    print(f"  服饰风格: {visual.get('clothing_style', '')[:200]}...")
    print(f"  武器风格: {visual.get('weapon_style', '')[:200]}...")
    
    print(f"\n  色彩方案 ({len(visual.get('color_palette', []))} 个):")
    colors = visual.get('color_palette', [])
    print(f"    {', '.join(colors)}")
    
    print(f"\n  光影氛围:")
    print(f"    {visual.get('lighting_atmosphere', '')[:200]}...")
    
    print(f"\n  参考灵感 ({len(visual.get('reference_inspirations', []))} 个):")
    for ref in visual.get('reference_inspirations', []):
        print(f"    • {ref}")
    
    print(f"\n  美学关键词 ({len(visual.get('aesthetic_keywords', []))} 个):")
    keywords = visual.get('aesthetic_keywords', [])
    for i in range(0, len(keywords), 5):
        print(f"    {', '.join(keywords[i:i+5])}")
    
    # 统计信息
    print_section("📊 数据统计", "=")
    print(f"  章节数量: {full_data.get('chapter_count')}")
    print(f"  处理章节: {full_data.get('processed_chapters')}")
    print(f"  分组数量: {full_data.get('num_groups')}")
    print(f"  处理分组: {full_data.get('processed_groups')}")
    print(f"  检测类型: {full_data.get('detected_novel_type')}")
    print(f"\n  内容统计:")
    print(f"    历史事件: {len(era.get('historical_events', []))} 个")
    print(f"    主要区域: {len(geo.get('main_regions', []))} 个")
    print(f"    特殊地点: {len(geo.get('special_locations', []))} 个")
    print(f"    社会阶层: {len(society.get('social_classes', []))} 个")
    print(f"    文化习俗: {len(society.get('cultural_practices', []))} 个")
    print(f"    力量等级: {len(ps.get('levels', []))} 个")
    print(f"    特殊能力: {len(ps.get('special_abilities', []))} 个")
    print(f"    势力组织: {len(factions)} 个")
    print(f"    重要地点: {len(locations)} 个")
    print(f"    重要物品: {len(artifacts)} 个")
    print(f"    生物种族: {len(creatures)} 个")
    print(f"    称谓体系: {len(lang.get('honorifics', []))} 个")
    print(f"    专有名词: {len(lang.get('special_terms', []))} 个")
    print(f"    色彩方案: {len(visual.get('color_palette', []))} 个")
    print(f"    美学关键词: {len(visual.get('aesthetic_keywords', []))} 个")
    
    print("\n" + "="*80)


if __name__ == "__main__":
    main()
