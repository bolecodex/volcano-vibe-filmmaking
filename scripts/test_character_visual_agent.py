#!/usr/bin/env python3
"""
🎨 角色视觉生成 Agent 测试脚本

测试 CharacterVisualAgent 对指定项目中所有角色的视觉生成效果
"""

import json
import sys
import time
from pathlib import Path
from datetime import datetime

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.character_visual_agent.generator import (
    CharacterVisualGenerator,
    ConcurrencyConfig,
)
from core.config import create_llm


def load_project_data(project_dir: str):
    """
    加载项目数据，适配不同目录结构
    """
    project_path = Path(project_dir)
    
    # 尝试加载角色数据
    characters_data = []
    
    # 尝试多种路径
    possible_char_paths = [
        project_path / "phase1_analysis" / "characters.json",
        project_path / "phase1_analysis" / "characters" / "characters.json",
    ]
    
    for char_path in possible_char_paths:
        if char_path.exists():
            print(f"📂 找到角色数据: {char_path}")
            with open(char_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                
                # 处理不同格式
                if "main_characters" in data:
                    characters_data.extend(data.get("main_characters", []))
                    characters_data.extend(data.get("supporting_characters", []))
                    characters_data.extend(data.get("minor_characters", []))
                elif "characters" in data:
                    if isinstance(data["characters"], dict):
                        characters_data = list(data["characters"].values())
                    else:
                        characters_data = data["characters"]
                elif isinstance(data, list):
                    characters_data = data
            break
    
    if not characters_data:
        print("❌ 未找到角色数据")
        return None, None
    
    # 尝试加载风格锚点
    style_anchor_data = {}
    possible_style_paths = [
        project_path / "phase1_analysis" / "style_anchor.json",
        project_path / "phase1_analysis" / "style_anchor" / "style_anchor.json",
    ]
    
    for style_path in possible_style_paths:
        if style_path.exists():
            print(f"🎨 找到风格锚点: {style_path}")
            with open(style_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                style_anchor_data = data.get("style_anchor", data)
            break
    
    if not style_anchor_data:
        print("⚠️ 未找到风格锚点，使用默认风格")
        style_anchor_data = {
            "anchor_line": "anime style, high quality",
            "dimensions": {
                "main_style": "动漫风格",
                "art_mother": "日式动画",
            }
        }
    
    return characters_data, style_anchor_data


def filter_characters(characters: list, types: list = None) -> list:
    """
    筛选目标角色
    """
    if types is None:
        types = ["protagonist", "deuteragonist", "antagonist", "supporting"]
    
    return [
        char for char in characters
        if char.get("type") in types
    ]


def generate_report(results: list, output_dir: Path, elapsed_time: float, style_context: dict) -> str:
    """
    生成测试报告
    """
    report_lines = [
        "# 🎨 角色视觉生成测试报告",
        "",
        f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"**总耗时**: {elapsed_time:.2f} 秒",
        "",
        "---",
        "",
        "## 📊 统计概览",
        "",
    ]
    
    total = len(results)
    success = sum(1 for r in results if r.status == "success")
    failed = total - success
    
    report_lines.extend([
        f"| 指标 | 数值 |",
        f"|------|------|",
        f"| 总角色数 | {total} |",
        f"| 成功 ✅ | {success} |",
        f"| 失败 ❌ | {failed} |",
        f"| 成功率 | {success/total*100:.1f}% |" if total > 0 else "| 成功率 | N/A |",
        "",
    ])
    
    # 风格信息
    report_lines.extend([
        "## 🎨 风格配置",
        "",
        f"- **画风**: {style_context.get('art_style', 'N/A')}",
        f"- **时代**: {style_context.get('era', 'N/A')}",
        f"- **色调**: {style_context.get('color_tone', 'N/A')}",
        "",
    ])
    
    # 详细结果
    report_lines.extend([
        "---",
        "",
        "## 📋 详细结果",
        "",
    ])
    
    for result in results:
        status_icon = "✅" if result.status == "success" else "❌"
        report_lines.append(f"### {status_icon} {result.character_name}")
        report_lines.append("")
        
        # 角色类型
        char_type = getattr(result, 'character_type', 'unknown')
        report_lines.append(f"**类型**: {char_type}")
        report_lines.append("")
        
        # 提示词
        if result.prompts:
            report_lines.append("**提示词** (Portrait):")
            report_lines.append("")
            portrait_prompt = result.prompts.get("portrait_en", "")
            if len(portrait_prompt) > 200:
                portrait_prompt = portrait_prompt[:200] + "..."
            report_lines.append(f"```")
            report_lines.append(portrait_prompt)
            report_lines.append(f"```")
            report_lines.append("")
        
        # 图像结果
        if result.images:
            report_lines.append("**生成图像**:")
            report_lines.append("")
            
            for img_type, img_result in result.images.items():
                if img_result.success:
                    if img_result.files:
                        for file_path in img_result.files:
                            rel_path = Path(file_path).name
                            report_lines.append(f"- **{img_type}**: `{rel_path}` ✅")
                    if img_result.urls:
                        for url in img_result.urls:
                            report_lines.append(f"  - URL: {url[:80]}...")
                else:
                    report_lines.append(f"- **{img_type}**: ❌ {img_result.error}")
            report_lines.append("")
        
        # 错误信息
        if result.error:
            report_lines.append(f"**错误**: {result.error}")
            report_lines.append("")
        
        report_lines.append("---")
        report_lines.append("")
    
    # 写入报告
    report_content = "\n".join(report_lines)
    report_path = output_dir / "test_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)
    
    print(f"\n📄 报告已生成: {report_path}")
    
    return report_content


def main():
    """主函数"""
    # 项目目录
    project_dir = "/Users/m007/st_draft/规则怪谈之_1228_61"
    
    print("=" * 70)
    print("🎨 角色视觉生成 Agent 测试")
    print("=" * 70)
    print(f"\n📂 项目目录: {project_dir}")
    
    # 加载数据
    print("\n" + "=" * 70)
    print("📂 Step 1: 加载项目数据")
    print("=" * 70)
    
    characters_data, style_anchor_data = load_project_data(project_dir)
    
    if not characters_data:
        print("❌ 无法加载角色数据，测试终止")
        return
    
    print(f"   找到 {len(characters_data)} 个角色")
    
    # 筛选目标角色
    target_characters = filter_characters(
        characters_data, 
        types=["protagonist", "deuteragonist", "antagonist", "supporting"]
    )
    print(f"   目标角色 (主要+支持): {len(target_characters)} 个")
    
    # 显示角色列表
    print("\n📋 目标角色列表:")
    for i, char in enumerate(target_characters, 1):
        char_type = char.get("type", "unknown")
        print(f"   {i}. {char.get('name')} [{char_type}]")
    
    # 创建输出目录
    output_dir = Path(project_dir) / "phase3_visual" / "character_visuals"
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n📁 输出目录: {output_dir}")
    
    # 创建生成器
    print("\n" + "=" * 70)
    print("🔧 Step 2: 初始化生成器")
    print("=" * 70)
    
    llm = create_llm()
    print("   ✅ LLM 初始化成功")
    
    generator = CharacterVisualGenerator(
        llm=llm,
        output_dir=str(output_dir),
        concurrency_config=ConcurrencyConfig(max_concurrency=5),
        verbose=True,
    )
    print("   ✅ 生成器初始化成功")
    
    # 融合风格
    print("\n" + "=" * 70)
    print("🎨 Step 3: 融合风格信息")
    print("=" * 70)
    
    style_context = generator.merge_style(style_anchor=style_anchor_data)
    print(f"   画风: {style_context.get('art_style', 'N/A')}")
    print(f"   时代: {style_context.get('era', 'N/A')}")
    print(f"   色调: {style_context.get('color_tone', 'N/A')}")
    
    # 询问是否只生成提示词
    print("\n" + "=" * 70)
    print("❓ 测试模式选择")
    print("=" * 70)
    print("   1. 只生成提示词 (快速测试)")
    print("   2. 生成提示词 + 图像 (完整测试)")
    
    # 自动选择完整测试
    generate_images = True
    print("   → 选择完整测试模式")
    
    # 开始处理
    print("\n" + "=" * 70)
    print("🚀 Step 4: 开始处理角色")
    print("=" * 70)
    
    start_time = time.time()
    
    # 为每个角色添加输出类型
    for char in target_characters:
        char["output_types"] = ["portrait", "full_body"]
    
    # 并发处理
    results = generator.process_characters_sync(
        characters=target_characters,
        style_context=style_context,
        max_concurrency=5,
        generate_images=generate_images,
    )
    
    elapsed_time = time.time() - start_time
    
    # 统计结果
    print("\n" + "=" * 70)
    print("📊 Step 5: 处理结果统计")
    print("=" * 70)
    
    success_count = sum(1 for r in results if r.status == "success")
    failed_count = len(results) - success_count
    
    print(f"   总角色数: {len(results)}")
    print(f"   成功: {success_count} ✅")
    print(f"   失败: {failed_count} ❌")
    print(f"   耗时: {elapsed_time:.2f} 秒")
    
    # 保存结果
    print("\n" + "=" * 70)
    print("💾 Step 6: 保存结果")
    print("=" * 70)
    
    save_info = generator.save_results()
    print(f"   JSON: {save_info.get('output_file')}")
    print(f"   README: {save_info.get('readme_file')}")
    
    # 生成测试报告
    print("\n" + "=" * 70)
    print("📄 Step 7: 生成测试报告")
    print("=" * 70)
    
    report = generate_report(results, output_dir, elapsed_time, style_context)
    
    # 显示简要结果
    print("\n" + "=" * 70)
    print("✅ 测试完成!")
    print("=" * 70)
    
    print("\n📋 角色处理状态:")
    for result in results:
        status_icon = "✅" if result.status == "success" else "❌"
        images_info = ""
        if result.images:
            img_count = sum(1 for img in result.images.values() if img.success)
            images_info = f" ({img_count} 张图像)"
        print(f"   {status_icon} {result.character_name}{images_info}")
    
    print(f"\n📁 输出目录: {output_dir}")
    print(f"📄 测试报告: {output_dir / 'test_report.md'}")


if __name__ == "__main__":
    main()

