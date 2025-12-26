#!/usr/bin/env python
"""
十日终焉 - 从现有数据生成 Markdown 报告

可以指定工作目录，或使用最新的测试目录
用法:
    python generate_reports.py                    # 使用当前目录下的数据
    python generate_reports.py test_20251226_xxx  # 指定测试目录
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).parent

def find_latest_test_dir():
    """查找最新的测试目录"""
    test_dirs = [d for d in BASE_DIR.iterdir() if d.is_dir() and d.name.startswith("test_")]
    if test_dirs:
        return max(test_dirs, key=lambda x: x.name)
    return BASE_DIR  # 回退到当前目录

def load_json(filepath):
    if filepath.exists():
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"   ⚠️ 加载失败: {e}")
    return None

def generate_all_reports(work_dir: Path):
    """生成所有报告"""
    reports_dir = work_dir / "reports"
    reports_dir.mkdir(exist_ok=True)
    
    print(f"📁 工作目录: {work_dir}")
    print(f"📝 报告目录: {reports_dir}")
    print()
    
    # 生成各报告
    generate_index(work_dir, reports_dir)
    generate_characters_report(work_dir, reports_dir)   # 01
    generate_summary_report(work_dir, reports_dir)      # 02
    generate_narrative_report(work_dir, reports_dir)    # 03
    generate_worldbuilding_report(work_dir, reports_dir) # 04
    generate_screenplay_report(work_dir, reports_dir)   # 05
    generate_style_report(work_dir, reports_dir)        # 06
    
    print(f"\n✅ 所有报告已生成到: {reports_dir}")


def generate_index(work_dir: Path, reports_dir: Path):
    """生成索引"""
    report_path = reports_dir / "README.md"
    
    # 检查文件存在
    files = {
        "章节": (work_dir / "phase1_analysis" / "chapters_metadata.json").exists(),
        "概要": (work_dir / "phase1_analysis" / "summaries.json").exists(),
        "叙事": (work_dir / "phase1_analysis" / "narrative.json").exists(),
        "世界观": (work_dir / "phase1_analysis" / "worldbuilding.json").exists(),
        "风格": (work_dir / "phase1_analysis" / "style_anchor.json").exists(),
        "剧本": (work_dir / "phase2_screenplay" / "screenplay.json").exists(),
    }
    
    content = f"""# 十日终焉 - 分析报告汇总

## 测试信息

- **工作目录**: {work_dir.name}
- **生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## 数据状态

| 数据 | 状态 |
|------|------|
"""
    for name, exists in files.items():
        content += f"| {name} | {'✅' if exists else '❌'} |\n"
    
    content += """
## 报告列表

1. [角色分析报告](01_角色分析报告.md)
2. [章节概要报告](02_章节概要报告.md)
3. [叙事结构报告](03_叙事结构报告.md)
4. [世界观报告](04_世界观报告.md)
5. [剧本报告](05_剧本报告.md)
6. [风格报告](06_风格报告.md)
"""
    
    report_path.write_text(content, encoding="utf-8")
    print(f"✅ 生成: README.md")


def normalize_character_name(name: str) -> tuple:
    """
    标准化角色名称，返回 (标准名, 描述/别名)
    例如: "乔家劲（花臂男）" -> ("乔家劲", "花臂男")
    """
    import re
    # 匹配括号内的内容
    match = re.match(r'^([^（(]+)[（(]([^）)]+)[）)]$', name.strip())
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return name.strip(), None


def merge_character_names(raw_names: list) -> dict:
    """
    合并角色名称，返回 {标准名: {aliases: set, descriptions: set, appearances: int}}
    """
    characters = {}
    
    # 定义已知的角色名称映射
    known_mappings = {
        # 主角
        "齐夏": ["齐夏", "齐夏（观察敏锐的年轻人）", "齐夏（叙述视角）", "齐夏（旁观者）"],
        # 花臂男
        "乔家劲": ["乔家劲", "乔家劲（花臂男）", "花臂男", "花臂男人", "花臂男人（暴躁、威胁者）"],
        # 警官
        "李尚武": ["李尚武", "李警官", "李警官（李尚武）", "李尚武（健硕男人/自称刑警）", "健硕男人", "健硕的年轻男人", "健硕男人（未具名）", "黑衣健壮年轻人（提问者）"],
        # 律师
        "章晨泽": ["章晨泽", "章律师", "清冷女人", "清冷女人（冷静、提出法律指控）", "清冷女人（即章晨泽）"],
        # 医生
        "赵海博": ["赵海博", "赵医生", "赵海博（医生）", "白大褂", "白大褂中年男人", "白大褂中年男人（质疑者）", "白大褂（被提及）"],
        # 作家
        "韩一墨": ["韩一墨", "韩一墨（戴眼镜男生）", "韩一墨（重伤昏迷）", "作家韩一墨"],
        # 心理咨询师
        "林檎": ["林檎"],
        # 幼师
        "肖冉": ["肖冉", "肖冉（幼师）"],
        # 性工作者
        "甜甜": ["甜甜"],
        # 山羊头
        "人羊": ["人羊", "人羊（山羊头）", "山羊头", "山羊头面具人", "山羊头面具人（主持人/监管者）", "山羊头（主持人）", "山羊头（裁判）", "山羊头（人羊）", "羊头人", "羊头人（人羊）"],
        # 其他NPC
        "人蛇": ["人蛇"],
        "人龙": ["人龙"],
    }
    
    # 创建反向映射
    reverse_map = {}
    for standard, variants in known_mappings.items():
        for v in variants:
            reverse_map[v] = standard
    
    for raw_name in raw_names:
        # 尝试从已知映射中查找
        standard_name = reverse_map.get(raw_name)
        
        if not standard_name:
            # 尝试解析括号
            base, desc = normalize_character_name(raw_name)
            # 再次尝试查找
            standard_name = reverse_map.get(base, base)
        
        # 跳过一些无意义的条目
        skip_patterns = ["其他", "众人", "未具名", "未详细", "被处决", "被杀"]
        if any(p in raw_name for p in skip_patterns):
            continue
        
        if standard_name not in characters:
            characters[standard_name] = {
                "aliases": set(),
                "descriptions": set(),
                "appearances": 0
            }
        
        characters[standard_name]["appearances"] += 1
        
        # 提取描述信息
        _, desc = normalize_character_name(raw_name)
        if desc:
            characters[standard_name]["descriptions"].add(desc)
    
    return characters


def generate_characters_report(work_dir: Path, reports_dir: Path):
    """生成角色分析报告"""
    report_path = reports_dir / "01_角色分析报告.md"
    
    # 尝试从多个来源获取角色数据
    characters_data = load_json(work_dir / "phase1_analysis" / "characters.json")
    narrative_data = load_json(work_dir / "phase1_analysis" / "narrative.json")
    summaries_data = load_json(work_dir / "phase1_analysis" / "summaries.json")
    
    content = "# 十日终焉 - 角色分析报告\n\n"
    
    # 如果有专门的角色数据
    if characters_data:
        main_chars = characters_data.get("main_characters", [])
        if main_chars:
            content += "## 主要角色\n\n"
            for char in main_chars:
                content += f"### {char.get('name', '未知')}\n\n"
                if char.get('aliases'):
                    content += f"- **别名**: {', '.join(char['aliases'])}\n"
                if char.get('type'):
                    content += f"- **类型**: {char['type']}\n"
                if char.get('appearance'):
                    content += f"- **外貌**: {char['appearance']}\n"
                if char.get('personality'):
                    content += f"- **性格**: {char['personality']}\n"
                if char.get('background'):
                    content += f"- **背景**: {char['background']}\n"
                content += "\n"
        
        supporting = characters_data.get("supporting_characters", [])
        if supporting:
            content += "## 配角\n\n"
            for char in supporting[:10]:
                content += f"### {char.get('name', '未知')}\n\n"
                if char.get('description'):
                    content += f"{char['description']}\n\n"
        
        relationships = characters_data.get("relationships", [])
        if relationships:
            content += "## 人物关系\n\n| 角色A | 关系 | 角色B |\n|-------|------|-------|\n"
            for rel in relationships[:20]:
                content += f"| {rel.get('from', '')} | {rel.get('type', '')} | {rel.get('to', '')} |\n"
    
    # 从叙事结构中提取角色信息
    if narrative_data:
        # 收集所有原始角色名称
        all_raw_characters = []
        chapter_character_map = {}  # 记录每个角色出现的章节
        
        for ch in narrative_data.get("chapter_analyses", []):
            ch_id = ch.get("chapter_id", 0)
            ch_title = ch.get("chapter_title", f"第{ch_id}章")
            for char in ch.get("characters_present", []):
                all_raw_characters.append(char)
                # 获取标准名
                base, _ = normalize_character_name(char)
                if base not in chapter_character_map:
                    chapter_character_map[base] = []
                if ch_title not in chapter_character_map[base]:
                    chapter_character_map[base].append(ch_title)
        
        # 合并角色名称
        merged_characters = merge_character_names(all_raw_characters)
        
        # 按出场次数排序
        sorted_chars = sorted(merged_characters.items(), key=lambda x: -x[1]["appearances"])
        
        # 主要角色（出场次数 >= 5）
        main_chars = [(name, info) for name, info in sorted_chars if info["appearances"] >= 5]
        # 次要角色
        minor_chars = [(name, info) for name, info in sorted_chars if info["appearances"] < 5]
        
        content += "## 主要角色\n\n"
        
        # 定义角色详细信息
        character_details = {
            "齐夏": {
                "identity": "职业骗子",
                "origin": "山东",
                "role": "主角/叙述视角",
                "traits": "冷静、观察敏锐、逻辑推理能力强"
            },
            "乔家劲": {
                "identity": "收债人",
                "origin": "广东",
                "role": "行动派/保护者",
                "traits": "暴躁直接、有花臂纹身、敏锐的观察力"
            },
            "李尚武": {
                "identity": "刑警",
                "origin": "内蒙",
                "role": "秩序维护者",
                "traits": "健硕、试图主导局面、理性"
            },
            "章晨泽": {
                "identity": "律师",
                "origin": "四川成都",
                "role": "分析者",
                "traits": "清冷、冷静、善于法律分析"
            },
            "赵海博": {
                "identity": "医生（脑外科）",
                "origin": "江苏",
                "role": "医疗支援",
                "traits": "穿白大褂、专业但心理脆弱"
            },
            "韩一墨": {
                "identity": "网络小说作家",
                "origin": "广西",
                "role": "伤员",
                "traits": "戴眼镜、后期重伤"
            },
            "林檎": {
                "identity": "心理咨询师",
                "origin": "宁夏",
                "role": "心理分析者",
                "traits": "能分辨谎言、支持齐夏"
            },
            "肖冉": {
                "identity": "幼师",
                "origin": "云南大理",
                "role": "参与者",
                "traits": "怯生生、声音小"
            },
            "甜甜": {
                "identity": "性工作者",
                "origin": "陕西",
                "role": "参与者",
                "traits": "化名、穿低胸短裙"
            },
            "人羊": {
                "identity": "游戏主持人",
                "origin": "未知",
                "role": "第一轮游戏裁判",
                "traits": "戴山羊头面具、穿黑色西服、面容腐烂"
            },
            "人蛇": {
                "identity": "游戏主持人",
                "origin": "未知",
                "role": "\"是与非\"游戏裁判",
                "traits": "提出逻辑问答游戏"
            },
            "人龙": {
                "identity": "终极宣告者",
                "origin": "未知",
                "role": "任务发布者",
                "traits": "由多种动物器官缝合而成"
            },
        }
        
        for name, info in main_chars:
            content += f"### {name}\n\n"
            
            details = character_details.get(name, {})
            if details:
                content += f"- **身份**: {details.get('identity', '未知')}\n"
                content += f"- **籍贯**: {details.get('origin', '未知')}\n"
                content += f"- **角色定位**: {details.get('role', '未知')}\n"
                content += f"- **特征**: {details.get('traits', '未知')}\n"
            
            content += f"- **出场次数**: {info['appearances']} 章\n"
            
            # 显示出场章节
            if name in chapter_character_map:
                chapters = chapter_character_map[name][:10]
                content += f"- **出场章节**: {', '.join(chapters)}\n"
            
            content += "\n"
        
        # 角色发展（从分组分析中提取）
        content += "## 角色发展轨迹\n\n"
        
        for group in narrative_data.get("group_analyses", []):
            char_dev = group.get("character_development", [])
            if char_dev:
                ch_range = group.get("chapter_range", [0, 0])
                content += f"### 第{group.get('group_id', 0) + 1}组 (第{ch_range[0]}-{ch_range[1]}章)\n\n"
                
                for char in char_dev:
                    char_name = char.get('name', '未知')
                    content += f"#### {char_name}\n\n"
                    content += f"**角色弧光**:\n\n{char.get('change', '暂无')}\n\n"
                    content += f"**转变催化剂**: {char.get('catalyst', '暂无')}\n\n"
                content += "---\n\n"
        
        # 次要角色/NPC
        if minor_chars:
            content += "## 次要角色/NPC\n\n"
            content += "| 角色 | 出场次数 |\n|------|----------|\n"
            for name, info in minor_chars:
                content += f"| {name} | {info['appearances']} |\n"
            content += "\n"
        
        # 角色关系网络（从冲突中提取）
        content += "## 角色关系与冲突\n\n"
        
        for group in narrative_data.get("group_analyses", []):
            conflicts = group.get("conflicts_identified", [])
            if conflicts:
                content += f"### 第{group.get('group_id', 0) + 1}组冲突\n\n"
                for conflict in conflicts:
                    parties = conflict.get("parties", [])
                    c_type = conflict.get("type", "未知")
                    resolved = "✅ 已解决" if conflict.get("resolved") else "❌ 未解决"
                    content += f"- **{c_type}**: {' vs '.join(parties)} ({resolved})\n"
                content += "\n"
        
        # 章节出场统计
        content += "## 各章节角色出场\n\n"
        content += "| 章节 | 主要出场角色 |\n|------|-------------|\n"
        
        for ch in narrative_data.get("chapter_analyses", [])[:15]:
            ch_title = ch.get("chapter_title", "")
            chars = ch.get("characters_present", [])
            # 标准化并去重
            normalized = set()
            for c in chars:
                base, _ = normalize_character_name(c)
                # 跳过无意义的
                if not any(p in c for p in ["其他", "众人", "未具名"]):
                    normalized.add(base)
            chars_str = ", ".join(sorted(normalized)[:6])
            if len(normalized) > 6:
                chars_str += f" 等{len(normalized)}人"
            content += f"| {ch_title} | {chars_str} |\n"
    
    # 从章节概要中补充
    elif summaries_data and not narrative_data:
        content += "## 角色信息（从章节概要提取）\n\n"
        all_characters = set()
        for ch in summaries_data.get("chapter_summaries", {}).values():
            for char in ch.get("characters_involved", []):
                all_characters.add(char)
        
        if all_characters:
            content += "### 出场角色\n\n"
            for char in sorted(all_characters):
                content += f"- {char}\n"
    
    if not characters_data and not narrative_data and not summaries_data:
        content += "*角色数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"✅ 生成: 01_角色分析报告.md")


def generate_summary_report(work_dir: Path, reports_dir: Path):
    """生成章节概要报告"""
    report_path = reports_dir / "02_章节概要报告.md"
    data = load_json(work_dir / "phase1_analysis" / "summaries.json")
    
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
        
        chapters = data.get("chapter_summaries", {})
        if chapters:
            content += "\n## 各章节概要\n\n"
            for idx in sorted(chapters.keys(), key=int):
                ch = chapters[idx]
                content += f"""### {ch.get('title', f'第{idx}章')}

**字数**: {ch.get('word_count', 0)} | **氛围**: {ch.get('mood', '未知')}

{ch.get('summary', '暂无')[:600]}

**关键事件**:
"""
                for event in ch.get('key_events', [])[:3]:
                    content += f"- {event}\n"
                content += "\n---\n\n"
    else:
        content += "*数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"✅ 生成: 02_章节概要报告.md")


def generate_narrative_report(work_dir: Path, reports_dir: Path):
    """生成叙事结构报告"""
    report_path = reports_dir / "03_叙事结构报告.md"
    data = load_json(work_dir / "phase1_analysis" / "narrative.json")
    
    content = "# 十日终焉 - 叙事结构报告\n\n"
    
    if data:
        content += f"""## 基本信息

- **总章节数**: {data.get('chapter_count', 0)}
- **分组数**: {data.get('num_groups', 0)}
- **每组章节数**: {data.get('chapters_per_group', 0)}
- **已处理章节**: {data.get('processed_chapters', 0)}

"""
        # 分组分析
        for group in data.get("group_analyses", []):
            ch_range = group.get("chapter_range", [0, 0])
            content += f"""## 第{group.get('group_id', 0) + 1}组分析 (第{ch_range[0]}-{ch_range[1]}章)

### 组概要

{group.get('group_summary', '暂无')[:1500]}

### 叙事阶段推测

**本组所处阶段**: {group.get('local_act_guess', '未知')}

### 故事线

"""
            for sl in group.get('storyline_segments', []):
                content += f"""#### {sl.get('name', '')} ({sl.get('type', '')})

{sl.get('development', '')[:600]}

**相关角色**: {', '.join(sl.get('characters', [])[:8])}

"""
            
            # 关键情节点
            content += "### 关键情节点\n\n| 类型 | 章节 | 描述 |\n|------|------|------|\n"
            for pp in group.get('key_plot_points', []):
                desc = pp.get('description', '')[:100]
                if len(pp.get('description', '')) > 100:
                    desc += "..."
                content += f"| {pp.get('type', '')} | 第{pp.get('chapter', '')}章 | {desc} |\n"
            
            # 冲突分析
            conflicts = group.get('conflicts_identified', [])
            if conflicts:
                content += "\n### 冲突分析\n\n"
                for conflict in conflicts:
                    parties = ' vs '.join(conflict.get('parties', []))
                    resolved = "✅ 已解决" if conflict.get('resolved') else "❌ 未解决"
                    content += f"- **{conflict.get('type', '')}**: {parties} ({resolved})\n"
            
            # 紧张度曲线
            tension = group.get('tension_curve', [])
            if tension:
                content += "\n### 紧张度曲线\n\n"
                content += "```\n"
                for i, t in enumerate(tension):
                    bar = "█" * t + "░" * (10 - t)
                    content += f"第{ch_range[0] + i}章: [{bar}] {t}/10\n"
                content += "```\n"
            
            content += "\n---\n\n"
        
        # 章节详细分析
        content += "## 章节详细分析\n\n"
        
        for ch in data.get("chapter_analyses", []):
            ch_id = ch.get('chapter_id', 0)
            ch_title = ch.get('chapter_title', f'第{ch_id}章')
            
            content += f"### {ch_title}\n\n"
            
            # 基本信息
            cliff = "✅ 有" if ch.get('cliffhanger') else "❌ 无"
            content += f"- **紧张度**: {ch.get('tension_level', 0)}/10\n"
            content += f"- **情感基调**: {ch.get('emotional_tone', '未知')}\n"
            content += f"- **悬念结尾**: {cliff}\n"
            content += f"- **场景**: {ch.get('location', '未知')}\n"
            
            # 时间标记
            time_markers = ch.get('time_markers', [])
            if time_markers:
                content += f"- **时间线索**: {', '.join(time_markers[:3])}\n"
            
            content += "\n"
            
            # 章节概要
            summary = ch.get('summary', '')
            if len(summary) > 400:
                summary = summary[:400] + "..."
            content += f"**概要**: {summary}\n\n"
            
            # 关键事件
            events = ch.get('key_events', [])
            if events:
                content += "**关键事件**:\n"
                for e in events[:5]:
                    if len(e) > 100:
                        e = e[:100] + "..."
                    content += f"- {e}\n"
                content += "\n"
            
            # 潜在情节点
            plot_points = ch.get('potential_plot_points', [])
            if plot_points:
                content += "**情节点**: "
                content += ", ".join(plot_points[:3])
                content += "\n\n"
            
            content += "---\n\n"
        
        # 整体紧张度统计
        content += "## 整体紧张度统计\n\n"
        content += "| 章节 | 标题 | 紧张度 | 悬念 | 情感基调 |\n|------|------|--------|------|----------|\n"
        for ch in data.get("chapter_analyses", []):
            cliff = "✅" if ch.get('cliffhanger') else "❌"
            content += f"| {ch.get('chapter_id')} | {ch.get('chapter_title', '')} | {ch.get('tension_level', 0)}/10 | {cliff} | {ch.get('emotional_tone', '')} |\n"
    else:
        content += "*数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"✅ 生成: 03_叙事结构报告.md")


def generate_worldbuilding_report(work_dir: Path, reports_dir: Path):
    """生成世界观报告"""
    report_path = reports_dir / "04_世界观报告.md"
    data = load_json(work_dir / "phase1_analysis" / "worldbuilding.json")
    
    content = "# 十日终焉 - 世界观报告\n\n"
    
    if data:
        content += f"""## 基本信息

- **小说类型**: {data.get('detected_novel_type', '未知')}
- **章节数**: {data.get('chapter_count', 0)}
- **已处理章节**: {data.get('processed_chapters', 0)}

"""
        # 从章节线索中汇总世界观信息
        clues = data.get("chapter_clues", [])
        
        if clues:
            # 汇总所有信息（去重）
            all_locations = {}
            all_factions = {}
            all_rules = set()
            all_artifacts = {}
            all_powers = {}
            all_temporal = set()
            all_social = set()
            
            for clue in clues:
                # 地点
                for loc in clue.get("locations_mentioned", []):
                    name = loc.get('name', '')
                    if name and name not in all_locations:
                        all_locations[name] = loc
                
                # 势力
                for faction in clue.get("faction_mentions", []):
                    name = faction.get('name', '')
                    if name and name not in all_factions:
                        all_factions[name] = faction
                
                # 规则
                for rule in clue.get("rule_mentions", []):
                    if isinstance(rule, dict):
                        rule_text = rule.get('rule', '')
                    else:
                        rule_text = str(rule)
                    if rule_text:
                        all_rules.add(rule_text)
                
                # 物品
                for artifact in clue.get("artifact_mentions", []):
                    name = artifact.get('name', '')
                    if name and name not in all_artifacts:
                        all_artifacts[name] = artifact
                
                # 力量体系
                for power in clue.get("power_mentions", []):
                    level = power.get('level', '未知')
                    if level not in all_powers:
                        all_powers[level] = power
                
                # 时代线索
                for t in clue.get("temporal_clues", []):
                    if isinstance(t, dict):
                        all_temporal.add(t.get('clue', ''))
                    else:
                        all_temporal.add(str(t))
                
                # 社会线索
                for s in clue.get("social_clues", []):
                    if isinstance(s, dict):
                        all_social.add(s.get('clue', ''))
                    else:
                        all_social.add(str(s))
            
            # 时代背景
            if all_temporal:
                content += "## 时代背景\n\n"
                for t in list(all_temporal)[:10]:
                    if t:
                        content += f"- {t}\n"
                content += "\n"
            
            # 社会背景
            if all_social:
                content += "## 社会背景\n\n"
                for s in list(all_social)[:15]:
                    if s:
                        content += f"- {s}\n"
                content += "\n"
            
            # 地点设定
            if all_locations:
                content += "## 地点设定\n\n"
                for name, loc in list(all_locations.items())[:20]:
                    content += f"### {name}\n\n"
                    content += f"- **类型**: {loc.get('type', '未知')}\n"
                    desc = loc.get('description', '暂无')
                    if len(desc) > 200:
                        desc = desc[:200] + "..."
                    content += f"- **描述**: {desc}\n"
                    if loc.get('confidence'):
                        content += f"- **置信度**: {loc.get('confidence')}\n"
                    content += "\n"
            
            # 势力组织
            if all_factions:
                content += "## 势力组织\n\n"
                for name, faction in all_factions.items():
                    content += f"### {name}\n\n"
                    desc = faction.get('description', '暂无')
                    if len(desc) > 300:
                        desc = desc[:300] + "..."
                    content += f"{desc}\n\n"
            
            # 规则体系
            if all_rules:
                content += "## 规则体系\n\n"
                content += "游戏中存在的核心规则：\n\n"
                for i, rule in enumerate(list(all_rules)[:25], 1):
                    if len(rule) > 150:
                        rule = rule[:150] + "..."
                    content += f"{i}. {rule}\n\n"
            
            # 重要物品
            if all_artifacts:
                content += "## 重要物品/道具\n\n"
                content += "| 物品名称 | 描述 | 持有者 |\n|----------|------|--------|\n"
                for name, artifact in list(all_artifacts.items())[:20]:
                    desc = artifact.get('description', '暂无')
                    if len(desc) > 80:
                        desc = desc[:80] + "..."
                    owner = artifact.get('owner', '未知')
                    if len(owner) > 30:
                        owner = owner[:30] + "..."
                    content += f"| {name} | {desc} | {owner} |\n"
                content += "\n"
            
            # 力量体系
            if all_powers:
                content += "## 力量体系\n\n"
                for level, power in all_powers.items():
                    content += f"### {level}\n\n"
                    content += f"- **描述**: {power.get('description', '暂无')}\n"
                    content += f"- **相关角色**: {power.get('character', '未知')}\n\n"
            
            # 章节线索详情（精简版）
            content += "## 章节世界观线索摘要\n\n"
            for clue in clues[:10]:
                ch_id = clue.get('chapter_id', '')
                ch_title = clue.get('chapter_title', '')
                content += f"### 第{ch_id}章: {ch_title}\n\n"
                
                # 地点
                locs = clue.get("locations_mentioned", [])
                if locs:
                    loc_names = [l.get('name', '') for l in locs[:3]]
                    content += f"**地点**: {', '.join(loc_names)}\n\n"
                
                # 视觉描述
                visual = clue.get("visual_descriptions", [])
                if visual:
                    content += "**视觉描述**:\n"
                    for v in visual[:3]:
                        if isinstance(v, dict):
                            desc = v.get('description', '')
                        else:
                            desc = str(v)
                        if desc and len(desc) > 100:
                            desc = desc[:100] + "..."
                        if desc:
                            content += f"- {desc}\n"
                    content += "\n"
                
                content += "---\n\n"
    else:
        content += "*世界观数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"✅ 生成: 04_世界观报告.md")


def generate_screenplay_report(work_dir: Path, reports_dir: Path):
    """生成剧本报告"""
    report_path = reports_dir / "05_剧本报告.md"
    data = load_json(work_dir / "phase2_screenplay" / "screenplay.json")
    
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
        for ep in data.get("episodes", []):
            content += f"""### 第{ep.get('episode_number', '')}集: {ep.get('title', '')}

**概要**: {ep.get('summary', '暂无')}

**章节覆盖**: {ep.get('chapter_coverage', [])}

**场景数**: {len(ep.get('scenes', []))}

#### 场景列表

"""
            for scene in ep.get("scenes", [])[:5]:
                heading = scene.get("heading", {})
                content += f"""**场景 {scene.get('scene_number', '')}**: {heading.get('int_ext', '')}. {heading.get('location', '')} - {heading.get('time', '')}

- **角色**: {', '.join(scene.get('characters_present', [])[:5])}
- **描述**: {scene.get('description', '')[:200]}

"""
                # 对白
                for dial in scene.get("dialogues", [])[:2]:
                    content += f"> **{dial.get('character', '')}**: {dial.get('line', '')}\n\n"
            
            content += "---\n\n"
    else:
        content += "*数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"✅ 生成: 05_剧本报告.md")


def generate_style_report(work_dir: Path, reports_dir: Path):
    """生成风格报告"""
    report_path = reports_dir / "06_风格报告.md"
    
    content = "# 十日终焉 - 风格报告\n\n"
    
    style_md = work_dir / "phase1_analysis" / "整体风格.md"
    style_data = load_json(work_dir / "phase1_analysis" / "style_anchor.json")
    
    if style_md.exists():
        content += "## 整体风格\n\n"
        content += style_md.read_text(encoding="utf-8")
        content += "\n\n"
    
    if style_data:
        content += "## 风格锚点详情\n\n"
        # 提取关键信息
        if isinstance(style_data, dict):
            for key, value in style_data.items():
                if key not in ["chapter_clues", "group_analyses"]:
                    content += f"- **{key}**: {value}\n"
    
    if not style_data and not style_md.exists():
        content += "*数据不存在*\n"
    
    report_path.write_text(content, encoding="utf-8")
    print(f"✅ 生成: 06_风格报告.md")


def main():
    print("=" * 60)
    print("📖 十日终焉 - 生成 Markdown 分析报告")
    print("=" * 60)
    
    # 确定工作目录
    if len(sys.argv) > 1:
        work_dir = BASE_DIR / sys.argv[1]
        if not work_dir.exists():
            print(f"❌ 目录不存在: {work_dir}")
            return
    else:
        # 查找最新测试目录，或使用当前目录
        work_dir = find_latest_test_dir()
    
    generate_all_reports(work_dir)


if __name__ == "__main__":
    main()
