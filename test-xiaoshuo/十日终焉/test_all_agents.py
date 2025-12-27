#!/usr/bin/env python
"""
十日终焉 - 全 Agent 测试脚本

测试所有 Agent 并将结果保存到以时间命名的文件夹中
最后生成 Markdown 格式的分析报告
"""

import os
import sys
import json
import time
import shutil
from pathlib import Path
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
load_dotenv()

from schemas import OutputManager, ArtifactType
from agents.llm_config import LLMConfig

# ============================================================================
# 配置
# ============================================================================

# 基础目录
BASE_DIR = Path(__file__).parent  # test-xiaoshuo/十日终焉/
NOVEL_FILE = BASE_DIR.parent / "十日终焉.txt"  # 小说文件
PROJECT_NAME = "十日终焉"

# 时间戳（用于报告）
TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")

# 工作目录使用 BASE_DIR（包含已有的 phase1_analysis/chapters）
WORK_DIR = BASE_DIR

# 报告目录（以时间命名，避免覆盖）
REPORTS_DIR = WORK_DIR / f"reports_{TIMESTAMP}"
REPORTS_DIR.mkdir(exist_ok=True)

# LLM 配置
llm_config = LLMConfig(
    provider="custom",
    model=os.getenv("OPENROUTER_MODEL", "deepseek/deepseek-chat"),
    base_url=os.getenv("LLM_API_URL", "https://openrouter.ai/api/v1"),
    api_key=os.getenv("LLM_API_KEY"),
    temperature=0.7
)

# 测试结果收集
test_results = {
    "project_name": PROJECT_NAME,
    "test_time": TIMESTAMP,
    "work_dir": str(WORK_DIR),
    "agents": {}
}

# ============================================================================
# 工具函数
# ============================================================================

def log_section(title: str):
    print("\n" + "=" * 60)
    print(f"📖 {title}")
    print("=" * 60)

def log_step(step: str):
    print(f"\n🔹 {step}")

def log_success(msg: str):
    print(f"✅ {msg}")

def log_error(msg: str):
    print(f"❌ {msg}")

def save_result(agent_name: str, result: dict, duration: float):
    test_results["agents"][agent_name] = {
        "success": result.get("success", False),
        "duration_seconds": round(duration, 2),
        "summary": result.get("summary", {}),
        "error": result.get("error", None),
    }

def load_json(filepath):
    if filepath.exists():
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return None


# ============================================================================
# Agent 测试函数
# ============================================================================

def test_splitter_agent():
    """测试 ChapterSplitterAgent - 章节分割"""
    from agents.splitter_agent import ChapterSplitterAgent
    
    log_step("Step 1: ChapterSplitterAgent - 章节分割")
    print(f"   输入文件: {NOVEL_FILE}")
    
    start_time = time.time()
    try:
        agent = ChapterSplitterAgent(work_dir=str(WORK_DIR), llm_config=llm_config)
        result = agent.process_quick(
            novel_file=str(NOVEL_FILE),
            project_name=PROJECT_NAME
        )
        duration = time.time() - start_time
        
        if result.get("success"):
            log_success(f"章节分割完成! 耗时: {duration:.2f}s")
            output = result.get("output", {})
            print(f"   章节数: {output.get('chapter_count', 'N/A')}")
        else:
            log_error(f"章节分割失败: {result.get('error', '未知错误')}")
        
        save_result("novel_agent", result, duration)
        return result.get("success", False)
    except Exception as e:
        duration = time.time() - start_time
        log_error(f"章节分割异常: {str(e)}")
        save_result("novel_agent", {"success": False, "error": str(e)}, duration)
        return False


def test_character_agent():
    """测试 CharacterAgent - 人物提取"""
    from agents.character_agent import CharacterAgent
    
    log_step("Step 2: CharacterAgent - 人物提取")
    
    start_time = time.time()
    try:
        agent = CharacterAgent(work_dir=str(WORK_DIR), llm_config=llm_config)
        result = agent.process()
        duration = time.time() - start_time
        
        if result.get("success"):
            log_success(f"人物提取完成! 耗时: {duration:.2f}s")
            summary = agent.get_summary()
            print(f"   总角色数: {summary.get('total_characters', 0)}")
            print(f"   总关系数: {summary.get('total_relationships', 0)}")
            result["summary"] = summary
        else:
            log_error(f"人物提取失败: {result.get('error', '未知错误')}")
        
        save_result("character_agent", result, duration)
        return result.get("success", False)
    except Exception as e:
        duration = time.time() - start_time
        log_error(f"人物提取异常: {str(e)}")
        save_result("character_agent", {"success": False, "error": str(e)}, duration)
        return False


def test_summary_agent():
    """测试 SummaryAgent - 章节概要"""
    from agents.summary_agent import SummaryAgent
    
    log_step("Step 3: SummaryAgent - 章节概要")
    
    start_time = time.time()
    try:
        agent = SummaryAgent(work_dir=str(WORK_DIR), llm_config=llm_config)
        result = agent.run_direct()
        duration = time.time() - start_time
        
        if result.get("success"):
            log_success(f"章节概要完成! 耗时: {duration:.2f}s")
        else:
            log_error(f"章节概要失败: {result.get('error', '未知错误')}")
        
        save_result("summary_agent", result, duration)
        return result.get("success", False)
    except Exception as e:
        duration = time.time() - start_time
        log_error(f"章节概要异常: {str(e)}")
        save_result("summary_agent", {"success": False, "error": str(e)}, duration)
        return False


def test_narrative_agent():
    """测试 NarrativeAgent - 叙事结构分析"""
    from agents.narrative_agent import NarrativeAgent
    
    log_step("Step 4: NarrativeAgent - 叙事结构分析")
    
    start_time = time.time()
    try:
        agent = NarrativeAgent(work_dir=str(WORK_DIR), llm_config=llm_config)
        result = agent.process_direct()
        duration = time.time() - start_time
        
        if result.get("success"):
            log_success(f"叙事分析完成! 耗时: {duration:.2f}s")
        else:
            log_error(f"叙事分析失败: {result.get('error', '未知错误')}")
        
        save_result("narrative_agent", result, duration)
        return result.get("success", False)
    except Exception as e:
        duration = time.time() - start_time
        log_error(f"叙事分析异常: {str(e)}")
        save_result("narrative_agent", {"success": False, "error": str(e)}, duration)
        return False


def test_worldbuilding_agent():
    """测试 WorldbuildingAgent - 世界观构建"""
    from agents.worldbuilding_agent import WorldbuildingAgent
    
    log_step("Step 5: WorldbuildingAgent - 世界观构建")
    
    start_time = time.time()
    try:
        agent = WorldbuildingAgent(work_dir=str(WORK_DIR), llm_config=llm_config)
        result = agent.process_direct()
        duration = time.time() - start_time
        
        if result.get("success"):
            log_success(f"世界观构建完成! 耗时: {duration:.2f}s")
        else:
            log_error(f"世界观构建失败: {result.get('error', '未知错误')}")
        
        save_result("worldbuilding_agent", result, duration)
        return result.get("success", False)
    except Exception as e:
        duration = time.time() - start_time
        log_error(f"世界观构建异常: {str(e)}")
        save_result("worldbuilding_agent", {"success": False, "error": str(e)}, duration)
        return False


def test_style_anchor_agent():
    """测试 StyleAnchorAgent - 风格提取"""
    from agents.style_anchor_agent import StyleAnchorAgent
    
    log_step("Step 6: StyleAnchorAgent - 风格提取")
    
    start_time = time.time()
    try:
        agent = StyleAnchorAgent(work_dir=str(WORK_DIR), llm_config=llm_config)
        result = agent.process_quick()
        duration = time.time() - start_time
        
        if result.get("success"):
            log_success(f"风格提取完成! 耗时: {duration:.2f}s")
        else:
            log_error(f"风格提取失败: {result.get('error', '未知错误')}")
        
        save_result("style_anchor_agent", result, duration)
        return result.get("success", False)
    except Exception as e:
        duration = time.time() - start_time
        log_error(f"风格提取异常: {str(e)}")
        save_result("style_anchor_agent", {"success": False, "error": str(e)}, duration)
        return False


def test_screenplay_agent():
    """测试 ScreenplayAgent - 剧本编剧"""
    from agents.screenplay_agent import ScreenplayAgent
    
    log_step("Step 7: ScreenplayAgent - 剧本编剧")
    
    start_time = time.time()
    try:
        agent = ScreenplayAgent(work_dir=str(WORK_DIR), llm_config=llm_config)
        result = agent.process()
        duration = time.time() - start_time
        
        if result.get("success"):
            log_success(f"剧本编剧完成! 耗时: {duration:.2f}s")
        else:
            log_error(f"剧本编剧失败: {result.get('error', '未知错误')}")
        
        save_result("screenplay_agent", result, duration)
        return result.get("success", False)
    except Exception as e:
        duration = time.time() - start_time
        log_error(f"剧本编剧异常: {str(e)}")
        save_result("screenplay_agent", {"success": False, "error": str(e)}, duration)
        return False


def test_voice_agent():
    """测试 VoiceAgent - 配音设计"""
    from agents.voice_agent import VoiceAgent
    
    log_step("Step 8: VoiceAgent - 配音设计")
    
    start_time = time.time()
    try:
        agent = VoiceAgent(work_dir=str(WORK_DIR), llm_config=llm_config)
        
        result_a = agent.process_scene_a()
        if result_a.get("success"):
            log_success("配音角色档案生成完成!")
        
        result_b = agent.process_scene_b()
        duration = time.time() - start_time
        
        if result_b.get("success"):
            log_success(f"配音台词描述词完成! 总耗时: {duration:.2f}s")
        
        combined_result = {
            "success": result_a.get("success", False) and result_b.get("success", False),
        }
        save_result("voice_agent", combined_result, duration)
        return combined_result["success"]
    except Exception as e:
        duration = time.time() - start_time
        log_error(f"配音设计异常: {str(e)}")
        save_result("voice_agent", {"success": False, "error": str(e)}, duration)
        return False


# ============================================================================
# Markdown 报告生成
# ============================================================================

def generate_markdown_reports():
    """生成所有 Markdown 报告"""
    log_step("生成 Markdown 分析报告")
    
    generate_index_report()
    generate_summary_report()
    generate_narrative_report()
    generate_worldbuilding_report()
    generate_screenplay_report()
    generate_style_report()
    
    log_success(f"所有报告已生成到: {REPORTS_DIR}")


def generate_index_report():
    """生成汇总索引"""
    report_path = REPORTS_DIR / "README.md"
    
    # 统计
    total = len(test_results["agents"])
    success = sum(1 for r in test_results["agents"].values() if r["success"])
    total_time = sum(r["duration_seconds"] for r in test_results["agents"].values())
    
    content = f"""# 十日终焉 - 分析报告汇总

## 测试信息

- **项目名称**: {PROJECT_NAME}
- **测试时间**: {TIMESTAMP}
- **工作目录**: {WORK_DIR.name}
- **成功率**: {success}/{total} ({success/total*100:.0f}%)
- **总耗时**: {total_time:.2f} 秒

## Agent 测试结果

| Agent | 状态 | 耗时(秒) |
|-------|------|----------|
"""
    
    for agent_name, result in test_results["agents"].items():
        status = "✅" if result["success"] else "❌"
        content += f"| {agent_name} | {status} | {result['duration_seconds']} |\n"
    
    content += """
## 报告列表

1. [章节概要报告](01_章节概要报告.md)
2. [叙事结构报告](02_叙事结构报告.md)
3. [世界观报告](03_世界观报告.md)
4. [剧本报告](04_剧本报告.md)
5. [风格报告](05_风格报告.md)

## 原始数据

- `phase1_analysis/` - 分析阶段数据
- `phase2_screenplay/` - 剧本阶段数据
"""
    
    report_path.write_text(content, encoding="utf-8")
    print(f"   生成: {report_path.name}")


def generate_summary_report():
    """生成章节概要报告"""
    report_path = REPORTS_DIR / "01_章节概要报告.md"
    data = load_json(WORK_DIR / "phase1_analysis" / "summaries.json")
    
    content = "# 十日终焉 - 章节概要报告\n\n"
    
    if data:
        overall = data.get("overall_summary", {})
        if overall:
            content += f"""## 全书概要

- **标题**: {overall.get('title', '未知')}
- **类型**: {overall.get('genre', '未知')}
- **总章节数**: {overall.get('total_chapters', 0)}
- **总字数**: {overall.get('total_words', 0)}

### 故事简介

{overall.get('summary', '暂无')}

### 主线剧情

{overall.get('main_plot', '暂无')}

### 高潮

{overall.get('climax', '暂无')}

### 主题

"""
            for theme in overall.get('themes', []):
                content += f"- {theme}\n"
        
        # 章节概要
        chapters = data.get("chapter_summaries", {})
        if chapters:
            content += "\n## 各章节概要\n\n"
            for idx in sorted(chapters.keys(), key=int):
                ch = chapters[idx]
                content += f"""### {ch.get('title', f'第{idx}章')}

**字数**: {ch.get('word_count', 0)} | **氛围**: {ch.get('mood', '未知')}

{ch.get('summary', '暂无')[:500]}...

**关键事件**: {', '.join(ch.get('key_events', [])[:3])}

---

"""
    else:
        content += "*章节概要数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"   生成: {report_path.name}")


def generate_narrative_report():
    """生成叙事结构报告"""
    report_path = REPORTS_DIR / "02_叙事结构报告.md"
    data = load_json(WORK_DIR / "phase1_analysis" / "narrative.json")
    
    content = "# 十日终焉 - 叙事结构报告\n\n"
    
    if data:
        content += f"""## 基本信息

- **总章节数**: {data.get('chapter_count', 0)}
- **分组数**: {data.get('num_groups', 0)}

"""
        # 分组分析
        for group in data.get("group_analyses", []):
            content += f"""## 第{group.get('group_id', 0) + 1}组分析

### 组概要

{group.get('group_summary', '暂无')[:800]}...

### 故事线

"""
            for sl in group.get('storyline_segments', []):
                content += f"- **{sl.get('name', '')}** ({sl.get('type', '')}): {sl.get('development', '')[:200]}...\n"
            
            content += "\n### 关键情节点\n\n"
            for pp in group.get('key_plot_points', []):
                content += f"- **{pp.get('type', '')}** (第{pp.get('chapter', '')}章): {pp.get('description', '')[:100]}...\n"
            
            content += "\n---\n\n"
        
        # 章节分析
        content += "## 章节紧张度\n\n| 章节 | 紧张度 | 悬念 | 情感 |\n|------|--------|------|------|\n"
        for ch in data.get("chapter_analyses", [])[:20]:
            cliff = "✅" if ch.get('cliffhanger') else "❌"
            content += f"| {ch.get('chapter_id')} | {ch.get('tension_level', 0)}/10 | {cliff} | {ch.get('emotional_tone', '')} |\n"
    else:
        content += "*叙事结构数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"   生成: {report_path.name}")


def generate_worldbuilding_report():
    """生成世界观报告"""
    report_path = REPORTS_DIR / "03_世界观报告.md"
    data = load_json(WORK_DIR / "phase1_analysis" / "worldbuilding.json")
    
    content = "# 十日终焉 - 世界观报告\n\n"
    
    if data:
        content += f"""## 基本信息

- **小说类型**: {data.get('detected_novel_type', '未知')}
- **章节数**: {data.get('chapter_count', 0)}

"""
        # 世界观合成
        synthesis = data.get("worldbuilding_synthesis", {})
        if synthesis:
            # 时代背景
            era = synthesis.get("era", {})
            if era:
                content += f"""## 时代背景

- **时代**: {era.get('time_period', '未知')}
- **科技水平**: {era.get('technology_level', '未知')}
- **历史背景**: {era.get('historical_context', '未知')}

"""
            
            # 地理环境
            geo = synthesis.get("geography", {})
            if geo:
                content += "## 地理环境\n\n"
                for loc in geo.get("key_locations", [])[:5]:
                    content += f"### {loc.get('name', '未知')}\n\n{loc.get('description', '')}...\n\n"
            
            # 社会体系
            society = synthesis.get("society", {})
            if society:
                content += f"""## 社会体系

- **政治体系**: {society.get('political_system', '未知')}
- **社会阶层**: {society.get('social_hierarchy', '未知')}

"""
            
            # 力量体系
            power = synthesis.get("power_system", {})
            if power:
                content += f"""## 力量体系

- **类型**: {power.get('system_type', '未知')}
- **来源**: {power.get('power_source', '未知')}

### 等级划分

"""
                for level in power.get("levels", [])[:5]:
                    content += f"- **{level.get('name', '')}**: {level.get('description', '')}\n"
            
            # 势力组织
            factions = synthesis.get("factions", [])
            if factions:
                content += "\n## 势力组织\n\n"
                for f in factions[:5]:
                    content += f"### {f.get('name', '未知')}\n\n{f.get('description', '')}...\n\n"
        
        # 章节线索
        clues = data.get("chapter_clues", [])
        if clues:
            content += "## 章节线索摘要\n\n"
            for clue in clues[:5]:
                content += f"### 第{clue.get('chapter_id', '')}章\n\n"
                for loc in clue.get("locations_mentioned", [])[:2]:
                    content += f"- **地点**: {loc.get('name', '')} - {loc.get('description', '')[:100]}\n"
                for rule in clue.get("rule_mentions", [])[:2]:
                    content += f"- **规则**: {rule.get('rule', '')[:100]}\n"
                content += "\n"
    else:
        content += "*世界观数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"   生成: {report_path.name}")


def generate_screenplay_report():
    """生成剧本报告"""
    report_path = REPORTS_DIR / "04_剧本报告.md"
    data = load_json(WORK_DIR / "phase2_screenplay" / "screenplay.json")
    
    content = "# 十日终焉 - 剧本报告\n\n"
    
    if data:
        meta = data.get("meta", {})
        content += f"""## 基本信息

- **标题**: {meta.get('title', '未命名')}
- **目标集数**: {meta.get('target_episodes', 0)}
- **每集时长**: {meta.get('episode_duration', 0)} 分钟
- **总场景数**: {meta.get('total_scenes', 0)}
- **改编风格**: {meta.get('adaptation_style', '未知')}

## 集数概览

"""
        episodes = data.get("episodes", [])
        for ep in episodes:
            content += f"""### 第{ep.get('episode_number', '')}集: {ep.get('title', '')}

**概要**: {ep.get('summary', '暂无')}

**章节覆盖**: {ep.get('chapter_coverage', [])}

**场景数**: {len(ep.get('scenes', []))}

"""
            # 显示前3个场景
            for scene in ep.get("scenes", [])[:3]:
                heading = scene.get("heading", {})
                content += f"""#### 场景 {scene.get('scene_number', '')}

- **地点**: {heading.get('int_ext', '')}. {heading.get('location', '')} - {heading.get('time', '')}
- **角色**: {', '.join(scene.get('characters_present', [])[:5])}
- **描述**: {scene.get('description', '')[:200]}

"""
            content += "---\n\n"
    else:
        content += "*剧本数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"   生成: {report_path.name}")


def generate_style_report():
    """生成风格报告"""
    report_path = REPORTS_DIR / "05_风格报告.md"
    
    content = "# 十日终焉 - 风格报告\n\n"
    
    # 读取风格锚点
    style_data = load_json(WORK_DIR / "phase1_analysis" / "style_anchor.json")
    style_md = WORK_DIR / "phase1_analysis" / "整体风格.md"
    
    if style_md.exists():
        content += "## 整体风格\n\n"
        content += style_md.read_text(encoding="utf-8")
        content += "\n\n"
    
    if style_data:
        content += "## 风格锚点数据\n\n"
        content += f"```json\n{json.dumps(style_data, ensure_ascii=False, indent=2)[:2000]}\n```\n"
    
    if not style_data and not style_md.exists():
        content += "*风格数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"   生成: {report_path.name}")


# ============================================================================
# 主函数
# ============================================================================

def main():
    """主测试流程"""
    log_section(f"开始测试 - {PROJECT_NAME}")
    print(f"🤖 使用模型: {llm_config.model}")
    print(f"🔗 API地址: {llm_config.base_url}")
    print(f"📁 工作目录: {WORK_DIR}")
    print(f"📖 小说文件: {NOVEL_FILE}")
    
    if not NOVEL_FILE.exists():
        log_error(f"小说文件不存在: {NOVEL_FILE}")
        return
    
    total_start = time.time()
    
    # Phase 1: 分析阶段
    log_section("Phase 1: 分析阶段")
    
    # 1. 章节分割（必须首先执行）
    if not test_splitter_agent():
        log_error("章节分割失败，无法继续后续测试")
        generate_markdown_reports()
        return
    
    # 2. 人物提取
    test_character_agent()
    
    # 3. 章节概要
    test_summary_agent()
    
    # 4. 叙事结构分析
    test_narrative_agent()
    
    # 5. 世界观构建
    test_worldbuilding_agent()
    
    # 6. 风格提取
    test_style_anchor_agent()
    
    # Phase 2: 剧本阶段
    log_section("Phase 2: 剧本阶段")
    
    # 7. 剧本编剧
    test_screenplay_agent()
    
    # 8. 配音设计
    test_voice_agent()
    
    # 生成报告
    log_section("生成分析报告")
    generate_markdown_reports()
    
    # 保存测试结果 JSON
    results_file = WORK_DIR / "test_results.json"
    with open(results_file, "w", encoding="utf-8") as f:
        json.dump(test_results, f, ensure_ascii=False, indent=2)
    print(f"   测试结果已保存: {results_file}")
    
    # 总结
    total_time = time.time() - total_start
    log_section("测试完成")
    
    success_count = sum(1 for r in test_results["agents"].values() if r["success"])
    total_count = len(test_results["agents"])
    
    print(f"📊 测试结果: {success_count}/{total_count} 成功")
    print(f"⏱️  总耗时: {total_time:.2f} 秒")
    print(f"📁 输出目录: {WORK_DIR}")
    print(f"📝 报告目录: {REPORTS_DIR}")


if __name__ == "__main__":
    main()
