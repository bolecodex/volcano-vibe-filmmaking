#!/usr/bin/env python3
"""
世界观提取对比测试脚本

功能：
1. 检查项目是否已初始化，如果没有则先运行章节切割
2. 运行 worldbuilding agent 生成新的世界观数据
3. 加载旧的世界观数据
4. 对比分析两次结果的差异
5. 生成详细的对比报告
"""

import json
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Set

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from agents.worldbuilding_agent import WorldbuildingAgent


def load_json(file_path: Path) -> Dict[str, Any]:
    """加载 JSON 文件"""
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(data: Dict[str, Any], file_path: Path):
    """保存 JSON 文件"""
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def compare_lists(old_list: List, new_list: List, key_field: str = "name") -> Dict[str, Any]:
    """对比两个列表的差异"""
    old_items = {item.get(key_field, str(i)): item for i, item in enumerate(old_list)}
    new_items = {item.get(key_field, str(i)): item for i, item in enumerate(new_list)}
    
    old_keys = set(old_items.keys())
    new_keys = set(new_items.keys())
    
    return {
        "old_count": len(old_list),
        "new_count": len(new_list),
        "added": list(new_keys - old_keys),
        "removed": list(old_keys - new_keys),
        "common": list(old_keys & new_keys),
        "old_items": old_items,
        "new_items": new_items
    }


def compare_worldbuilding(old_data: Dict[str, Any], new_data: Dict[str, Any]) -> Dict[str, Any]:
    """对比两个世界观数据"""
    comparison = {
        "timestamp": datetime.now().isoformat(),
        "summary": {},
        "meta": {},
        "era": {},
        "geography": {},
        "society": {},
        "power_system": {},
        "factions": {},
        "locations": {},
        "artifacts": {},
        "creatures": {},
        "language_and_terms": {},
        "visual_guidelines": {}
    }
    
    # 1. Meta 对比
    old_meta = old_data.get("meta", {})
    new_meta = new_data.get("meta", {})
    comparison["meta"] = {
        "novel_type": {
            "old": old_meta.get("novel_type"),
            "new": new_meta.get("novel_type"),
            "changed": old_meta.get("novel_type") != new_meta.get("novel_type")
        },
        "world_type": {
            "old": old_meta.get("world_type"),
            "new": new_meta.get("world_type"),
            "changed": old_meta.get("world_type") != new_meta.get("world_type")
        },
        "confidence": {
            "old": old_meta.get("analysis_confidence"),
            "new": new_meta.get("analysis_confidence"),
            "diff": new_meta.get("analysis_confidence", 0) - old_meta.get("analysis_confidence", 0)
        }
    }
    
    # 2. Era 对比
    old_era = old_data.get("era", {})
    new_era = new_data.get("era", {})
    comparison["era"] = {
        "period_type": {
            "old": old_era.get("period_type"),
            "new": new_era.get("period_type"),
            "changed": old_era.get("period_type") != new_era.get("period_type")
        },
        "period_name": {
            "old": old_era.get("period_name"),
            "new": new_era.get("period_name"),
            "changed": old_era.get("period_name") != new_era.get("period_name")
        },
        "historical_events": compare_lists(
            old_era.get("historical_events", []),
            new_era.get("historical_events", []),
            "name"
        )
    }
    
    # 3. Geography 对比
    old_geo = old_data.get("geography", {})
    new_geo = new_data.get("geography", {})
    comparison["geography"] = {
        "main_regions": compare_lists(
            old_geo.get("main_regions", []),
            new_geo.get("main_regions", []),
            "name"
        ),
        "special_locations": compare_lists(
            old_geo.get("special_locations", []),
            new_geo.get("special_locations", []),
            "name"
        )
    }
    
    # 4. Society 对比
    old_soc = old_data.get("society", {})
    new_soc = new_data.get("society", {})
    comparison["society"] = {
        "social_classes": compare_lists(
            old_soc.get("social_classes", []),
            new_soc.get("social_classes", []),
            "name"
        ),
        "cultural_practices": compare_lists(
            old_soc.get("cultural_practices", []),
            new_soc.get("cultural_practices", []),
            "name"
        ),
        "economy": {
            "currency": {
                "old": old_soc.get("economy", {}).get("currency"),
                "new": new_soc.get("economy", {}).get("currency"),
                "changed": old_soc.get("economy", {}).get("currency") != new_soc.get("economy", {}).get("currency")
            }
        }
    }
    
    # 5. Power System 对比
    old_ps = old_data.get("power_system", {})
    new_ps = new_data.get("power_system", {})
    comparison["power_system"] = {
        "system_type": {
            "old": old_ps.get("system_type"),
            "new": new_ps.get("system_type"),
            "changed": old_ps.get("system_type") != new_ps.get("system_type")
        },
        "system_name": {
            "old": old_ps.get("system_name"),
            "new": new_ps.get("system_name"),
            "changed": old_ps.get("system_name") != new_ps.get("system_name")
        },
        "levels": compare_lists(
            old_ps.get("levels", []),
            new_ps.get("levels", []),
            "name"
        ),
        "special_abilities": compare_lists(
            old_ps.get("special_abilities", []),
            new_ps.get("special_abilities", []),
            "name"
        )
    }
    
    # 6. Factions 对比
    comparison["factions"] = compare_lists(
        old_data.get("factions", []),
        new_data.get("factions", []),
        "name"
    )
    
    # 7. Locations 对比
    comparison["locations"] = compare_lists(
        old_data.get("locations", []),
        new_data.get("locations", []),
        "name"
    )
    
    # 8. Artifacts 对比
    comparison["artifacts"] = compare_lists(
        old_data.get("artifacts", []),
        new_data.get("artifacts", []),
        "name"
    )
    
    # 9. Creatures 对比
    comparison["creatures"] = compare_lists(
        old_data.get("creatures", []),
        new_data.get("creatures", []),
        "name"
    )
    
    # 10. Language and Terms 对比
    old_lang = old_data.get("language_and_terms", {})
    new_lang = new_data.get("language_and_terms", {})
    comparison["language_and_terms"] = {
        "honorifics": compare_lists(
            old_lang.get("honorifics", []),
            new_lang.get("honorifics", []),
            "term"
        ),
        "special_terms": compare_lists(
            old_lang.get("special_terms", []),
            new_lang.get("special_terms", []),
            "term"
        )
    }
    
    # 11. Visual Guidelines 对比
    old_vis = old_data.get("visual_guidelines", {})
    new_vis = new_data.get("visual_guidelines", {})
    comparison["visual_guidelines"] = {
        "color_palette": {
            "old": old_vis.get("color_palette", []),
            "new": new_vis.get("color_palette", []),
            "added": list(set(new_vis.get("color_palette", [])) - set(old_vis.get("color_palette", []))),
            "removed": list(set(old_vis.get("color_palette", [])) - set(new_vis.get("color_palette", [])))
        },
        "aesthetic_keywords": {
            "old_count": len(old_vis.get("aesthetic_keywords", [])),
            "new_count": len(new_vis.get("aesthetic_keywords", [])),
            "added": list(set(new_vis.get("aesthetic_keywords", [])) - set(old_vis.get("aesthetic_keywords", []))),
            "removed": list(set(old_vis.get("aesthetic_keywords", [])) - set(new_vis.get("aesthetic_keywords", [])))
        }
    }
    
    # 生成摘要
    comparison["summary"] = {
        "meta_changed": comparison["meta"]["novel_type"]["changed"] or comparison["meta"]["world_type"]["changed"],
        "era_changed": comparison["era"]["period_type"]["changed"] or comparison["era"]["period_name"]["changed"],
        "factions_added": len(comparison["factions"]["added"]),
        "factions_removed": len(comparison["factions"]["removed"]),
        "locations_added": len(comparison["locations"]["added"]),
        "locations_removed": len(comparison["locations"]["removed"]),
        "artifacts_added": len(comparison["artifacts"]["added"]),
        "artifacts_removed": len(comparison["artifacts"]["removed"]),
        "creatures_added": len(comparison["creatures"]["added"]),
        "creatures_removed": len(comparison["creatures"]["removed"]),
        "power_system_changed": comparison["power_system"]["system_type"]["changed"],
        "total_changes": 0  # 将在下面计算
    }
    
    # 计算总变化数
    total_changes = 0
    if comparison["summary"]["meta_changed"]:
        total_changes += 1
    if comparison["summary"]["era_changed"]:
        total_changes += 1
    total_changes += comparison["summary"]["factions_added"] + comparison["summary"]["factions_removed"]
    total_changes += comparison["summary"]["locations_added"] + comparison["summary"]["locations_removed"]
    total_changes += comparison["summary"]["artifacts_added"] + comparison["summary"]["artifacts_removed"]
    total_changes += comparison["summary"]["creatures_added"] + comparison["summary"]["creatures_removed"]
    
    comparison["summary"]["total_changes"] = total_changes
    
    return comparison


def print_comparison_report(comparison: Dict[str, Any]):
    """打印对比报告"""
    print("\n" + "="*80)
    print("世界观提取对比报告")
    print("="*80)
    
    # 摘要
    summary = comparison["summary"]
    print(f"\n📊 总体摘要:")
    print(f"  总变化数: {summary['total_changes']}")
    print(f"  元信息变化: {'是' if summary['meta_changed'] else '否'}")
    print(f"  时代设定变化: {'是' if summary['era_changed'] else '否'}")
    print(f"  力量体系变化: {'是' if summary['power_system_changed'] else '否'}")
    
    # Meta 对比
    print(f"\n📋 元信息对比:")
    meta = comparison["meta"]
    print(f"  小说类型: {meta['novel_type']['old']} → {meta['novel_type']['new']}")
    print(f"  世界类型: {meta['world_type']['old']} → {meta['world_type']['new']}")
    print(f"  置信度: {meta['confidence']['old']:.2f} → {meta['confidence']['new']:.2f} (差异: {meta['confidence']['diff']:+.2f})")
    
    # Era 对比
    print(f"\n🕐 时代设定对比:")
    era = comparison["era"]
    print(f"  时代类型: {era['period_type']['old']} → {era['period_type']['new']}")
    print(f"  时代名称: {era['period_name']['old']} → {era['period_name']['new']}")
    print(f"  历史事件: {era['historical_events']['old_count']} → {era['historical_events']['new_count']}")
    if era['historical_events']['added']:
        print(f"    新增: {', '.join(era['historical_events']['added'])}")
    if era['historical_events']['removed']:
        print(f"    删除: {', '.join(era['historical_events']['removed'])}")
    
    # Power System 对比
    print(f"\n⚡ 力量体系对比:")
    ps = comparison["power_system"]
    print(f"  体系类型: {ps['system_type']['old']} → {ps['system_type']['new']}")
    print(f"  体系名称: {ps['system_name']['old']} → {ps['system_name']['new']}")
    print(f"  等级数量: {ps['levels']['old_count']} → {ps['levels']['new_count']}")
    if ps['levels']['added']:
        print(f"    新增等级: {', '.join(ps['levels']['added'])}")
    if ps['levels']['removed']:
        print(f"    删除等级: {', '.join(ps['levels']['removed'])}")
    
    # Factions 对比
    print(f"\n🏛️ 势力组织对比:")
    factions = comparison["factions"]
    print(f"  数量: {factions['old_count']} → {factions['new_count']}")
    if factions['added']:
        print(f"  新增: {', '.join(factions['added'])}")
    if factions['removed']:
        print(f"  删除: {', '.join(factions['removed'])}")
    
    # Locations 对比
    print(f"\n📍 重要地点对比:")
    locations = comparison["locations"]
    print(f"  数量: {locations['old_count']} → {locations['new_count']}")
    if locations['added']:
        print(f"  新增: {', '.join(locations['added'])}")
    if locations['removed']:
        print(f"  删除: {', '.join(locations['removed'])}")
    
    # Artifacts 对比
    print(f"\n🗡️ 重要物品对比:")
    artifacts = comparison["artifacts"]
    print(f"  数量: {artifacts['old_count']} → {artifacts['new_count']}")
    if artifacts['added']:
        print(f"  新增: {', '.join(artifacts['added'])}")
    if artifacts['removed']:
        print(f"  删除: {', '.join(artifacts['removed'])}")
    
    # Creatures 对比
    print(f"\n🐉 生物种族对比:")
    creatures = comparison["creatures"]
    print(f"  数量: {creatures['old_count']} → {creatures['new_count']}")
    if creatures['added']:
        print(f"  新增: {', '.join(creatures['added'])}")
    if creatures['removed']:
        print(f"  删除: {', '.join(creatures['removed'])}")
    
    # Society 对比
    print(f"\n🏛️ 社会体系对比:")
    society = comparison["society"]
    print(f"  社会阶层: {society['social_classes']['old_count']} → {society['social_classes']['new_count']}")
    print(f"  文化习俗: {society['cultural_practices']['old_count']} → {society['cultural_practices']['new_count']}")
    print(f"  货币: {society['economy']['currency']['old']} → {society['economy']['currency']['new']}")
    
    # Visual Guidelines 对比
    print(f"\n🎨 视觉指南对比:")
    visual = comparison["visual_guidelines"]
    print(f"  色彩数量: {len(visual['color_palette']['old'])} → {len(visual['color_palette']['new'])}")
    print(f"  美学关键词: {visual['aesthetic_keywords']['old_count']} → {visual['aesthetic_keywords']['new_count']}")
    
    print("\n" + "="*80)


def check_and_initialize_project(work_dir: Path, novel_file: Path) -> bool:
    """检查项目是否已初始化，如果没有则初始化"""
    phase1_dir = work_dir / "phase1_analysis"
    chapters_dir = phase1_dir / "chapters"
    
    # 检查是否已有章节数据
    if chapters_dir.exists() and list(chapters_dir.glob("*.txt")):
        print(f"  ✓ 项目已初始化，章节数据存在")
        return True
    
    print(f"  ⚠️  项目未初始化，开始处理小说...")
    
    # 创建必要的目录
    phase1_dir.mkdir(parents=True, exist_ok=True)
    
    # 运行章节切割
    try:
        from run_novel_processing import process_novel
        
        print(f"  📖 小说文件: {novel_file.name}")
        print(f"  🔪 开始章节切割...")
        
        result = process_novel(
            novel_path=str(novel_file),
            output_dir=str(work_dir),
            steps=["chapter"]  # 只运行章节切割
        )
        
        if result.get("status") == "success":
            print(f"  ✓ 章节切割完成")
            return True
        else:
            print(f"  ❌ 章节切割失败: {result.get('error', '未知错误')}")
            return False
            
    except Exception as e:
        print(f"  ❌ 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主函数"""
    print("🌍 世界观提取对比测试")
    print("="*80)
    
    # 1. 设置路径
    work_dir = project_root / "test-xiaoshuo"
    novel_file = work_dir / "《大唐第一家丁》作者：君如意.txt"
    old_file = project_root / "test_output" / "大唐第一家丁_worldbuilding.json"
    new_file = project_root / "test_output" / "大唐第一家丁_worldbuilding_new.json"
    comparison_file = project_root / "test_output" / "worldbuilding_comparison.json"
    
    if not work_dir.exists():
        print(f"❌ 工作目录不存在: {work_dir}")
        return
    
    if not novel_file.exists():
        print(f"❌ 小说文件不存在: {novel_file}")
        return
    
    if not old_file.exists():
        print(f"❌ 旧数据文件不存在: {old_file}")
        return
    
    # 2. 检查并初始化项目
    print(f"\n📂 检查项目状态...")
    if not check_and_initialize_project(work_dir, novel_file):
        print(f"❌ 项目初始化失败")
        return
    
    # 3. 加载旧数据
    print(f"\n📂 加载旧数据: {old_file.name}")
    old_data = load_json(old_file)
    print(f"  ✓ 加载成功")
    
    # 4. 运行 worldbuilding agent
    print(f"\n🚀 运行 Worldbuilding Agent...")
    print(f"  工作目录: {work_dir}")
    
    try:
        agent = WorldbuildingAgent(work_dir=str(work_dir))
        result = agent.process_direct()
        
        if result.get("status") == "success":
            print(f"  ✓ 处理成功")
            
            # 5. 加载新数据
            output_file = Path(result.get("output_file"))
            if output_file.exists():
                new_data = load_json(output_file)
                
                # 保存为新文件以便对比
                save_json(new_data, new_file)
                print(f"  ✓ 新数据已保存: {new_file.name}")
                
                # 6. 对比分析
                print(f"\n🔍 对比分析中...")
                comparison = compare_worldbuilding(old_data, new_data)
                
                # 7. 保存对比结果
                save_json(comparison, comparison_file)
                print(f"  ✓ 对比结果已保存: {comparison_file.name}")
                
                # 8. 打印报告
                print_comparison_report(comparison)
                
                # 9. 详细差异分析
                print(f"\n📝 详细差异分析:")
                print(f"  完整对比数据已保存到: {comparison_file}")
                print(f"  旧数据: {old_file}")
                print(f"  新数据: {new_file}")
                
            else:
                print(f"  ❌ 输出文件不存在: {output_file}")
        else:
            print(f"  ❌ 处理失败: {result.get('error', '未知错误')}")
            
    except Exception as e:
        print(f"  ❌ 运行出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
