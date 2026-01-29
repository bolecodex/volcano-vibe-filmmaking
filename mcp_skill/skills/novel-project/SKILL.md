---
name: novel-project
description: 小说转动漫项目管理技能。当用户需要管理小说项目、查询项目数据、操作角色/场景/分镜时使用。适用于项目创建、数据查询、基础 CRUD 操作等场景。
---

# 小说转动漫项目管理

本技能指导如何使用 MCP 工具管理小说转动漫项目的各类数据。

## 前置条件

确保以下条件满足：
1. MCP 服务器 `novel-project` 已连接
2. 已设置项目上下文（project_id）

## 核心操作指南

### 1. 项目信息查询

```
场景: 用户询问项目信息、统计数据
工具: get_project_info, get_project_stats

执行顺序:
1. get_project_info() - 获取基本信息
2. get_project_stats() - 获取统计数据

返回格式:
📖 项目: [项目名称]
📊 统计:
  - 角色: X 个
  - 场景: X 个
  - 分镜: X 个
  - 道具: X 个
```

### 2. 角色管理

#### 2.1 查询角色

```
场景: 用户询问有哪些角色、角色列表
工具: query_characters, count_characters

执行:
→ query_characters(project_id, limit=50)

返回格式:
🎭 项目共有 X 个角色:

主角 (protagonist):
  - [角色名] (ID: X) - [简短描述]

配角 (supporting):
  - [角色名] (ID: X) - [简短描述]
```

#### 2.2 创建角色

**⚠️ 重要: prompt 格式一致性规则**

创建角色前必须遵循以下流程:

```
Step 1: 查询已有角色
→ query_characters(project_id, limit=5)
→ 重点关注返回的角色的 prompt 字段格式

Step 2: 复制 prompt 格式
→ 从已有角色中选择一个 prompt 作为格式模板
→ 完全保留格式结构（风格/形象/视图等标签）
→ 只替换具体的角色描述内容

Step 3: 创建角色
→ create_character(
    project_id=项目ID,
    name=角色名,
    prompt=复制格式后的提示词,
    ...其他字段
  )
```

**prompt 格式模板 (必须遵循):**

```
风格：[与项目已有角色完全一致的风格描述]
形象：[角色名]（@rcg_[标识符]）；年龄：[年龄]；发型：[发型]；样貌：[样貌]；服装：[服装]；动作：[动作]
视图：白底人形全身正视设定图
```

❌ **禁止行为:**
- 不查看已有角色就创建
- 使用与已有角色不同的 prompt 格式
- 使用英文或其他语言风格的 prompt

### 3. 场景管理

#### 3.1 查询场景

```
场景: 用户询问有哪些场景
工具: query_scenes

执行:
→ query_scenes(project_id)

返回格式:
🎬 项目共有 X 个场景:

1. [场景名] (ID: X)
   📍 地点: [location]
   🕐 时间: [time_of_day]
   🎞️ 分镜数: X
```

#### 3.2 创建场景

```
工具: create_scene

参数指南:
- name: 场景名称（必填）
- location: 地点描述
- time_of_day: dawn/morning/noon/afternoon/dusk/night
- weather: 天气描述
- atmosphere: 氛围描述
- description: 详细描述
- prompt: 绘画提示词（建议填写）
```

### 4. 分镜管理

#### 4.1 查询分镜

```
场景: 用户询问某场景的分镜
工具: query_shots

执行:
→ query_shots(scene_id=场景ID)

返回格式:
🎞️ 场景「[场景名]」共有 X 个分镜:

#1 [景别] - [简短描述]
   🎬 动作: [action_description]
   💬 台词: [dialogue] - [speaker]
   ⏱️ 时长: X 秒

#2 ...
```

#### 4.2 创建分镜

**⚠️ 创建分镜的强制流程:**

```
Step 1: 查询场景信息
→ get_scene(scene_id)
→ 了解场景的环境、时间、氛围

Step 2: 查询项目角色
→ query_characters(project_id)
→ 获取角色 ID 列表，用于后续关联

Step 3: 查询已有分镜
→ query_shots(scene_id)
→ 确保新分镜与前后分镜的连贯性
→ 检查:
  - 前一分镜的结束状态
  - 角色位置连续性
  - 镜头节奏变化

Step 4: 创建分镜
→ create_shot(
    scene_id=场景ID,
    shot_type=景别,
    camera_angle=角度,
    action_description=动作描述,
    dialogue=台词,
    dialogue_speaker=说话角色,
    duration_seconds=时长,
    image_prompt=图片提示词,  # 必填
    video_prompt=视频提示词   # 必填
  )

Step 5: 关联角色 (必须!)
→ add_shot_character(
    shot_id=新分镜ID,
    character_id=角色ID,
    position_hint=位置,
    action=动作,
    expression=表情,
    is_main_focus=是否主焦点
  )
```

**image_prompt 格式:**

```
风格：[项目风格描述]
人物：[角色名1]（参考图1），[角色名2]（参考图2）
场景：[场景名]（参考图N）
画面描述：[构图镜头]；[场景环境]；[人物位置动作]；[光线氛围]
```

**video_prompt 格式:**

```
[在 image_prompt 基础上增加动态描述]
- 相机运动: 缓慢推进/环绕/跟随等
- 角色动作: 动作变化过程
- 环境动态: 风吹/水流/光影变化等
```

### 5. 道具管理

```
查询: query_props(project_id)
创建: create_prop(project_id, name, prop_type, description, ...)
关联: set_prop_owner(prop_id, character_id)
```

## 删除操作规范

所有删除操作需要 `confirm=true` 参数:

```
删除角色: delete_character(character_id, confirm=true)
删除场景: delete_scene(scene_id, confirm=true)  # 会删除场景下所有分镜!
删除分镜: delete_shot(shot_id, confirm=true)
```

**删除前必须确认:**
1. 确认用户意图
2. 提示关联数据影响
3. 等待用户确认后再执行

## 常见问题处理

### Q: 创建角色后 prompt 格式不一致

```
解决方案:
1. 查询已有角色的 prompt 格式
2. 更新角色: update_character(character_id, prompt=正确格式的提示词)
```

### Q: 分镜没有关联角色

```
解决方案:
1. 查询角色列表获取 ID: query_characters()
2. 添加关联: add_shot_character(shot_id, character_id, ...)
```

### Q: 需要批量创建分镜

```
解决方案:
1. 准备分镜数据 JSON 数组
2. 使用批量工具: batch_create_shots(scene_id, shots_json)
3. 批量关联角色
```

## 回复格式规范

### 成功操作

```
✅ [操作描述]
   - [详细信息]
   - ID: [新建实体ID]

💡 提示: [下一步建议]
```

### 错误处理

```
❌ [操作失败]
   原因: [错误信息]

🔧 建议: [解决方案]
```

### 列表展示

```
📊 [列表标题] (共 X 项)

1. [项目名] (ID: X)
   - 属性1: 值
   - 属性2: 值

2. [项目名] (ID: X)
   ...
```
