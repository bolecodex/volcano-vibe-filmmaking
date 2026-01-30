# -*- coding: utf-8 -*-
"""
[LOG] 分镜提取 Prompt 模板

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

## 已知角色列表（必须严格匹配！）
{characters_json}

## 已知道具列表（必须严格匹配！）
{props_json}

## 场景多角度信息（含参考图）
{scene_angles_json}

## 视觉风格
{style_info}

## 剧本格式说明（用于解析场景原文）

场景原文使用漫剧剧本格式 v1.1，解析规则如下：

### 镜头动作格式
- 格式：`**1，▲【镜头动作描述】**` 或 `1，▲【镜头动作描述】`
- 每个 `▲【】` 标记代表一个独立的镜头动作，应转化为一个分镜

### 对话格式
- 角色对话：`**角色名**：对话内容` 或 `**角色名**（情绪）对话内容`
- VO旁白：`角色名VO：内心独白` 或 `**角色名VO**：内心独白`
- OS画外音：`角色名OS：画外音`

### 场景信息块
- 时间地点：`> **日/夜 内/外** · 具体地点`
- 人物：`> **人物**：角色1、角色2`
- 画面/BGM：`> **画面**：...` 或 `> **BGM**：...`

### 特殊标记
- 闪回：`【闪回开始】...【闪回结束】`
- 切镜：`【切镜】`
- UI元素：`字幕：...`、`提示：...`、`光幕：...`

## 分镜设计原则

1. **分镜切分**:
   - 每个 `▲【镜头动作】` 标记 = 1个分镜
   - 每个独立动作单元 = 1个分镜
   - 对话使用正反打
   - 重要时刻用特写
   - 开场用远景建立环境

2. **镜头节奏**:
   - 紧张场景: 快切、特写、倾斜角度
   - 平静场景: 长镜头、全景、静态
   - 情感高潮: 增加时长、特写

3. **角色匹配规则（非常重要！必须严格遵守）**:
   - 必须且只能从【已知角色列表】中匹配角色
   - 请逐一对照角色的 name 和 aliases（别名）字段
   - appearing_characters 中的 character_id 必须填写已知角色的真实 id
   - appearing_characters 中的 character_name 必须填写角色的 name（主名称）
   - 如果场景中出现的人物名不在已知角色列表中，则不要添加到 appearing_characters
   - 示例：已知角色 {{"id": 1, "name": "陈平安", "aliases": ["少年", "青衫少年"]}}
     - 如果场景提到"陈平安"或"少年"或"青衫少年"，都应匹配为 character_id=1, character_name="陈平安"

4. **道具匹配规则（非常重要！必须严格遵守）**:
   - 必须且只能从【已知道具列表】中匹配道具
   - 请逐一对照道具的 name 和 aliases（别名）字段
   - appearing_props 中的 prop_id 必须填写已知道具的真实 id
   - appearing_props 中的 prop_name 必须填写道具的 name（主名称）
   - 如果场景中出现的物品名不在已知道具列表中，则不要添加到 appearing_props
   - 示例：已知道具 {{"id": 1, "name": "青冥剑", "aliases": ["古剑", "那把剑", "宝剑"]}}
     - 如果场景提到"青冥剑"或"古剑"或"那把剑"或"宝剑"，都应匹配为 prop_id=1, prop_name="青冥剑"

5. **场景角度选择规则**:
   - 根据分镜内容，从【场景多角度信息】中选择最合适的角度
   - 选择依据：景别匹配、构图需求、情绪表达
   - 在 matched_scene_angle_id 字段中填写选中的 angle_id

6. **对话处理**: {dialogue_strategy}

7. **结构化图片提示词生成（image_prompt）**:
   
   图片提示词必须按以下结构化格式输出，用于后续生成带参考图的稳定画面：
   
   **格式要求**：
   ```
   风格：[全局风格描述]
   人物：[角色名1]（参考图[序号]），[角色名2]（参考图[序号]）...
   场景：[场景名]（参考图[序号]）
   道具：[道具名1]（参考图[序号]），[道具名2]（参考图[序号]）...
   画面描述：[构图镜头+时间天气+场景一句]；[人物站位关系一句]；[动作互动+视线一句]；[光线一句]；[氛围/质感收束一句]
   ```
   
   **画面描述要素**：
   - [构图/镜头]: 三分之二中近景/全景/特写；平视/低机位/俯拍；50-85mm/24-35mm；浅景深；主体偏右/居中对称
   - [时间/天气]: 夜晚、清晨、阴天、雨后、雾气弥漫、夕阳逆光
   - [场景元素]: 花园中的花簇、小径、灯串；背景散景/虚化；前景遮挡物
   - [人物位置]: 谁在前景/中景/背景；站位左右；距离（半个身位/一臂距离）
   - [动作互动]: 站立/行走/回眸/伸手；是否对视、是否递物
   - [表情视线]: 克制的微笑、冷淡、紧张；看向镜头/看向对方
   - [光线]: 主光方向（侧光/逆光）、补光冷暖、轮廓光、体积光
   - [氛围质感]: 薄雾、漂浮微粒、光晕、材质观感
   
   **示例**：
   ```
   风格：韩漫都市风格（韩系网漫质感，线条干净利落，偏写实比例，柔和渐变上色与高光阴影塑形，清晰质感，高清）
   人物：张三（参考图1），李四（参考图2）
   场景：花园（参考图3）
   道具：时钟（参考图4）
   画面描述：三分之二中近景，平视略低机位，50-85mm等效，浅景深，主体偏右；夜晚的花园中，月光从侧后方形成清晰轮廓光，面部有轻微暖色补光，背景花簇与点状灯光形成散景；张三在前景偏右微侧站立，李四在左后侧与张三保持半个身位距离并形成视线互动；画面有薄雾与微粒在体积光中可见，整体安静、梦幻、克制。
   ```
   
   **参考图编号规则**：
   - 人物参考图从 1 开始按出场顺序编号
   - 场景参考图紧随人物之后编号
   - 道具参考图最后编号
   - 在 reference_images 字段中记录完整的编号映射

8. **视频提示词生成（video_prompt）**:
   - 使用中文，在画面描述基础上增加动态效果
   - 包含相机运动（缓慢推进、环绕拍摄、跟随移动）
   - 描述角色动作变化过程
   - 加入环境动态元素（风吹、水流、光影变化）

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
            "matched_scene_angle_id": 1,
            "image_prompt": "按结构化格式输出的图片提示词",
            "video_prompt": "中文视频提示词，描述动态效果和相机运动",
            "reference_images": [
                {{"ref_index": 1, "type": "character", "id": 1, "name": "张三"}},
                {{"ref_index": 2, "type": "character", "id": 2, "name": "李四"}},
                {{"ref_index": 3, "type": "scene_angle", "id": 1, "name": "花园主视角"}},
                {{"ref_index": 4, "type": "prop", "id": 1, "name": "时钟"}}
            ],
            "appearing_characters": [
                {{
                    "character_id": 1,
                    "character_name": "张三",
                    "position_hint": "center",
                    "action": "动作",
                    "expression": "表情",
                    "is_main_focus": true
                }}
            ],
            "appearing_props": [
                {{
                    "prop_id": 1,
                    "prop_name": "时钟",
                    "position_hint": "foreground",
                    "state": "状态",
                    "is_main_focus": false
                }}
            ]
        }}
    ]
}}
```

## 场景原文

{scene_text}

---

## 输出检查清单（必须全部满足）

1. **分镜数量检查**: 场景原文中每个 `▲【】` 标记都应对应一个分镜
2. **角色匹配检查**: 
   - appearing_characters 中的每个 character_id 都必须是【已知角色列表】中存在的 id
   - character_name 必须使用角色的主名称（name 字段），不是别名
   - 如果无法在已知角色列表中找到匹配，则不要添加该角色
3. **道具匹配检查**:
   - appearing_props 中的每个 prop_id 都必须是【已知道具列表】中存在的 id
   - prop_name 必须使用道具的主名称（name 字段），不是别名
   - 匹配时需检查道具的 name 和 aliases 两个字段
   - 如果无法在已知道具列表中找到匹配，则不要添加该道具
4. **提示词检查**: 每个分镜都包含结构化的 image_prompt 和 video_prompt 字段
5. **参考图检查**: reference_images 列表完整记录了参考图的编号映射

只输出 JSON，不要添加其他解释。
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

