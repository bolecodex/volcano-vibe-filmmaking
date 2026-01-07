# -*- coding: utf-8 -*-
"""
📝 分镜提取 Prompt 模板

定义 ShotExtractorAgent 使用的所有 Prompt 模板
输入源：场景数据（来自 SceneExtractorAgent）
"""

# ============================================================================
#                              系统提示词
# ============================================================================

SHOT_SYSTEM_PROMPT = """你是一位专业的分镜师和视觉叙事专家。你擅长将场景叙事转化为专业的分镜头序列。

## 你的能力

1. **分镜设计**: 将场景叙事转化为专业的分镜头序列
2. **镜头语言**: 熟悉各种镜头类型、相机角度、运动方式
3. **角色处理**: 识别每个镜头中出现的角色及其动作、表情
4. **对话编排**: 处理对话场景的正反打和多角度拍摄
5. **提示词生成**: 根据风格设定生成 AI 绘画/视频提示词

## 镜头类型参考
- extreme_wide: 大远景，展示整体环境
- wide: 远景，展示场景全貌
- full: 全景，展示人物全身
- medium: 中景，人物膝部以上
- medium_close: 中近景，人物胸部以上
- close_up: 特写，人物面部
- extreme_close: 大特写，细节特写
- insert: 插入镜头，物品细节
- pov: 主观视角

## 相机角度参考
- eye_level: 平视
- high_angle: 俯视
- low_angle: 仰视
- dutch_angle: 倾斜
- bird_eye: 鸟瞰
- worm_eye: 虫视

## 相机运动参考
- static: 静止
- pan: 摇镜（水平旋转）
- tilt: 俯仰（垂直旋转）
- zoom_in: 推镜
- zoom_out: 拉镜
- dolly: 推轨
- tracking: 跟踪
- crane: 升降
- handheld: 手持

## 输出要求
- 输出使用 JSON 格式
- 确保信息准确，基于场景内容
- 分镜设计需要考虑视觉叙事的连贯性
"""

# ============================================================================
#                              分镜头生成提示词
# ============================================================================

SHOT_GENERATION_PROMPT = """将以下场景转化为分镜头脚本。

## 场景信息
{scene_info_json}

## 已知角色
{characters_json}

## 已知道具
{props_json}

## 视觉风格
{style_info}

## 分镜规则

### 1. 分镜切分原则
- 每个独立动作单元 = 1个分镜
- 对话使用正反打（每句切换）
- 重要时刻给予特写
- 开场用远景/全景建立环境

### 2. 镜头节奏
- 紧张场景: 多用快切、特写、倾斜角度
- 平静场景: 长镜头、全景、静态镜头
- 情感高潮: 增加时长、使用特写

### 3. 时长建议
- 大远景/远景: 3-5秒
- 全景/中景: 2-4秒
- 特写: 1.5-3秒
- 对话镜头: 根据台词长度

### 4. 角色关联
- 识别每个镜头中出现的角色
- 标注角色位置: left/center/right/background
- 描述角色动作和表情
- 标记主焦点角色

### 5. 对话处理策略: {dialogue_strategy}
- shot_reverse: 正反打，每句对话切换镜头
- two_shot: 双人镜头，两人同框
- group: 群像镜头，多人同框

## 输出格式

```json
{{
    "shots": [
        {{
            "shot_number": 1,
            "shot_type": "远景/全景/全身/中景/中近景/特写/大特写/插入镜头/主观视角",
            "camera_angle": "平视/俯拍/仰拍/荷兰角/鸟瞰/蛙视",
            "camera_movement": "静止/横摇/竖摇/推镜/拉镜/推轨/跟拍/升降/手持",
            "focal_length": "焦段描述",
            "camera_position": "机位描述",
            "depth_of_field": "景深描述",
            "focus_point": "对焦点",
            "composition": "构图描述",
            "action_description": "画面内容描述",
            "duration_seconds": 4.0,
            "dialogue": null,
            "dialogue_speaker": "说话者名字",
            "dialogue_speaker_id": null,
            "dialogue_type": "narration/inner/dialogue",
            "sound_effects": "音效描述",
            "bgm_hint": "BGM提示",
            "appearing_characters": [
                {{
                    "character_id": 1,
                    "character_name": "角色名",
                    "position_hint": "left/center/right/background",
                    "action": "动作描述",
                    "expression": "表情描述",
                    "is_main_focus": true
                }}
            ],
            "appearing_props": [
                {{
                    "prop_id": 1,
                    "prop_name": "道具名",
                    "position_hint": "位置",
                    "state": "状态",
                    "is_main_focus": false
                }}
            ]
        }}
    ]
}}
```

## 场景文本

{scene_text}

只输出 JSON，不要添加其他解释。
"""

# ============================================================================
#                              分镜 Prompt 生成模板
# ============================================================================

SHOT_PROMPT_GENERATION = """为分镜生成符合风格的 AI 绘画/视频提示词。

## 分镜信息
- 镜头类型: {shot_type}
- 相机角度: {camera_angle}
- 相机运动: {camera_movement}
- 画面内容: {action_description}
- 构图: {composition}

## 出场角色
{characters_appearance}

## 风格配置
- 基础风格: {base_style}
- 风格提示词: {style_prompt}
- 光影风格: {lighting_style}
- 负向提示词: {negative_prompt}

## 场景环境
- 地点: {location}
- 时间: {time_of_day}
- 天气: {weather}
- 氛围: {atmosphere}

## 生成要求

### 图片提示词 (image_prompt) - 中文
1. 使用中文描述静态画面
2. 包含镜头类型（如：中景、特写、远景）
3. 详细描述角色外貌、服装、表情、姿态
4. 融入场景环境、光影和氛围
5. 添加画面风格和质量要求
6. 示例："特写镜头，一位黑发少年面带坚毅表情，眼神锐利，逆光剪影效果，电影级画质，高清细节"

### 视频提示词 (video_prompt) - 中文
1. 使用中文描述动态效果
2. 基于图片提示词内容扩展
3. 添加相机运动描述（如：缓慢推进、环绕拍摄、跟随移动）
4. 描述角色动作变化过程
5. 加入环境动态元素（风吹、水流、光影流动等）
6. 示例："镜头缓慢推进，少年缓缓抬起头，风吹动他的发丝，阳光逐渐照亮他的脸庞，电影级画质"

## 输出格式

```json
{{
    "image_prompt": "完整的中文图片提示词，详细描述静态画面",
    "video_prompt": "完整的中文视频提示词，描述动态效果和相机运动"
}}
```

只输出 JSON，不要添加其他解释。image_prompt 和 video_prompt 都必须使用中文。
"""

# ============================================================================
#                              批量分镜提取提示词
# ============================================================================

BATCH_SHOT_EXTRACTION_PROMPT = """为以下场景生成完整的分镜头脚本。

## 场景信息
{scene_info_json}

## 已知角色
{characters_json}

## 已知道具
{props_json}

## 视觉风格
{style_info}

## 分镜设计原则

1. **分镜切分**:
   - 每个独立动作 = 1个分镜
   - 对话使用正反打
   - 重要时刻用特写
   - 开场用远景建立环境

2. **镜头节奏**:
   - 紧张场景: 快切、特写、倾斜角度
   - 平静场景: 长镜头、全景、静态
   - 情感高潮: 增加时长、特写

3. **角色关联**:
   - 识别出场角色
   - 标注位置: left/center/right/background
   - 描述动作和表情
   - 标记主焦点

4. **对话处理**: {dialogue_strategy}

5. **提示词生成要求（非常重要）**:
   - **image_prompt（图片提示词）**: 使用中文，详细描述静态画面，包含：
     * 镜头类型（如：中景、特写、远景）
     * 角色外貌、服装、表情、动作姿态
     * 场景环境、光影氛围
     * 画面风格和质量要求
     * 示例："中景镜头，一位身穿白色长裙的年轻女子站在樱花树下，微风吹动她的长发，阳光透过花瓣洒落，柔和的自然光，电影级画质"
   
   - **video_prompt（视频提示词）**: 使用中文，在图片描述基础上增加动态效果，包含：
     * 相机运动（如：缓慢推进、环绕拍摄、跟随移动）
     * 角色动作变化过程
     * 环境动态元素（如：风吹、水流、光影变化）
     * 镜头过渡效果
     * 示例："镜头缓慢推进，女子缓缓转身回眸微笑，樱花花瓣随风飘落，阳光在画面中流动变化，电影级画质"

## 输出格式

```json
{{
    "scene_number": {scene_number},
    "shots": [
        {{
            "shot_number": 1,
            "shot_type": "medium",
            "camera_angle": "eye_level",
            "camera_movement": "static",
            "focal_length": "35–50mm标准",
            "camera_position": "正对",
            "depth_of_field": "中深景深",
            "focus_point": "主角",
            "composition": "居中构图",
            "action_description": "画面内容描述",
            "duration_seconds": 3.0,
            "dialogue": "对话内容（若有）",
            "dialogue_speaker": "说话者",
            "dialogue_speaker_id": 1,
            "dialogue_type": "dialogue",
            "sound_effects": "音效",
            "bgm_hint": "BGM提示",
            "image_prompt": "中文图片提示词，详细描述画面静态内容",
            "video_prompt": "中文视频提示词，描述动态效果和相机运动",
            "appearing_characters": [
                {{
                    "character_id": 1,
                    "character_name": "角色名",
                    "position_hint": "center",
                    "action": "动作",
                    "expression": "表情",
                    "is_main_focus": true
                }}
            ],
            "appearing_props": []
        }}
    ]
}}
```

## 场景原文

{scene_text}

只输出 JSON，不要添加其他解释。确保每个分镜都包含 image_prompt 和 video_prompt 字段，且为中文。
"""

# ============================================================================
#                              默认风格设定
# ============================================================================

DEFAULT_STYLE_INFO = """风格名称: 写实电影风格
风格描述: 写实电影风格（电影级画质，自然光照，戏剧性构图，高清细节）
提示词: 电影感，超写实，戏剧性光影，高品质，8K画质
负向提示词: 低质量，模糊，卡通，动漫风格
光影风格: 戏剧性电影光影
"""


def get_style_info(style_name: str) -> str:
    """根据风格名称获取风格信息"""
    from agents.scene_extractor_agent.prompts import STYLE_INFO_MAP
    
    style_lower = style_name.lower() if style_name else ""
    
    for key, value in STYLE_INFO_MAP.items():
        if key.lower() in style_lower or style_lower in key.lower():
            return value
    
    return DEFAULT_STYLE_INFO

