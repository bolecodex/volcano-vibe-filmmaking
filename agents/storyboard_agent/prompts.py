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
# 场景分镜生成提示词 (V2 优化版)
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

---

## 分镜设计要求 (V2 优化版)

### 1. 画面描述
- 使用**完整的文学化描述**，包含角色动作、神态、情绪
- 不要只写动作，要写出画面的氛围
- 示例: "乔兮从床上猛地惊醒，她大口喘息，额头渗出细密的汗珠，眼神中充满恐惧与迷茫。"

### 2. 构图设计 (三合一)
将景别、视角、机位整合为一句话：
- 格式: "{{景别}}，{{视角}}，{{机位}}"
- 示例: "特写，平视视角，正面机位"

景别选项: 大特写|特写|中近景|中景|中远景|远景|大远景
视角选项: 平视|俯拍|仰拍|鸟瞰|蚁视|荷兰角|主观视角|越肩
机位选项: 正面机位|侧面机位|背面机位|斜侧机位

### 3. 运镜调度 (带动机) ⭐重点优化
不仅描述镜头动作，还要说明**为什么这样运镜**：
- 格式: "{{运镜类型}}，{{动机说明}}"
- 示例: "镜头缓慢拉远，展现乔兮的无助与孤独"
- 示例: "固定镜头，让观众专注于角色的表情变化"

运镜类型: 固定|摇|俯仰|推|拉|跟|升降|变焦|手持|弧线

### 4. 配音类型
明确区分声音来源：
- **旁白**: 画外解说，通常是主角的叙述
- **角色**: 画面内角色的直接对白
- **内心独白**: 角色的心理活动，嘴不动但有声音
- **画外音**: 画面外其他角色的声音

### 5. 时长与节奏
- 对白帧: 字数 × 0.13秒, 一般 2-4 秒
- 动作帧: 根据复杂度 1-4 秒
- 情绪帧: 可适当延长至 3-5 秒

---

## 输出格式 (JSON)

```json
{{
  "frames": [
    {{
      "frame_id": "S{scene_number:02d}-F01",
      "frame_type": "建立镜头|对话|动作|反应|细节|过渡|情绪|高潮",
      "visual_description": "完整的画面描述，包含动作、神态、情绪...",
      "composition": "景别，视角，机位",
      "camera_movement": "固定|摇|俯仰|推|拉|跟|升降|变焦|手持|弧线",
      "movement_motivation": "运镜的叙事动机说明",
      "duration": 2.5,
      "voice_type": "旁白|角色|内心独白|画外音",
      "dialogue": "台词内容",
      "dialogue_character": "说话角色名",
      "characters_in_frame": ["角色A", "角色B"],
      "mood": "情绪氛围",
      "notes": "导演备注"
    }}
  ],
  "key_emotions": ["情绪1", "情绪2"],
  "transition_out": "CUT TO|DISSOLVE TO|FADE OUT"
}}
```

请确保：
1. **frame_id** 从 F01 开始连续编号
2. **movement_motivation** 必须填写有意义的动机
3. **composition** 必须是三合一格式
4. **voice_type** 准确区分声音来源

现在请生成分镜脚本："""


# 风格上下文模板
STYLE_CONTEXT_TEMPLATE = """
## 视觉风格参考 (来自风格锚点)
{style_description}

整体风格: {overall_style}
常用景别: {common_shots}
运镜偏好: {movement_preference}
色调氛围: {color_mood}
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

| 帧号 | 画面描述 | 构图 & 运镜 (V2) | 声音/对白 (V2) | 时长 |
|:---|:---------|:-----------------|:---------------|:-----|
{frames_table}

**场景时长**: {total_duration:.1f}秒
**转场**: {transition_out}

"""


FRAME_TABLE_ROW = """| {frame_id} | {visual_description} | {comp_cam_info} | {audio_info} | {duration:.1f}s |"""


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

