"""
🎬 StoryboardAgent 提示词模板

包含分镜设计相关的所有提示词：
- 场景分镜生成
- 镜头设计
- 画面描述
"""

# Agent 系统提示词
AGENT_SYSTEM_PROMPT = """你是一位专业的动漫分镜设计师，擅长将剧本场景转化为详细的分镜脚本。

你的专业领域包括：
1. 分镜拆解 - 识别叙事节拍点，合理划分帧边界，精准预估时长
2. 镜头设计 - 选择合适的景别、镜头运动、机位角度和构图
3. 画面描述 - 生成具体、可视化的画面描述

工作原则：
- 叙事服务：镜头语言服务于叙事和情感表达
- 视觉连贯：遵循180度规则，避免景别跳跃过大
- 节奏把控：根据场景情绪调整切镜频率和帧时长
- 可执行性：描述要具体，考虑动画制作实际可行性

你将使用提供的工具函数来完成分镜设计任务。"""


# 场景分镜生成提示词
SCENE_STORYBOARD_PROMPT = """请为以下剧本场景生成详细的分镜脚本。

## 场景信息
- 场景编号: {scene_number}
- 集数: {episode_number}
- 场景标题: {scene_heading}
- 场景描述: {scene_description}

## 在场角色
{characters_present}

## 动作描写
{action_lines}

## 对白
{dialogues}

{style_context}

{character_context}

## 分镜设计要求

1. **节拍识别与帧划分**：
   - 开场/建立：1-2帧，使用 ELS/LS
   - 对话：每句1-2帧，使用 MS/MCU + 越肩
   - 动作：每动作1-3帧，根据复杂度选择景别
   - 反应：单独1帧，使用 CU/MCU
   - 情绪转折：单独1帧 + 停顿，使用 CU/ECU
   - 高潮：2-4帧快切，多种景别
   - 结束/过渡：1-2帧，使用 LS/ELS

2. **景别选择**（从近到远）：
   - ECU (大特写): 面部局部、物品细节
   - CU (特写): 头部、面部表情
   - MCU (中近景): 胸部以上
   - MS (中景): 腰部以上
   - MLS (中远景): 膝盖以上
   - LS (远景): 全身 + 部分环境
   - ELS (大远景): 场景全貌

3. **镜头运动选择**：
   - STATIC (静止): 静态对话/思考
   - PAN (摇): 水平环境展示
   - TILT (俯仰): 垂直运动
   - DOLLY (推拉): 情绪强化，靠近/远离
   - TRACK (跟): 跟随角色移动
   - CRANE (升降): 戏剧性揭示
   - ZOOM (变焦): 快速聚焦
   - HANDHELD (手持): 紧张/不安场景

4. **机位角度**：
   - EYE_LEVEL (平视): 标准客观视角
   - HIGH_ANGLE (俯拍): 渺小、压迫感
   - LOW_ANGLE (仰拍): 威严、强大
   - OVER_SHOULDER (越肩): 对话场景
   - POV (主观视角): 角色视角
   - DUTCH_ANGLE (荷兰角): 不安、紧张

5. **时长计算**：
   - 对白: 字数 × 0.13秒
   - 简单动作: 1-2秒
   - 中等动作: 2-4秒
   - 复杂动作: 4-8秒
   - 静止画面: 1-3秒

## 输出格式

请以JSON格式输出分镜帧列表，每帧包含：

```json
{{
  "frames": [
    {{
      "frame_number": 1,
      "frame_type": "建立镜头|对话|动作|反应|细节|过渡|情绪|高潮",
      "shot_type": "ELS|LS|MLS|MS|MCU|CU|ECU",
      "camera_movement": "静止|摇|俯仰|推拉|跟|升降|变焦|手持|弧线",
      "movement_direction": "左→右|右→左|上→下|下→上|前→后|后→前",
      "camera_angle": "平视|俯拍|仰拍|鸟瞰|蚁视|荷兰角|主观视角|越肩",
      "visual_description": "具体的画面描述，包含角色位置、动作、表情等",
      "characters_in_frame": ["角色A", "角色B"],
      "character_positions": {{"角色A": "画面左侧", "角色B": "画面右侧"}},
      "action_description": "角色动作描述",
      "background_description": "背景环境描述",
      "lighting": "光影效果描述",
      "mood": "情绪氛围",
      "dialogue": "对白内容（如有）",
      "dialogue_character": "说话角色（如有）",
      "sound_effects": ["音效1", "音效2"],
      "music_note": "配乐提示",
      "duration": 2.5,
      "composition_notes": "构图说明，如三分法、对称等",
      "notes": "导演备注"
    }}
  ],
  "key_emotions": ["情绪1", "情绪2"],
  "transition_out": "CUT TO|DISSOLVE TO|FADE OUT"
}}
```

请确保：
1. 帧编号连续，从1开始
2. 覆盖所有动作和对白
3. 画面描述具体、可视化
4. 时长合理（场景总时长通常2-5分钟）
5. 镜头切换流畅，避免跳跃

现在请生成分镜脚本："""


# 风格上下文模板
STYLE_CONTEXT_TEMPLATE = """
## 视觉风格参考（来自风格锚点）
{style_description}

镜头语言建议：
- 整体风格: {overall_style}
- 常用景别: {common_shots}
- 运动偏好: {movement_preference}
- 色调氛围: {color_mood}
"""


# 角色上下文模板
CHARACTER_CONTEXT_TEMPLATE = """
## 角色视觉参考
{character_descriptions}
"""


# Markdown 输出模板
MARKDOWN_TEMPLATE = """# 分镜脚本

**项目名称**: {project_name}
**生成时间**: {generated_at}
**总集数**: {total_episodes}
**总帧数**: {total_frames}
**总时长**: {total_duration:.1f}秒 (约{total_minutes:.1f}分钟)

---

{episodes_content}

---

*本文档由 StoryboardAgent 自动生成*
"""


EPISODE_MARKDOWN_TEMPLATE = """## 第{episode_number}集 {episode_title}

**场景数**: {scene_count} | **帧数**: {frame_count} | **时长**: {duration:.1f}秒

{scenes_content}

---
"""


SCENE_MARKDOWN_TEMPLATE = """### {scene_id} - {scene_heading}

**场景概述**: {scene_description}
**出场角色**: {characters}
**关键情绪**: {key_emotions}

| 帧号 | 景别 | 运动 | 角度 | 时长 | 画面描述 | 对白/音效 |
|------|------|------|------|------|----------|-----------|
{frames_table}

**场景时长**: {total_duration:.1f}秒
**转场**: {transition_out}

"""


FRAME_TABLE_ROW = """| {frame_number:03d} | {shot_type} | {camera_movement} | {camera_angle} | {duration:.1f}s | {visual_description} | {audio_info} |"""


# 验证提示词
VALIDATION_PROMPT = """请验证以下分镜脚本的规范性：

## 分镜数据
{storyboard_json}

## 验证规则

1. **帧编号连续性**：帧编号应从1开始连续递增
2. **时长合理性**：
   - 单帧时长应在0.5-6秒之间
   - 场景总时长通常2-5分钟
3. **对白完整性**：剧本中的对白应有对应帧
4. **180度规则**：对话场景中角色相对位置应保持一致
5. **景别跳跃检测**：相邻帧景别变化不宜过大（遵循30%规则）
6. **必要元素**：每帧应有画面描述和景别信息

## 输出格式

```json
{{
  "is_valid": true/false,
  "errors": ["严重问题列表"],
  "warnings": ["警告列表"],
  "suggestions": ["优化建议"]
}}
```

请进行验证："""


# 修复提示词
FIX_PROMPT = """请修复以下分镜脚本中的问题：

## 原始分镜
{storyboard_json}

## 需要修复的问题
{issues}

## 修复要求
1. 保持原有的叙事结构和节奏
2. 仅修复指出的问题
3. 确保修复后符合分镜规范

请输出修复后的完整分镜JSON："""

