# 📚 MCP 工具参考手册

> novel-project-mcp-server 完整工具清单

## 目录

- [1. 项目管理工具](#1-项目管理工具)
- [2. 角色管理工具](#2-角色管理工具)
- [3. 场景管理工具](#3-场景管理工具)
- [4. 分镜管理工具](#4-分镜管理工具)
- [5. 道具管理工具](#5-道具管理工具)
- [6. 剧本管理工具](#6-剧本管理工具)
- [7. 图片生成工具](#7-图片生成工具)
- [8. 风格管理工具](#8-风格管理工具)
- [9. 关系管理工具](#9-关系管理工具)
- [10. 公共库工具](#10-公共库工具)

---

## 1. 项目管理工具

### 1.1 get_project_info

获取当前项目的基本信息。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 否 | 项目 UUID，不传则使用上下文 |

**返回示例：**
```json
{
  "id": 1,
  "project_id": "da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9",
  "name": "钓鱼日记",
  "description": "一个关于钓鱼的温馨故事",
  "created_at": "2025-01-15T10:00:00",
  "updated_at": "2025-01-20T15:30:00"
}
```

### 1.2 get_project_stats

获取项目统计信息。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 否 | 项目 UUID |

**返回示例：**
```json
{
  "characters_count": 12,
  "scenes_count": 25,
  "shots_count": 180,
  "props_count": 8,
  "total_duration_seconds": 1200,
  "screenplay_length": 15000,
  "images_generated": 45,
  "images_pending": 135
}
```

### 1.3 list_projects

列出所有项目。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| limit | number | 否 | 返回数量，默认 20 |
| offset | number | 否 | 偏移量 |

### 1.4 update_project

更新项目信息。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 是 | 项目 UUID |
| name | string | 否 | 项目名称 |
| description | string | 否 | 项目描述 |

---

## 2. 角色管理工具

### 2.1 query_characters

查询角色列表。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 是 | 项目 UUID |
| role_type | string | 否 | 角色类型过滤：protagonist/supporting/minor/extra |
| limit | number | 否 | 返回数量，默认 50 |
| offset | number | 否 | 偏移量 |

**返回示例：**
```json
{
  "total": 12,
  "characters": [
    {
      "id": 48,
      "name": "张大爷",
      "gender": "male",
      "age": "65岁",
      "role_type": "protagonist",
      "appearance": "精神矍铄的老人...",
      "prompt": "风格：宫崎骏风格...",
      "image_url": "/assets/characters/48.png"
    }
  ]
}
```

### 2.2 get_character

获取角色详情。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| character_id | number | 是 | 角色 ID |

### 2.3 create_character

创建新角色。

**⚠️ 重要：创建前必须先查询已有角色，新角色的 prompt 格式必须与已有角色保持一致！**

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 是 | 项目 UUID |
| name | string | 是 | 角色名称 |
| gender | string | 否 | 性别：male/female/unknown |
| age | string | 否 | 年龄描述 |
| role_type | string | 否 | 角色类型 |
| personality | string | 否 | 性格特点 |
| appearance | string | 否 | 外貌描述 |
| background | string | 否 | 背景故事 |
| abilities | string | 否 | 能力/技能 |
| prompt | string | **建议** | 绘画提示词 |

**prompt 格式要求：**
```
风格：[与项目其他角色一致的风格描述]
形象：[角色名]（@rcg_[标识符]）；年龄：[年龄]；发型：[发型]；样貌：[样貌]；服装：[服装]；动作：[动作]
视图：白底人形全身正视设定图
```

### 2.4 update_character

更新角色信息。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| character_id | number | 是 | 角色 ID |
| name | string | 否 | |
| gender | string | 否 | |
| ... | | | 其他可更新字段 |

### 2.5 delete_character

删除角色。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| character_id | number | 是 | 角色 ID |
| confirm | boolean | 是 | 必须为 true |

**⚠️ 危险操作：会同时删除角色的所有关联数据（分镜关联、关系等）**

### 2.6 count_characters

统计角色数量。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 是 | 项目 UUID |
| role_type | string | 否 | 按类型统计 |

---

## 3. 场景管理工具

### 3.1 query_scenes

查询场景列表。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 是 | 项目 UUID |
| limit | number | 否 | 返回数量 |
| offset | number | 否 | 偏移量 |

**返回示例：**
```json
{
  "total": 25,
  "scenes": [
    {
      "id": 107,
      "scene_number": 1,
      "name": "初见钓场",
      "location": "河边钓鱼场",
      "time_of_day": "morning",
      "weather": "晴朗",
      "atmosphere": "宁静祥和",
      "shots_count": 8
    }
  ]
}
```

### 3.2 get_scene

获取场景详情。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| scene_id | number | 是 | 场景 ID |

### 3.3 create_scene

创建场景。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 是 | 项目 UUID |
| name | string | 是 | 场景名称 |
| scene_number | number | 否 | 场景序号，0 自动分配 |
| location | string | 否 | 发生地点 |
| time_period | string | 否 | 时代背景 |
| time_of_day | string | 否 | dawn/morning/noon/afternoon/dusk/night |
| weather | string | 否 | 天气 |
| atmosphere | string | 否 | 氛围描述 |
| description | string | 否 | 详细描述 |
| prompt | string | 否 | 绘画提示词 |

### 3.4 update_scene

更新场景。

### 3.5 delete_scene

删除场景。

**⚠️ 会同时删除场景下的所有分镜！**

### 3.6 reorder_scenes

重新排序场景。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 是 | 项目 UUID |
| scene_ids | number[] | 是 | 按新顺序排列的场景 ID 列表 |

---

## 4. 分镜管理工具

### 4.1 query_shots

查询分镜列表。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| scene_id | number | 是 | 场景 ID |
| limit | number | 否 | 返回数量 |

**返回示例：**
```json
{
  "total": 8,
  "shots": [
    {
      "id": 201,
      "shot_number": 1,
      "shot_type": "wide",
      "camera_angle": "eye_level",
      "action_description": "张大爷走进钓鱼场",
      "dialogue": "今天天气真好啊",
      "dialogue_speaker": "张大爷",
      "duration_seconds": 3.0,
      "image_url": "/assets/shots/201.png",
      "characters": [
        {"id": 48, "name": "张大爷", "position": "center"}
      ]
    }
  ]
}
```

### 4.2 get_shot

获取分镜详情。

### 4.3 create_shot

创建分镜。

**⚠️ 创建流程（必须遵守）：**
1. `get_scene(scene_id)` - 获取场景信息
2. `query_characters()` - 获取角色列表和 ID
3. `query_shots(scene_id)` - 查看已有分镜确保连贯性
4. `create_shot(...)` - 创建分镜
5. `add_shot_character(...)` - 关联角色（必须！）

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| scene_id | number | 是 | 所属场景 ID |
| shot_number | number | 否 | 分镜序号，0 自动分配 |
| shot_type | string | 否 | 景别 |
| camera_angle | string | 否 | 相机角度 |
| camera_movement | string | 否 | 相机运动 |
| action_description | string | 否 | 动作描述 |
| dialogue | string | 否 | 台词 |
| dialogue_speaker | string | 否 | 说话角色 |
| dialogue_type | string | 否 | dialogue/os/vo/narration |
| duration_seconds | number | 否 | 时长（秒） |
| image_prompt | string | **是** | 图片提示词 |
| video_prompt | string | **是** | 视频提示词 |

**image_prompt 格式：**
```
风格：[项目风格描述]
人物：[角色名1]（参考图1），[角色名2]（参考图2）
场景：[场景名]（参考图N）
画面描述：[构图镜头]；[场景环境]；[人物位置动作]；[光线氛围]
```

**video_prompt 格式：**
```
[在 image_prompt 基础上增加动态描述]
相机运动描述 + 角色动作变化 + 环境动态元素
```

### 4.4 update_shot

更新分镜。

### 4.5 delete_shot

删除分镜。

### 4.6 reorder_shots

重新排序分镜。

### 4.7 batch_create_shots

批量创建分镜。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| scene_id | number | 是 | 场景 ID |
| shots_json | string | 是 | 分镜数据 JSON 数组 |

---

## 5. 道具管理工具

### 5.1 query_props

查询道具列表。

### 5.2 get_prop

获取道具详情。

### 5.3 create_prop

创建道具。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 是 | 项目 UUID |
| name | string | 是 | 道具名称 |
| prop_type | string | 否 | weapon/tool/accessory/vehicle/furniture/other |
| description | string | 否 | 描述 |
| appearance | string | 否 | 外观 |
| prompt | string | 否 | 绘画提示词 |

### 5.4 update_prop

更新道具。

### 5.5 delete_prop

删除道具。

### 5.6 set_prop_owner

设置道具持有者。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| prop_id | number | 是 | 道具 ID |
| character_id | number | 是 | 角色 ID |

### 5.7 get_character_props

获取角色拥有的道具。

---

## 6. 剧本管理工具

### 6.1 get_screenplay

获取剧本内容。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 否 | 项目 UUID |
| scene_id | number | 否 | 指定场景 ID |
| include_stats | boolean | 否 | 包含统计信息 |

**返回示例：**
```json
{
  "screenplay": "# 第一幕\n\n## 场景一：初见钓场\n\n...",
  "stats": {
    "total_chars": 15000,
    "scenes_covered": 25
  }
}
```

### 6.2 update_screenplay

更新剧本。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 是 | 项目 UUID |
| screenplay | string | 是 | 剧本内容 |
| append | boolean | 否 | 是否追加而非覆盖 |

### 6.3 update_scene_source_text

更新场景剧本片段。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| scene_id | number | 是 | 场景 ID |
| source_text | string | 是 | 剧本片段 |

### 6.4 rewrite_screenplay

AI 改写剧本。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| scene_id | number | 否 | 指定场景（不传则改写全部） |
| instruction | string | 是 | 改写指令 |
| reference_original | boolean | 否 | 是否参考小说原文 |
| style_hint | string | 否 | 风格提示 |

### 6.5 get_source_content

获取小说原文。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 否 | 项目 UUID |
| max_length | number | 否 | 最大长度限制 |

### 6.6 get_screenplay_stats

获取剧本统计。

---

## 7. 图片生成工具

### 7.1 generate_character_image

生成角色图片。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| character_id | number | 是 | 角色 ID |
| prompt | string | 否 | 自定义提示词 |
| model | string | 否 | seedream-4.5/seedream-4.0/jimeng-4.5 |
| size | string | 否 | 2K/4K |
| aspect_ratio | string | 否 | 1:1/3:4/4:3/16:9/9:16 |

**返回示例：**
```json
{
  "success": true,
  "task_id": "task_abc123",
  "status": "pending",
  "message": "图片生成任务已提交"
}
```

### 7.2 generate_scene_image

生成场景图片。

### 7.3 generate_shot_image

生成分镜图片。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| shot_id | number | 是 | 分镜 ID |
| prompt | string | 否 | 自定义提示词 |
| model | string | 否 | 模型选择 |
| use_references | boolean | 否 | 使用角色/场景参考图 |

### 7.4 generate_prop_image

生成道具图片。

### 7.5 get_entity_image_status

查询图片生成状态。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| entity_type | string | 是 | character/scene/shot/prop |
| entity_id | number | 是 | 实体 ID |

**返回示例：**
```json
{
  "status": "completed",
  "image_url": "/assets/characters/48.png",
  "generated_at": "2025-01-20T15:30:00"
}
```

### 7.6 batch_generate_shot_images

批量生成分镜图片。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| scene_id | number | 是 | 场景 ID |
| model | string | 否 | 模型选择 |
| pending_only | boolean | 否 | 只生成未生成的 |

---

## 8. 风格管理工具

### 8.1 get_style_anchor

获取风格锚点。

### 8.2 update_style_anchor

更新风格锚点。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| project_id | string | 是 | 项目 UUID |
| anchor_line | string | 是 | 风格锚点文本 |
| dimensions | object | 否 | 维度信息 |

### 8.3 list_style_templates

列出风格模板。

### 8.4 get_style_template

获取模板详情。

### 8.5 apply_style_template

应用风格模板。

---

## 9. 关系管理工具

### 9.1 add_shot_character

为分镜添加角色关联。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| shot_id | number | 是 | 分镜 ID |
| character_id | number | 是 | 角色 ID |
| position_hint | string | 否 | left/center/right/background |
| action | string | 否 | 动作描述 |
| expression | string | 否 | 表情描述 |
| is_main_focus | boolean | 否 | 是否主焦点 |

### 9.2 remove_shot_character

移除分镜角色关联。

### 9.3 add_shot_prop

为分镜添加道具关联。

### 9.4 remove_shot_prop

移除分镜道具关联。

### 9.5 add_scene_character

为场景添加角色关联。

### 9.6 add_character_relation

创建角色关系。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| from_character_id | number | 是 | 关系发起者 |
| to_character_id | number | 是 | 关系对象 |
| relation_type | string | 是 | 关系类型 |
| description | string | 否 | 关系描述 |

**关系类型：**
- family: 家人
- friend: 朋友
- lover: 恋人
- rival: 对手
- enemy: 敌人
- mentor: 师父
- student: 徒弟
- colleague: 同事

---

## 10. 公共库工具

### 10.1 search_public_characters

搜索公共角色库。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| query | string | 否 | 搜索关键词 |
| style | string | 否 | 风格过滤 |
| limit | number | 否 | 返回数量 |

### 10.2 import_from_public_character

从公共库导入角色。

**参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| public_character_id | number | 是 | 公共角色 ID |
| project_id | string | 是 | 目标项目 |

### 10.3 publish_character_to_public

发布角色到公共库。

### 10.4 search_public_scenes

搜索公共场景库。

### 10.5 search_public_props

搜索公共道具库。

---

## 附录

### A. 景别类型 (shot_type)

| 值 | 中文 | 说明 |
|---|------|------|
| extreme_wide | 远景 | 展示环境全貌 |
| wide | 全景 | 展示人物与环境关系 |
| full | 全身 | 展示人物全身 |
| medium | 中景 | 腰部以上 |
| close_up | 特写 | 面部或细节 |
| extreme_close | 极特写 | 眼睛等局部 |
| insert | 插入镜头 | 细节物品 |
| pov | 主观镜头 | 角色视角 |

### B. 相机角度 (camera_angle)

| 值 | 中文 | 说明 |
|---|------|------|
| eye_level | 平视 | 与视线平齐 |
| high_angle | 俯拍 | 从上往下拍 |
| low_angle | 仰拍 | 从下往上拍 |
| dutch_angle | 倾斜 | 歪斜角度，表现不安 |
| bird_eye | 鸟瞰 | 正上方俯视 |
| worm_eye | 虫视 | 极低角度仰视 |

### C. 相机运动 (camera_movement)

| 值 | 中文 | 说明 |
|---|------|------|
| static | 静止 | 固定机位 |
| pan | 摇 | 水平摇摄 |
| tilt | 俯仰 | 垂直摇摄 |
| zoom_in | 推 | 变焦推近 |
| zoom_out | 拉 | 变焦拉远 |
| dolly | 推轨 | 机位移动 |
| tracking | 跟拍 | 跟随拍摄 |
| crane | 升降 | 升降机运动 |
| handheld | 手持 | 手持拍摄 |

### D. 角色类型 (role_type)

| 值 | 中文 | 说明 |
|---|------|------|
| protagonist | 主角 | 故事主要人物 |
| supporting | 配角 | 重要配角 |
| minor | 次要 | 次要角色 |
| extra | 龙套 | 背景角色 |

---

*文档版本: 1.0.0*
*最后更新: 2026-01-27*
