# 风格锚点 API 深度测试报告

**测试时间**: 2025-12-29T09:08:31.412813
**API 地址**: `http://127.0.0.1:8765/api/style-anchor`

## 📊 测试摘要

| 指标 | 值 |
|------|-----|
| 总测试数 | 11 |
| 通过 | 11 |
| 失败 | 0 |
| 跳过 | 0 |
| 通过率 | 100.0% |

## 📋 测试详情

### ✅ 检查依赖项

**端点**: `GET /dependencies`
**描述**: 验证项目是否有足够的数据来生成风格锚点
**状态码**: 200
**响应时间**: 15ms

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | 200 | 200 |
| 返回success=true | ✅ | True | True |
| 包含字段 'chapters_exist' | ✅ | 存在 chapters_exist | 存在 |
| 包含字段 'worldbuilding_exist' | ✅ | 存在 worldbuilding_exist | 存在 |
| 包含字段 'characters_exist' | ✅ | 存在 characters_exist | 存在 |
| 包含字段 'recommended_mode' | ✅ | 存在 recommended_mode | 存在 |
| 章节数据存在 | ✅ | True | True |
| 推荐模式为有效值 (worldbuilding/quick/auto) | ✅ | ['worldbuilding', 'quick', 'au | worldbuilding |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "依赖检查完成",
  "chapters_exist": true,
  "worldbuilding_exist": true,
  "characters_exist": true,
  "recommended_mode": "worldbuilding",
  "chapter_count": 13,
  "recommendation": "建议使用世界观模式 (process_from_worldbuilding)，数据更结构化"
}
```
</details>

### ✅ 获取风格锚点状态

**端点**: `GET /status`
**描述**: 获取风格锚点的当前状态（是否存在、文件路径等）
**状态码**: 200
**响应时间**: 3ms

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | 200 | 200 |
| 返回success=true | ✅ | - | - |
| 包含exists字段（布尔值） | ✅ | bool | bool |
| 存在时包含json_file路径 | ✅ | - | - |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "获取状态成功",
  "exists": true,
  "json_file": "/Users/m007/st_draft/规则怪谈之_1228_61/phase1_analysis/style_anchor.json",
  "md_file": "/Users/m007/st_draft/规则怪谈之_1228_61/phase1_analysis/整体风格.md",
  "in_memory": true,
  "file_size": 821,
  "modified_at": "2025-12-29T08:45:26.488530"
}
```
</details>

### ✅ 同步运行风格提取

**端点**: `POST /run/sync`
**描述**: 同步方式运行风格锚点提取，生成完整的风格锚点数据
**状态码**: 200
**响应时间**: 99654ms

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | 200 | 200 |
| 返回success=true | ✅ | - | - |
| mode字段正确 | ✅ | quick | quick |
| 生成了anchor_line | ✅ | 非空字符串 | '写实暗黑影视画风，块面塑型无勾线，哑光厚涂质感，冷暖光影切 |
| anchor_line长度在合理范围(20-80字) | ✅ | 20-80字 | 41字 |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "风格提取完成",
  "mode": "quick",
  "anchor_line": "写实暗黑影视画风，块面塑型无勾线，哑光厚涂质感，冷暖光影切换，冷灰配血红亮白强对比",
  "output_file": "/Users/m007/st_draft/规则怪谈之_1228_61/phase1_analysis/style_anchor.json"
}
```
</details>

### ✅ 获取风格锚点详情

**端点**: `GET /`
**描述**: 获取完整的风格锚点数据，验证数据结构完整性
**状态码**: 200
**响应时间**: 5ms

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | - | - |
| style_anchor包含anchor_line | ✅ | - | - |
| style_anchor包含dimensions对象 | ✅ | - | - |
| dimensions包含'main_style' | ✅ | 存在 | 存在 |
| dimensions包含'art_mother' | ✅ | 存在 | 存在 |
| dimensions包含'linework' | ✅ | 存在 | 存在 |
| dimensions包含'coloring_texture' | ✅ | 存在 | 存在 |
| dimensions包含'lighting' | ✅ | 存在 | 存在 |
| dimensions包含'color_palette' | ✅ | 存在 | 存在 |
| dimensions包含'clarity_detail' | ✅ | 存在 | 存在 |
| 包含confidence字段（0-1之间的数值） | ✅ | 0-1之间 | 0.95 |
| 包含source_scope字段 | ✅ | - | - |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "获取风格锚点成功",
  "style_anchor": {
    "anchor_line": "写实暗黑影视画风，块面塑型无勾线，哑光厚涂质感，冷暖光影切换，冷灰配血红亮白强对比",
    "dimensions": {
      "main_style": "写实暗黑影视画风",
      "art_mother": "厚涂插画",
      "linework": "块面塑型，无明确勾线",
      "coloring_texture": "哑光厚涂质感",
      "lighting": "前期白光，后期低键冷光",
      "color_palette": "冷灰搭配血红亮白，色彩强对比",
      "clarity_detail": "细致刻画神态情绪"
    },
    "confidence": 0.95,
    "source_scope": "sampled_chapters=[0, 6, 12]",
    "violations": [],
    "fix_suggestions": [
      "补充明确的题材母体，例如犯罪悬疑、暗黑奇幻等锚定创作主题；添加细节维度的描述，比如粗糙颗粒质感细节、做旧斑驳表层细节来强化写实暗黑的画面真实度"
    ]
  },
  "created_at": "2025-12-29T09:10:11.081637",
  "source": "/Users/m007/st_draft/规则怪谈之_1228_61/phase1_analysis/chapters"
}
```
</details>

### ✅ 更新锚点句

**端点**: `PUT /anchor-line`
**描述**: 更新风格锚点句，验证新旧值变更
**状态码**: 200
**响应时间**: 6ms

**请求体**:
```json
{
  "anchor_line": "赛博朋克末世风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技低生活美学"
}
```

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | - | - |
| 返回success=true | ✅ | - | - |
| old_value与之前的锚点句匹配 | ✅ | 写实暗黑影视画风，块面塑型无勾线，哑光厚涂质感，冷暖光影切换 | 写实暗黑影视画风，块面塑型无勾线，哑光厚涂质感，冷暖光影切换 |
| new_value与请求的锚点句匹配 | ✅ | 赛博朋克末世风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技 | 赛博朋克末世风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技 |
| updated_field为'anchor_line' | ✅ | - | - |
| 再次获取验证：锚点句已更新 | ✅ | 赛博朋克末世风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技 | 赛博朋克末世风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技 |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "风格锚点句已更新",
  "old_value": "写实暗黑影视画风，块面塑型无勾线，哑光厚涂质感，冷暖光影切换，冷灰配血红亮白强对比",
  "new_value": "赛博朋克末世风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技低生活美学",
  "updated_field": "anchor_line"
}
```
</details>

### ✅ 更新单个维度

**端点**: `PUT /dimension`
**描述**: 更新单个风格维度，验证变更
**状态码**: 200
**响应时间**: 10ms

**请求体**:
```json
{
  "dimension_key": "main_style",
  "dimension_value": "赛博朋克末世风格"
}
```

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | - | - |
| 返回success=true | ✅ | - | - |
| dimension_key为'main_style' | ✅ | - | - |
| old_value与之前的值匹配 | ✅ | 写实暗黑影视画风 | 写实暗黑影视画风 |
| new_value与请求值匹配 | ✅ | 赛博朋克末世风格 | 赛博朋克末世风格 |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "维度 main_style 已更新",
  "dimension_key": "main_style",
  "old_value": "写实暗黑影视画风",
  "new_value": "赛博朋克末世风格"
}
```
</details>

### ✅ 批量更新维度

**端点**: `PUT /dimensions`
**描述**: 批量更新多个风格维度，验证变更
**状态码**: 200
**响应时间**: 2ms

**请求体**:
```json
{
  "lighting": "霓虹灯光与阴暗对比",
  "color_palette": "冷蓝与霓虹粉撞色",
  "clarity_detail": "高清晰度，细节丰富"
}
```

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | - | - |
| 返回success=true | ✅ | - | - |
| updated_dimensions包含3个已更新的维度 | ✅ | 3 | 3 |
| updated_dimensions包含'lighting' | ✅ | - | - |
| updated_dimensions包含'color_palette' | ✅ | - | - |
| updated_dimensions包含'clarity_detail' | ✅ | - | - |
| dimensions['lighting']已更新为新值 | ✅ | 霓虹灯光与阴暗对比 | 霓虹灯光与阴暗对比 |
| dimensions['color_palette']已更新为新值 | ✅ | 冷蓝与霓虹粉撞色 | 冷蓝与霓虹粉撞色 |
| dimensions['clarity_detail']已更新为新值 | ✅ | 高清晰度，细节丰富 | 高清晰度，细节丰富 |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "已更新 3 个维度",
  "updated_dimensions": [
    "lighting",
    "color_palette",
    "clarity_detail"
  ],
  "dimensions": {
    "main_style": "赛博朋克末世风格",
    "art_mother": "厚涂插画",
    "linework": "块面塑型，无明确勾线",
    "coloring_texture": "哑光厚涂质感",
    "lighting": "霓虹灯光与阴暗对比",
    "color_palette": "冷蓝与霓虹粉撞色",
    "clarity_detail": "高清晰度，细节丰富"
  }
}
```
</details>

### ✅ 更新置信度

**端点**: `PUT /confidence`
**描述**: 更新风格锚点的置信度，验证数值变更
**状态码**: 200
**响应时间**: 10ms

**请求体**:
```json
{
  "confidence": 0.88
}
```

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | - | - |
| 返回success=true | ✅ | - | - |
| new_value为0.88 | ✅ | 0.88 | 0.88 |
| updated_field为'confidence' | ✅ | - | - |
| 再次获取验证：置信度已更新为0.88 | ✅ | 0.88 | 0.88 |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "置信度已更新",
  "old_value": "0.95",
  "new_value": "0.88",
  "updated_field": "confidence"
}
```
</details>

### ✅ 验证风格锚点

**端点**: `POST /validate`
**描述**: 验证当前风格锚点是否符合规范
**状态码**: 200
**响应时间**: 2ms

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | - | - |
| 返回success=true | ✅ | - | - |
| 包含passed字段（布尔值） | ✅ | - | - |
| 包含violations字段（列表） | ✅ | - | - |
| 包含missing_dimensions字段（列表） | ✅ | - | - |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "验证完成",
  "passed": true,
  "violations": [],
  "missing_dimensions": [
    "main_style",
    "color",
    "detail"
  ],
  "fix_suggestions": []
}
```
</details>

### ✅ 重新生成锚点句

**端点**: `POST /regenerate`
**描述**: 基于当前维度重新生成锚点句
**状态码**: 200
**响应时间**: 6647ms

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | - | - |
| 返回success=true | ✅ | - | - |
| 返回了新的anchor_line | ✅ | - | - |
| anchor_line格式合理（20-80字） | ✅ | 20-80字 | 56字 |
| dimensions结构保持完整 | ✅ | >=7个维度 | 7个维度 |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "锚点句已重新生成",
  "style_anchor": {
    "anchor_line": "赛博朋克末世风格的厚涂插画，以块面塑型无明确勾线，哑光厚涂质感，冷蓝撞霓虹粉，霓虹灯光明暗对比，高清晰度细节丰富",
    "dimensions": {
      "main_style": "赛博朋克末世风格",
      "art_mother": "厚涂插画",
      "linework": "块面塑型，无明确勾线",
      "coloring_texture": "哑光厚涂质感",
      "lighting": "霓虹灯光与阴暗对比",
      "color_palette": "冷蓝与霓虹粉撞色",
      "clarity_detail": "高清晰度，细节丰富"
    },
    "confidence": 0.88,
    "source_scope": "sampled_chapters=[0, 6, 12]",
    "violations": [],
    "fix_suggestions": [
      "补充明确的题材母体，例如犯罪悬疑、暗黑奇幻等锚定创作主题；添加细节维度的描述，比如粗糙颗粒质感细节、做旧斑驳表层细节来强化写实暗黑的画面真实度"
    ]
  },
  "created_at": "2025-12-29T09:10:17.772096",
  "source": "regenerate"
}
```
</details>

### ✅ 异步运行风格提取

**端点**: `POST /run`
**描述**: 测试异步任务创建接口
**状态码**: 200
**响应时间**: 168ms

**断言结果**:

| 断言 | 结果 | 期望 | 实际 |
|------|------|------|------|
| HTTP状态码为200 | ✅ | - | - |
| 返回success=true | ✅ | - | - |
| 返回了task_id | ✅ | - | - |
| task_type为'style_anchor' | ✅ | - | - |

<details>
<summary>响应体</summary>

```json
{
  "success": true,
  "message": "风格提取任务已创建",
  "task_id": "task_fd5c84096161",
  "task_type": "style_anchor"
}
```
</details>

## 🎯 结论

✅ **所有测试通过！** 风格锚点API功能完整，输入输出符合预期。