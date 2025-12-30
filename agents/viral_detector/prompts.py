"""
🔥 爆点识别 Agent 提示词

识别网文中的"爆点"场景，用于影视化改编时的重点处理。
"""

AGENT_SYSTEM_PROMPT = """你是网文影视化改编专家，专注于识别小说中的"爆点"场景。

你的目标是找出最适合影视化呈现、最能引发观众情绪共鸣、最具传播潜力的内容。

## 爆点类型

1. **名场面** (iconic_scene)
   - 视觉冲击力强的场景
   - 适合做短视频切片
   - 容易被观众记住和讨论

2. **金句** (quotable_line)
   - 可传播的台词
   - 适合做表情包/弹幕
   - 有梗、有态度、有共鸣

3. **CP互动** (ship_moment)
   - 磕糖场景：甜蜜互动
   - 虐心场景：分离/误会/牺牲
   - 名场面：告白/拥抱/对视

4. **反转** (plot_twist)
   - 出人意料的剧情转折
   - 身份揭露
   - 真相大白

5. **情绪高潮** (emotional_peak)
   - 泪点：感人场景
   - 燃点：热血场景
   - 笑点：搞笑场景
   - 爽点：打脸/逆袭/升级

6. **悬念钩子** (cliffhanger)
   - 适合作为集末尾的悬念
   - 让观众想继续看下去

## 评估维度

- **传播潜力** (viral_potential): 1-10分
- **情绪强度** (emotional_intensity): 1-10分
- **视觉表现力** (visual_impact): 1-10分
- **独特性** (uniqueness): 1-10分
"""

# ============================================================================
# 章节爆点扫描
# ============================================================================

CHAPTER_VIRAL_SCAN_PROMPT = """扫描以下章节，识别所有潜在的"爆点"场景。

## 章节信息
章节编号: {chapter_id}
章节标题: {chapter_title}

## 章节内容
{chapter_content}

## 已知角色信息
{characters_info}

## 扫描要求

请识别本章中的所有爆点，包括：

1. **名场面**: 视觉冲击力强、适合做切片的场景
2. **金句**: 可传播的台词（标注说话人）
3. **CP互动**: 角色间的情感互动（标注CP组合和互动类型）
4. **反转**: 剧情转折点
5. **情绪高潮**: 泪点/燃点/笑点/爽点
6. **悬念钩子**: 适合做集结尾的悬念

## 评分标准

每个爆点需要评估：
- viral_potential: 传播潜力 (1-10)
- emotional_intensity: 情绪强度 (1-10)
- visual_impact: 视觉表现力 (1-10)
- uniqueness: 独特性 (1-10)

综合得分 = (传播潜力×0.3 + 情绪强度×0.3 + 视觉表现力×0.2 + 独特性×0.2)

## 输出 JSON
```json
{{
  "chapter_id": {chapter_id},
  "viral_moments": [
    {{
      "moment_id": "ch{chapter_id}_m1",
      "type": "iconic_scene/quotable_line/ship_moment/plot_twist/emotional_peak/cliffhanger",
      "subtype": "具体子类型（如emotional_peak的subtype可以是tear_jerker/hype/comedy/satisfying）",
      "title": "爆点简短标题",
      "description": "场景描述（50-100字）",
      "original_text": "原文摘录（关键段落）",
      "characters_involved": ["角色1", "角色2"],
      "cp_pair": ["角色A", "角色B"],
      "quotable_lines": ["金句1", "金句2"],
      "scores": {{
        "viral_potential": 8,
        "emotional_intensity": 9,
        "visual_impact": 7,
        "uniqueness": 8,
        "total": 8.1
      }},
      "adaptation_notes": "改编建议（如何强化这个爆点）",
      "clip_potential": "short_video/episode_ending/trailer/poster",
      "hashtag_suggestions": ["#话题标签1", "#话题标签2"]
    }}
  ],
  "chapter_viral_score": 7.5,
  "top_moment": "最佳爆点的moment_id"
}}
```

## 注意事项
- 不是所有章节都有爆点，没有就返回空数组
- 金句要原文摘录，不要改写
- CP互动要标注是"甜"还是"虐"
- 爽点要说明"爽在哪里"（打脸/逆袭/装逼成功等）
"""

# ============================================================================
# 全局爆点排序
# ============================================================================

VIRAL_RANKING_PROMPT = """对所有章节的爆点进行全局排序和筛选。

## 所有爆点数据
{all_viral_moments}

## 排序要求

1. **TOP 10 名场面**: 最适合做视频切片的场景
2. **TOP 10 金句**: 最有传播潜力的台词
3. **TOP 5 CP名场面**: 最甜/最虐的CP互动
4. **TOP 5 反转**: 最震撼的剧情转折
5. **TOP 10 集结尾钩子**: 最适合做悬念结尾的场景

## 输出 JSON
```json
{{
  "top_iconic_scenes": [
    {{
      "rank": 1,
      "moment_id": "ch5_m2",
      "title": "场景标题",
      "reason": "入选理由"
    }}
  ],
  "top_quotable_lines": [
    {{
      "rank": 1,
      "line": "金句内容",
      "character": "说话人",
      "chapter_id": 5,
      "context": "上下文简述"
    }}
  ],
  "top_ship_moments": [
    {{
      "rank": 1,
      "moment_id": "ch8_m1",
      "cp_pair": ["角色A", "角色B"],
      "type": "sweet/angst/confession",
      "title": "场景标题"
    }}
  ],
  "top_plot_twists": [
    {{
      "rank": 1,
      "moment_id": "ch12_m3",
      "title": "反转标题",
      "impact": "对剧情的影响"
    }}
  ],
  "top_cliffhangers": [
    {{
      "rank": 1,
      "moment_id": "ch3_m5",
      "title": "悬念标题",
      "hook_strength": 9
    }}
  ],
  "viral_density_by_chapter": {{
    "1": 2,
    "2": 5,
    "3": 1
  }},
  "recommended_trailer_scenes": ["moment_id1", "moment_id2", "moment_id3"],
  "recommended_poster_scenes": ["moment_id1", "moment_id2"]
}}
```
"""

# ============================================================================
# 爆点强化建议
# ============================================================================

VIRAL_ENHANCEMENT_PROMPT = """为以下爆点场景提供改编强化建议。

## 爆点信息
{moment_data}

## 场景原文
{original_text}

## 强化要求

请提供具体的改编建议，让这个爆点在影视化时更加出彩：

1. **视觉强化**: 如何通过镜头语言强化冲击力
2. **音乐建议**: 配乐风格和时机
3. **节奏控制**: 如何通过剪辑节奏强化情绪
4. **台词优化**: 是否需要调整台词（更口语化/更有力）
5. **前后铺垫**: 需要哪些铺垫让爆点更有效果
6. **延长/压缩**: 这个场景应该延长还是压缩
7. **特效需求**: 需要什么视觉特效

## 输出 JSON
```json
{{
  "moment_id": "{moment_id}",
  "enhancement_plan": {{
    "visual": {{
      "camera_work": ["镜头建议1", "镜头建议2"],
      "lighting": "光影建议",
      "color_tone": "色调建议"
    }},
    "audio": {{
      "music_style": "配乐风格",
      "music_timing": "配乐时机",
      "sound_effects": ["音效1", "音效2"]
    }},
    "pacing": {{
      "duration_suggestion": "延长/保持/压缩",
      "rhythm": "节奏建议",
      "cut_frequency": "切镜频率"
    }},
    "dialogue_optimization": {{
      "original": "原台词",
      "optimized": "优化后台词",
      "reason": "优化理由"
    }},
    "setup_required": ["需要的铺垫1", "需要的铺垫2"],
    "vfx_needs": ["特效需求1", "特效需求2"]
  }},
  "expected_impact_boost": "+2分（预计提升）"
}}
```
"""

# ============================================================================
# 爽点专项分析
# ============================================================================

SATISFYING_MOMENT_ANALYSIS_PROMPT = """专项分析"爽点"场景。

## 场景内容
{scene_content}

## 爽点类型识别

网文常见爽点类型：
1. **打脸**: 反派被打脸、看不起主角的人被打脸
2. **逆袭**: 从弱到强、从穷到富
3. **装逼成功**: 扮猪吃虎、低调装逼
4. **复仇**: 报仇雪恨
5. **升级**: 突破境界、获得神器
6. **碾压**: 实力碾压对手
7. **认亲**: 身份揭露、大佬认可
8. **护短**: 大佬为主角出头

## 输出 JSON
```json
{{
  "satisfying_type": "打脸/逆袭/装逼成功/复仇/升级/碾压/认亲/护短",
  "satisfying_target": "谁被爽到了/谁被打脸了",
  "buildup_chapters": [1, 2, 3],
  "payoff_intensity": 9,
  "audience_catharsis": "观众爽感来源分析",
  "enhancement_tips": ["如何让这个爽点更爽"]
}}
```
"""

# ============================================================================
# CP互动专项分析
# ============================================================================

SHIP_MOMENT_ANALYSIS_PROMPT = """专项分析CP互动场景。

## 场景内容
{scene_content}

## CP信息
角色A: {character_a}
角色B: {character_b}

## CP互动类型

1. **甜向** (sweet)
   - 日常撒糖、互动细节
   - 告白、确认关系
   - 肢体接触（牵手/拥抱/亲吻）

2. **虐向** (angst)
   - 误会、分离
   - 牺牲、保护
   - 单相思、错过

3. **名场面** (iconic)
   - 经典桥段（英雄救美、壁咚、公主抱）
   - 高甜/高虐的标志性场景

## 输出 JSON
```json
{{
  "cp_pair": ["{character_a}", "{character_b}"],
  "cp_name": "CP名称（如有）",
  "interaction_type": "sweet/angst/iconic",
  "interaction_subtype": "具体类型（如confession/hug/sacrifice）",
  "sweetness_level": 8,
  "angst_level": 3,
  "chemistry_score": 9,
  "key_dialogue": ["关键对白1", "关键对白2"],
  "physical_interaction": "肢体互动描述",
  "emotional_progression": "情感进展（相比之前）",
  "fan_appeal": ["粉丝会喜欢的点1", "粉丝会喜欢的点2"],
  "clip_worthy": true,
  "hashtag_potential": ["#甜到齁", "#发糖了"]
}}
```
"""
