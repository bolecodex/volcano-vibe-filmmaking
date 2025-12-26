#!/usr/bin/env python3
"""
测试 SummaryAgent - 《大唐第一家丁》

测试章节概要生成功能

使用方法:
    python scripts/test_datang_summary.py --test [load|single|concurrent|overall|full]
    
示例:
    python scripts/test_datang_summary.py --test single
    python scripts/test_datang_summary.py --test concurrent --chapters 10 --concurrency 5
    python scripts/test_datang_summary.py --test full
"""

import sys
import json
import textwrap
from pathlib import Path
from datetime import datetime

# 添加项目根目录到 path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.summary_agent import SummaryAgent
from agents.summary_agent.summarizer import Summarizer
from agents.summary_agent.models import SummaryState
from agents.llm_config import create_llm, get_llm_config, use_model
from schemas import OutputManager


# ============================================================================
# 配置
# ============================================================================

CHAPTERS_DIR = "/Users/x013/Desktop/project/novel_split/tests/output/《大唐第一家丁》作者：君如意/phase1_analysis/chapters"
PROJECT_DIR = "/Users/x013/Desktop/project/novel_split/tests/output/《大唐第一家丁》作者：君如意"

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
    wrapped = textwrap.fill(text, width=max_width)
    for line in wrapped.split("\n"):
        print(f"{prefix}{line}")


def print_list(items: list, indent: int = 2, max_items: int = 5):
    """打印列表"""
    prefix = " " * indent
    for i, item in enumerate(items[:max_items]):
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


def get_real_llm():
    """获取真正的 LLM 实例"""
    config = get_llm_config()
    
    if config.provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=config.get_model_name(),
            temperature=config.temperature,
            max_tokens=config.max_tokens or 4096,
        )
    
    if config.provider == "openai":
        from langchain_openai import ChatOpenAI
        params = {
            "model": config.get_model_name(),
            "temperature": config.temperature,
        }
        if config.api_key:
            params["api_key"] = config.api_key
        if config.base_url:
            params["base_url"] = config.base_url
        if config.max_tokens:
            params["max_tokens"] = config.max_tokens
        return ChatOpenAI(**params)
    
    return create_llm()


# ============================================================================
# 测试函数
# ============================================================================

def test_load_chapters():
    """测试加载章节"""
    print_header("📂 测试加载章节")
    
    summarizer = Summarizer(output_manager=OutputManager(PROJECT_DIR))
    result = summarizer.load_chapters_dir(CHAPTERS_DIR)
    
    print_section("加载结果")
    print_kv("章节目录", result['chapters_dir'])
    print_kv("章节数量", str(result['chapter_count']))
    
    # 读取前3章预览
    print_section("章节预览 (前3章)")
    chapters = summarizer.read_all_chapters()[:3]
    for idx, content in chapters:
        print()
        print(f"  【第{idx+1}章】")
        preview = content[:150].replace("\n", " ").strip()
        print_text(preview + "...", indent=4)
    
    print_success(f"成功加载 {result['chapter_count']} 个章节")
    return summarizer


def test_single_chapter_summary():
    """测试单章节概要生成"""
    print_header("📝 测试单章节概要生成")
    
    summarizer = Summarizer(output_manager=OutputManager(PROJECT_DIR))
    summarizer.set_llm(get_real_llm())
    summarizer.load_chapters_dir(CHAPTERS_DIR)
    
    print_info("正在生成第1章概要...")
    result = summarizer.summarize_chapter(0)
    
    if result.get("success"):
        summary = result["summary"]
        
        print_section("概要结果")
        print_kv("标题", summary['title'])
        print()
        print("  概要:")
        print_text(summary['summary'], indent=4)
        print()
        print("  关键事件:")
        print_list(summary['key_events'], indent=4)
        print()
        print("  出场角色:")
        print_list(summary['characters_involved'], indent=4)
        print()
        print_kv("场景", summary['location'])
        print_kv("时间", summary['time_period'])
        print_kv("氛围", summary['mood'])
        
        print_success("单章节概要生成成功")
    else:
        print_error(f"生成失败: {result.get('error')}")
    
    return result


def test_concurrent_summary(max_chapters: int = 5, max_concurrency: int = 5):
    """测试并发概要生成"""
    print_header(f"🚀 测试并发概要生成")
    
    print_section("配置")
    print_kv("处理章节数", str(max_chapters))
    print_kv("并发数", str(max_concurrency))
    
    summarizer = Summarizer(output_manager=OutputManager(PROJECT_DIR))
    summarizer.set_llm(get_real_llm())
    summarizer.load_chapters_dir(CHAPTERS_DIR)
    
    # 只处理前几章
    all_chapters = summarizer.read_all_chapters()
    chapters_to_process = all_chapters[:max_chapters]
    
    original_read = summarizer.read_all_chapters
    summarizer.read_all_chapters = lambda: chapters_to_process
    
    print_info(f"开始并发处理 {len(chapters_to_process)} 章...")
    start_time = datetime.now()
    
    result = summarizer.summarize_all_chapters_concurrent(
        max_concurrency=max_concurrency,
        max_retries=2
    )
    
    elapsed = (datetime.now() - start_time).total_seconds()
    summarizer.read_all_chapters = original_read
    
    print_section("处理结果")
    print_kv("总章节", str(result.get('total_chapters', 0)))
    print_kv("成功", str(result.get('processed', 0)))
    print_kv("重试成功", str(result.get('retried', 0)))
    print_kv("失败", str(result.get('failed', 0)))
    print_kv("耗时", f"{elapsed:.1f} 秒")
    print_kv("平均", f"{elapsed/max_chapters:.1f} 秒/章")
    
    if result.get("failed_chapters"):
        print()
        print("  失败章节:", result['failed_chapters'])
    
    # 显示生成的概要
    print_section("生成的概要")
    for idx in sorted(summarizer.state.chapter_summaries.keys()):
        summary = summarizer.state.chapter_summaries[idx]
        print()
        print(f"  【第{idx+1}章】{summary.title}")
        preview = summary.summary[:80].replace("\n", " ")
        print(f"      {preview}...")
    
    print_success(f"并发处理完成，成功 {result.get('processed', 0)}/{result.get('total_chapters', 0)}")
    return summarizer


def test_overall_summary():
    """测试总概要生成"""
    print_header("📖 测试总概要生成")
    
    summarizer = Summarizer(output_manager=OutputManager(PROJECT_DIR))
    summarizer.set_llm(get_real_llm())
    summarizer.load_chapters_dir(CHAPTERS_DIR)
    
    # 只处理前10章
    all_chapters = summarizer.read_all_chapters()
    chapters_to_process = all_chapters[:10]
    
    original_read = summarizer.read_all_chapters
    summarizer.read_all_chapters = lambda: chapters_to_process
    
    print_section("Step 1: 生成章节概要")
    print_info(f"并发生成 {len(chapters_to_process)} 章概要...")
    summarizer.summarize_all_chapters_concurrent(max_concurrency=5)
    print_success(f"章节概要生成完成")
    
    summarizer.read_all_chapters = original_read
    
    print_section("Step 2: 生成总概要")
    print_info("正在生成全书总概要...")
    result = summarizer.generate_overall_summary()
    
    if result.get("success"):
        overall = result["overall_summary"]
        
        print_section("总概要结果")
        print_kv("标题", overall['title'])
        print_kv("类型", overall['genre'])
        print()
        print("  概要:")
        print_text(overall['summary'], indent=4)
        print()
        print("  主线剧情:")
        print_text(overall['main_plot'], indent=4)
        print()
        print("  转折点:")
        print_list(overall['turning_points'], indent=4)
        print()
        print("  高潮:")
        print_text(overall['climax'], indent=4)
        print()
        print("  结局:")
        print_text(overall['ending'], indent=4)
        print()
        print("  主题:")
        print_list(overall['themes'], indent=4)
        
        print_success("总概要生成成功")
    else:
        print_error(f"生成失败: {result.get('error')}")
    
    return summarizer


def test_full_agent():
    """测试完整 Agent 流程"""
    print_header("🤖 测试完整 SummaryAgent 流程")
    
    output_manager = OutputManager(PROJECT_DIR)
    agent = SummaryAgent(output_manager=output_manager, verbose=False)
    
    # 加载章节
    agent.summarizer.load_chapters_dir(CHAPTERS_DIR)
    
    all_chapters = agent.summarizer.read_all_chapters()
    chapters_to_process = all_chapters[:10]
    
    original_read = agent.summarizer.read_all_chapters
    agent.summarizer.read_all_chapters = lambda: chapters_to_process
    
    print_section("配置")
    print_kv("处理章节数", str(len(chapters_to_process)))
    print_kv("总章节数", str(len(all_chapters)))
    
    # Step 1: 并发生成概要
    print_section("Step 1: 并发生成章节概要")
    print_info("处理中...")
    start_time = datetime.now()
    summary_result = agent.summarizer.summarize_all_chapters_concurrent(max_concurrency=5)
    elapsed1 = (datetime.now() - start_time).total_seconds()
    print_kv("成功", f"{summary_result.get('processed', 0)}/{summary_result.get('total_chapters', 0)}")
    print_kv("耗时", f"{elapsed1:.1f} 秒")
    
    # Step 2: 生成总概要
    print_section("Step 2: 生成总概要")
    print_info("处理中...")
    start_time = datetime.now()
    overall_result = agent.summarizer.generate_overall_summary()
    elapsed2 = (datetime.now() - start_time).total_seconds()
    if overall_result.get("success"):
        print_success("总概要生成成功")
        print_kv("耗时", f"{elapsed2:.1f} 秒")
    else:
        print_error(f"失败: {overall_result.get('error')}")
    
    # Step 3: 保存结果
    print_section("Step 3: 保存结果")
    save_result = agent.summarizer.save_results()
    print_kv("输出文件", save_result['output_file'])
    print_success("结果已保存")
    
    agent.summarizer.read_all_chapters = original_read
    
    # 统计信息
    print_section("统计信息")
    stats = agent.get_stats()
    print_kv("总章节数", str(stats['total_chapters']))
    print_kv("已处理", str(stats['processed_chapters']))
    print_kv("总字数", f"{stats['total_words']:,}")
    print_kv("总概要", "已生成" if stats['has_overall_summary'] else "未生成")
    print_kv("总耗时", f"{elapsed1 + elapsed2:.1f} 秒")
    
    # 显示总概要预览
    if agent.get_overall_summary():
        print_section("总概要预览")
        overall = agent.get_overall_summary()
        print_kv("标题", overall.title)
        print_kv("类型", overall.genre)
        print()
        print("  概要:")
        print_text(overall.summary[:300] + "...", indent=4)
    
    print_success("完整流程测试完成")
    return agent


# ============================================================================
# 主函数
# ============================================================================

def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="测试 SummaryAgent 章节概要生成",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""
        示例:
          python scripts/test_datang_summary.py --test load
          python scripts/test_datang_summary.py --test single
          python scripts/test_datang_summary.py --test concurrent --chapters 10
          python scripts/test_datang_summary.py --test overall
          python scripts/test_datang_summary.py --test full
        """)
    )
    parser.add_argument(
        "--test", 
        choices=["load", "single", "concurrent", "overall", "full"], 
        default="full", 
        help="测试类型 (默认: full)"
    )
    parser.add_argument(
        "--chapters", 
        type=int, 
        default=5, 
        help="处理章节数 (默认: 5)"
    )
    parser.add_argument(
        "--concurrency", 
        type=int, 
        default=5, 
        help="并发数 (默认: 5)"
    )
    
    args = parser.parse_args()
    
    print()
    print("╔" + "═" * (WIDTH - 2) + "╗")
    print("║" + " SummaryAgent 测试 ".center(WIDTH - 2) + "║")
    print("║" + f" 《大唐第一家丁》 ".center(WIDTH - 2) + "║")
    print("╚" + "═" * (WIDTH - 2) + "╝")
    
    try:
        if args.test == "load":
            test_load_chapters()
        elif args.test == "single":
            test_single_chapter_summary()
        elif args.test == "concurrent":
            test_concurrent_summary(args.chapters, args.concurrency)
        elif args.test == "overall":
            test_overall_summary()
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
