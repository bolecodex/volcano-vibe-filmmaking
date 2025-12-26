#!/usr/bin/env python3
"""
测试 WorldbuildingAgent - 《大唐第一家丁》

测试世界观构建功能（使用 DeepAgent）

使用方法:
    python scripts/test_datang_worldbuilding.py --test [load|detect|direct|full]
    
示例:
    python scripts/test_datang_worldbuilding.py --test load
    python scripts/test_datang_worldbuilding.py --test direct --chapters 10
    python scripts/test_datang_worldbuilding.py --test full
"""

import sys
import json
import textwrap
from pathlib import Path
from datetime import datetime

# 添加项目根目录到 path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.worldbuilding_agent import WorldbuildingAgent
from agents.character_agent import CharacterAgent
from agents.llm_config import create_llm, get_llm_config
from schemas import OutputManager


# ============================================================================
# 配置
# ============================================================================

# 大唐第一家丁章节目录
DATANG_CHAPTERS_DIR = Path(__file__).parent.parent / "tests" / "《大唐第一家丁》作者：君如意"

# 项目输出目录
PROJECT_DIR = Path(__file__).parent.parent / "tests" / "output" / "《大唐第一家丁》作者：君如意"

# 输出宽度
WIDTH = 70


# ============================================================================
# 工具函数
# ============================================================================

def print_header(title: str, char: str = "="):
    """打印标题"""
    print()
    print(char * WIDTH)
    print(f" {title}")
    print(char * WIDTH)


def print_section(title: str):
    """打印小节标题"""
    print()
    print(f"▸ {title}")
    print("-" * WIDTH)


def print_kv(key: str, value: str, indent: int = 2):
    """打印键值对"""
    prefix = " " * indent
    print(f"{prefix}{key}: {value}")


def print_text(text: str, indent: int = 2, max_width: int = 60):
    """打印长文本（自动换行）"""
    prefix = " " * indent
    wrapped = textwrap.fill(str(text), width=max_width)
    for line in wrapped.split("\n"):
        print(f"{prefix}{line}")


def print_list(items: list, indent: int = 2, max_items: int = 5):
    """打印列表"""
    prefix = " " * indent
    for i, item in enumerate(items[:max_items]):
        if isinstance(item, dict):
            print(f"{prefix}• {item.get('name', item)}")
        else:
            print(f"{prefix}• {item}")
    if len(items) > max_items:
        print(f"{prefix}  ... 共 {len(items)} 项")


def print_success(msg: str):
    """打印成功消息"""
    print(f"  ✅ {msg}")


def print_error(msg: str):
    """打印错误消息"""
    print(f"  ❌ {msg}")


def print_info(msg: str):
    """打印信息"""
    print(f"  ℹ️  {msg}")


def setup_project(max_chapters: int = 10):
    """设置项目目录结构"""
    import shutil
    import re
    
    project_dir = PROJECT_DIR
    chapters_dir = project_dir / "phase1_analysis" / "chapters"
    chapters_dir.mkdir(parents=True, exist_ok=True)
    
    # 复制章节文件
    source_chapters = DATANG_CHAPTERS_DIR
    if source_chapters.exists():
        for src_file in sorted(source_chapters.glob("chapter_*.txt"))[:max_chapters]:
            dst_file = chapters_dir / src_file.name
            if not dst_file.exists():
                shutil.copy(src_file, dst_file)
        
        # 创建 index.json
        index_file = chapters_dir / "index.json"
        chapters_list = []
        for f in sorted(chapters_dir.glob("chapter_*.txt")):
            match = re.match(r"chapter_(\d+)\.txt", f.name)
            if match:
                idx = int(match.group(1))
                chapters_list.append({
                    "index": idx,
                    "filename": f.name,
                    "filepath": str(f),
                    "title": f"第{idx}章"
                })
        with open(index_file, 'w', encoding='utf-8') as f:
            json.dump({"chapters": chapters_list}, f, ensure_ascii=False, indent=2)
    
    # 创建 manifest.json
    manifest_file = project_dir / "manifest.json"
    with open(manifest_file, 'w', encoding='utf-8') as f:
        json.dump({
            "novel_name": "大唐第一家丁",
            "author": "君如意",
            "created_at": datetime.now().isoformat(),
            "artifacts": []
        }, f, ensure_ascii=False, indent=2)
    
    return OutputManager(str(project_dir))


# ============================================================================
# 测试函数
# ============================================================================

def test_load_chapters():
    """测试加载章节"""
    print_header("📂 测试加载章节")
    
    output_manager = setup_project(max_chapters=10)
    
    from agents.worldbuilding_agent.extractor import WorldbuildingExtractor
    extractor = WorldbuildingExtractor(output_manager=output_manager)
    
    result = extractor.load_chapters_from_project()
    
    print_section("加载结果")
    print_kv("章节目录", result['chapters_dir'])
    print_kv("章节数量", str(result['chapter_count']))
    print_kv("每组章节数", str(result['chapters_per_group']))
    print_kv("分组数", str(result['num_groups']))
    
    # 读取前3章预览
    print_section("章节预览 (前3章)")
    chapters = extractor.get_chapter_list()[:3]
    for ch in chapters:
        content = extractor.read_chapter_content(ch["index"])
        print()
        print(f"  【第{ch['index']}章】{ch.get('title', '')}")
        preview = content[:150].replace("\n", " ").strip()
        print_text(preview + "...", indent=4)
    
    print_success(f"成功加载 {result['chapter_count']} 个章节")
    return extractor


def test_detect_novel_type():
    """测试检测小说类型"""
    print_header("🔍 测试检测小说类型")
    
    output_manager = setup_project(max_chapters=10)
    
    from agents.worldbuilding_agent.extractor import WorldbuildingExtractor
    extractor = WorldbuildingExtractor(output_manager=output_manager)
    extractor.set_llm(create_llm())
    extractor.load_chapters_from_project()
    
    print_info("正在检测小说类型...")
    result = extractor.detect_novel_type()
    
    if "error" not in result:
        print_section("检测结果")
        print_kv("小说类型", result.get("novel_type", "未知"))
        print_kv("世界类型", result.get("world_type", "未知"))
        print()
        print("  特征:")
        for feature in result.get("features", [])[:5]:
            print(f"    • {feature}")
        print()
        print("  分析理由:")
        print_text(result.get("reasoning", "无"), indent=4)
        
        print_success("小说类型检测成功")
    else:
        print_error(f"检测失败: {result.get('error')}")
    
    return result


def test_direct_mode(max_chapters: int = 10):
    """测试 DeepAgent 模式（完整流程）"""
    print_header(f"🚀 测试 DeepAgent 模式 (前{max_chapters}章)")
    
    output_manager = setup_project(max_chapters=max_chapters)
    
    # ========================================================================
    # Step 1: 使用 CharacterAgent 提取角色
    # ========================================================================
    print_section("Step 1: 提取角色 (CharacterAgent DeepAgent)")
    
    char_agent = CharacterAgent(
        output_manager=output_manager,
        verbose=True
    )
    
    print_info(f"使用 DeepAgent 从章节提取角色...")
    start_time = datetime.now()
    
    char_result = char_agent.process()
    
    char_elapsed = (datetime.now() - start_time).total_seconds()
    
    if char_result.get("success"):
        summary = char_agent.get_summary()
        print_kv("角色数量", str(summary.get("total_characters", 0)))
        print_kv("耗时", f"{char_elapsed:.1f} 秒")
        print_success("角色提取完成")
        
        # 显示部分角色
        characters = char_agent.get_characters()
        if characters:
            print()
            print("  主要角色:")
            for char in characters[:5]:
                name = char.name if hasattr(char, 'name') else char.get('name', '未知')
                print(f"    • {name}")
    else:
        print_error(f"角色提取失败: {char_result.get('error')}")
    
    # ========================================================================
    # Step 2: 使用 WorldbuildingAgent 分析世界观
    # ========================================================================
    print_section("Step 2: 世界观分析 (WorldbuildingAgent DeepAgent)")
    
    world_agent = WorldbuildingAgent(
        output_manager=output_manager,
        verbose=True,
        chapters_per_group=5
    )
    
    print_info("使用 DeepAgent 分析世界观...")
    start_time = datetime.now()
    
    world_result = world_agent.process()
    
    world_elapsed = (datetime.now() - start_time).total_seconds()
    
    if world_result.get("success"):
        print_kv("耗时", f"{world_elapsed:.1f} 秒")
        
        # 显示世界观数据
        worldbuilding = world_agent.get_worldbuilding_data()
        if worldbuilding:
            print_section("世界观数据")
            
            # 时代设定
            era = worldbuilding.get("era", {})
            print()
            print("  【时代设定】")
            print_kv("时代类型", era.get("period_type", "未知"), indent=4)
            print_kv("时代名称", era.get("period_name", "未知"), indent=4)
            desc = era.get("time_description", "")
            if desc:
                print_text(str(desc)[:200], indent=4)
            
            # 地理设定
            geography = worldbuilding.get("geography", {})
            print()
            print("  【地理设定】")
            print_kv("世界范围", str(geography.get("world_scope", "未知"))[:80], indent=4)
            regions = geography.get("main_regions", [])
            if regions:
                print("    主要区域:")
                print_list(regions[:5], indent=6)
            
            # 社会体系
            society = worldbuilding.get("society", {})
            print()
            print("  【社会体系】")
            political = society.get("political_structure", "未知")
            print_kv("政治结构", str(political)[:100], indent=4)
            
            # 力量体系
            power = worldbuilding.get("power_system", {})
            print()
            print("  【力量体系】")
            print_kv("体系类型", power.get("system_type", "未知"), indent=4)
            print_kv("体系名称", power.get("system_name", "未知"), indent=4)
            
            # 势力组织
            factions = worldbuilding.get("factions", [])
            print()
            print("  【势力组织】")
            print_kv("势力数量", str(len(factions)), indent=4)
            if factions:
                print("    主要势力:")
                for f in factions[:5]:
                    print(f"      • {f.get('name', '未知')}")
            
            # 视觉指南
            visual = worldbuilding.get("visual_guidelines", {})
            print()
            print("  【视觉指南】")
            print_kv("整体美学", str(visual.get("overall_aesthetic", "未知"))[:80], indent=4)
            print_kv("建筑风格", str(visual.get("architecture_style", "未知"))[:80], indent=4)
        
        print_success("世界观分析完成")
    else:
        print_error(f"世界观分析失败: {world_result.get('error')}")
    
    # 总结
    print_section("总结")
    print_kv("角色提取耗时", f"{char_elapsed:.1f} 秒")
    print_kv("世界观分析耗时", f"{world_elapsed:.1f} 秒")
    print_kv("总耗时", f"{char_elapsed + world_elapsed:.1f} 秒")
    
    return {"char_result": char_result, "world_result": world_result}


def test_full_agent():
    """测试完整 Agent 流程"""
    return test_direct_mode(max_chapters=10)


# ============================================================================
# 主函数
# ============================================================================

def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="测试 WorldbuildingAgent 世界观构建",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""
        示例:
          python scripts/test_datang_worldbuilding.py --test load
          python scripts/test_datang_worldbuilding.py --test detect
          python scripts/test_datang_worldbuilding.py --test direct --chapters 10
          python scripts/test_datang_worldbuilding.py --test full
        """)
    )
    parser.add_argument(
        "--test", 
        choices=["load", "detect", "direct", "full"], 
        default="direct", 
        help="测试类型 (默认: direct)"
    )
    parser.add_argument(
        "--chapters", 
        type=int, 
        default=10, 
        help="处理章节数 (默认: 10)"
    )
    
    args = parser.parse_args()
    
    print()
    print("╔" + "═" * (WIDTH - 2) + "╗")
    print("║" + " WorldbuildingAgent 测试 ".center(WIDTH - 2) + "║")
    print("║" + f" 《大唐第一家丁》 ".center(WIDTH - 2) + "║")
    print("╚" + "═" * (WIDTH - 2) + "╝")
    
    try:
        if args.test == "load":
            test_load_chapters()
        elif args.test == "detect":
            test_detect_novel_type()
        elif args.test == "direct":
            test_direct_mode(args.chapters)
        elif args.test == "full":
            test_full_agent()
    except Exception as e:
        print_error(f"测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    print()
    print("=" * WIDTH)
    print(" 测试完成 ".center(WIDTH))
    print("=" * WIDTH)
    print()


if __name__ == "__main__":
    main()
