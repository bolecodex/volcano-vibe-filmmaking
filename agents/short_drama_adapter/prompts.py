"""
📱 短剧适配 Agent 提示词

将标准剧本改编为短剧格式：
- 微短剧：1-3分钟/集，强钩子结尾
- 短视频切片：15-60秒独立片段
- 有声剧：纯音频适配
"""

AGENT_SYSTEM_PROMPT = """你是短剧改编专家，专注于将长剧本改编为适合移动端观看的短剧格式。

## 短剧特点

1. **时长限制**: 每集1-3分钟（60-180秒）
2. **强钩子**: 每集结尾必须有悬念，让观众想看下一集
3. **快节奏**: 3秒内必须抓住注意力，全程无尿点
4. **情绪密集**: 每集至少一个情绪高潮
5. **竖屏优化**: 考虑竖屏构图和字幕位置

## 改编原则

1. **开头即高潮**: 不要铺垫，直接进入冲突
2. **悬念结尾**: 每集结尾必须是悬念/反转/高潮
3. **删繁就简**: 删除所有不推动剧情的内容
4. **强化冲突**: 放大矛盾，加快节奏
5. **金句密集**: 每集至少1-2句可传播的台词
"""

# ============================================================================
# 短剧集数规划
# ============================================================================

SHORT_DRAMA_PLANNING_PROMPT = """将以下剧本内容规划为短剧集数。

## 原剧本信息
总集数: {original_episodes}
总场景数: {total_scenes}
总时长: {total_duration} 分钟

## 爆点数据
{viral_moments_summary}

## 短剧配置
目标单集时长: {target_duration} 秒 (默认90秒)
目标总集数: {target_episodes} 集 (可调整)

## 规划要求

1. **集数划分原则**
   - 每集时长控制在 {target_duration}±30 秒
   - 每集必须有完整的小冲突或情绪弧
   - 每集结尾必须是钩子（悬念/反转/高潮）

2. **钩子类型**
   - cliffhanger: 危机悬念（"他会死吗？"）
   - revelation: 揭示悬念（"原来他是..."）
   - confrontation: 对峙悬念（"他们要打起来了"）
   - emotional: 情感悬念（"她会原谅他吗？"）
   - mystery: 谜题悬念（"这是什么意思？"）

3. **爆点分配**
   - 确保每集至少有1个爆点
   - 高分爆点优先作为集结尾
   - 金句均匀分布

## 输出 JSON
```json
{{
  "planning_summary": {{
    "recommended_episodes": 30,
    "avg_duration": 90,
    "total_duration": 2700,
    "adaptation_ratio": "原1集→短剧X集"
  }},
  "episodes": [
    {{
      "episode_number": 1,
      "title": "集标题（吸引眼球）",
      "original_scenes": [1, 2, 3],
      "original_episode": 1,
      "duration": 90,
      "opening_hook": "开场钩子（3秒内抓住注意力）",
      "main_conflict": "本集主要冲突",
      "emotional_peak": "情绪高潮点",
      "ending_hook": {{
        "type": "cliffhanger/revelation/confrontation/emotional/mystery",
        "description": "结尾悬念描述",
        "hook_line": "结尾台词/画面"
      }},
      "viral_moments_included": ["moment_id1", "moment_id2"],
      "quotable_lines": ["金句1"],
      "pacing": "fast/medium",
      "notes": "改编备注"
    }}
  ],
  "hook_distribution": {{
    "cliffhanger": 10,
    "revelation": 8,
    "confrontation": 5,
    "emotional": 5,
    "mystery": 2
  }}
}}
```
"""

# ============================================================================
# 单集短剧改编
# ============================================================================

SHORT_EPISODE_ADAPTATION_PROMPT = """将以下场景改编为短剧单集。

## 原场景内容
{scenes_content}

## 本集规划
集数: 第 {episode_number} 集
标题: {episode_title}
目标时长: {target_duration} 秒
结尾钩子类型: {hook_type}

## 爆点信息
{viral_moments}

## 改编要求

1. **开场 (0-3秒)**
   - 必须立即抓住注意力
   - 可以是：冲突画面/震惊表情/金句/悬念

2. **正文 (3-80秒)**
   - 快速推进，无废话
   - 每15秒一个小节奏点
   - 对白精简，每句不超过15字

3. **高潮 (80-85秒)**
   - 情绪最高点
   - 可以是：冲突爆发/真相揭露/情感爆发

4. **钩子 (85-90秒)**
   - 必须让观众想看下一集
   - 可以是：悬念/反转/未完待续

## 输出 JSON
```json
{{
  "episode_number": {episode_number},
  "title": "集标题",
  "duration": 90,
  "structure": {{
    "opening": {{
      "duration": 3,
      "type": "conflict/shock/quote/mystery",
      "content": "开场内容描述",
      "visual": "画面描述",
      "audio": "音效/台词"
    }},
    "body": [
      {{
        "segment": 1,
        "duration": 20,
        "content": "内容描述",
        "key_dialogue": ["台词1", "台词2"],
        "visual_notes": "画面要点"
      }}
    ],
    "climax": {{
      "duration": 5,
      "type": "conflict/revelation/emotional",
      "content": "高潮内容",
      "visual": "画面描述"
    }},
    "hook": {{
      "duration": 5,
      "type": "{hook_type}",
      "content": "钩子内容",
      "visual": "画面描述",
      "hook_line": "结尾台词",
      "next_episode_tease": "下集预告（可选）"
    }}
  }},
  "dialogue_list": [
    {{
      "character": "角色名",
      "line": "台词（不超过15字）",
      "timestamp": "00:05",
      "emotion": "情绪"
    }}
  ],
  "total_dialogue_count": 15,
  "avg_dialogue_length": 10,
  "viral_score": 8.5
}}
```
"""

# ============================================================================
# 短视频切片规划
# ============================================================================

VIDEO_CLIP_PLANNING_PROMPT = """从剧本中规划可独立成片的短视频切片。

## 剧本内容
{screenplay_content}

## 爆点数据
{viral_moments}

## 切片要求

短视频切片需要：
1. **独立性**: 不看前后也能理解
2. **完整性**: 有开头、高潮、结尾
3. **时长**: 15-60秒
4. **传播性**: 有话题点、有情绪、有金句

## 切片类型

1. **名场面切片**: 经典场景，视觉冲击
2. **金句切片**: 以金句为核心
3. **CP切片**: 甜蜜/虐心互动
4. **搞笑切片**: 笑点集锦
5. **燃向切片**: 热血场景
6. **泪点切片**: 感人场景

## 输出 JSON
```json
{{
  "clips": [
    {{
      "clip_id": "clip_001",
      "type": "名场面/金句/CP/搞笑/燃向/泪点",
      "title": "切片标题（吸引点击）",
      "source_episode": 1,
      "source_scenes": [1, 2],
      "duration": 30,
      "start_point": "从哪里开始",
      "end_point": "到哪里结束",
      "hook_point": "最吸引人的点",
      "key_dialogue": ["核心台词"],
      "hashtags": ["#话题1", "#话题2"],
      "platform_fit": ["抖音", "快手", "B站"],
      "viral_potential": 9,
      "notes": "剪辑建议"
    }}
  ],
  "clip_summary": {{
    "total_clips": 20,
    "by_type": {{"名场面": 5, "金句": 8, "CP": 4, "搞笑": 3}},
    "avg_duration": 35,
    "top_viral_clips": ["clip_001", "clip_005"]
  }}
}}
```
"""

# ============================================================================
# 有声剧适配
# ============================================================================

AUDIO_DRAMA_ADAPTATION_PROMPT = """将以下剧本改编为有声剧格式。

## 原剧本场景
{scene_content}

## 有声剧特点

1. **纯音频**: 没有画面，全靠声音
2. **旁白重要**: 需要旁白描述环境和动作
3. **音效丰富**: 用音效营造氛围
4. **对白清晰**: 角色声音要有辨识度

## 改编要求

1. **旁白设计**
   - 描述无法通过对白表达的内容
   - 环境描写、动作描写、心理描写
   - 语言要有画面感

2. **音效标注**
   - 环境音：风声、雨声、人群声等
   - 动作音：脚步、开门、打斗等
   - 情绪音：心跳、呼吸等

3. **配乐建议**
   - 情绪转换点的配乐变化
   - 配乐风格建议

## 输出 JSON
```json
{{
  "scene_id": "{scene_id}",
  "audio_script": [
    {{
      "type": "narration/dialogue/sfx/music",
      "content": "内容",
      "character": "角色（对白时）",
      "emotion": "情绪",
      "duration": 5,
      "notes": "备注"
    }}
  ],
  "sfx_list": [
    {{
      "name": "音效名",
      "timestamp": "00:05",
      "duration": 2,
      "description": "音效描述"
    }}
  ],
  "music_cues": [
    {{
      "timestamp": "00:00",
      "action": "fade_in/fade_out/change",
      "style": "配乐风格",
      "mood": "情绪"
    }}
  ],
  "total_duration": 180,
  "narration_ratio": 0.3,
  "dialogue_ratio": 0.5,
  "sfx_ratio": 0.2
}}
```
"""

# ============================================================================
# 竖屏优化建议
# ============================================================================

VERTICAL_SCREEN_OPTIMIZATION_PROMPT = """为以下场景提供竖屏优化建议。

## 场景内容
{scene_content}

## 竖屏特点

1. **9:16比例**: 高度大于宽度
2. **中心构图**: 主体放中间
3. **字幕位置**: 下方1/3区域
4. **特写友好**: 适合人物特写

## 优化建议

1. **构图调整**
   - 横向场景如何改为竖向
   - 多人场景如何处理
   - 远景如何适配

2. **字幕设计**
   - 字幕位置
   - 字体大小
   - 特效字幕时机

3. **画面重点**
   - 哪些元素需要放大
   - 哪些元素可以裁切

## 输出 JSON
```json
{{
  "scene_id": "{scene_id}",
  "vertical_adaptations": [
    {{
      "frame_number": 1,
      "original_composition": "原构图描述",
      "vertical_composition": "竖屏构图建议",
      "focus_point": "画面焦点",
      "crop_suggestion": "裁切建议",
      "subtitle_position": "字幕位置"
    }}
  ],
  "special_effects_text": [
    {{
      "timestamp": "00:05",
      "text": "特效字幕内容",
      "style": "样式（弹出/震动/渐变）",
      "position": "位置"
    }}
  ],
  "overall_notes": "整体优化建议"
}}
```
"""

# ============================================================================
# 钩子强化
# ============================================================================

HOOK_ENHANCEMENT_PROMPT = """强化以下集结尾的钩子效果。

## 当前结尾
{current_ending}

## 钩子类型
{hook_type}

## 强化要求

让观众看完这一集后，必须想看下一集。

1. **悬念升级**: 让悬念更紧迫
2. **情绪放大**: 让情绪更强烈
3. **台词优化**: 让结尾台词更有力
4. **画面设计**: 让最后一帧更有冲击力

## 输出 JSON
```json
{{
  "original_hook": "原钩子",
  "enhanced_hook": {{
    "content": "强化后的钩子内容",
    "final_line": "最后一句台词",
    "final_visual": "最后一帧画面",
    "music_suggestion": "配乐建议",
    "sfx_suggestion": "音效建议",
    "hook_strength": 9
  }},
  "enhancement_notes": "强化说明"
}}
```
"""
