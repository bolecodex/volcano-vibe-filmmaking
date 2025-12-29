# 风格锚点 API 测试报告

**测试时间**: 2025-12-29T08:16:41.026899
**API 地址**: `http://127.0.0.1:8765/api/style-anchor`

## 📊 测试摘要

| 指标 | 值 |
|------|-----|
| 总测试数 | 12 |
| 通过数 | 10 |
| 失败数 | 2 |
| 跳过数 | 0 |
| 通过率 | 83.3% |
| 总耗时 | 55389ms |

## 📋 测试详情

### ✅ GET `/status`

**描述**: 获取风格锚点状态
**状态码**: 200
**响应时间**: 8ms

**响应**:
```json
{
  "success": true,
  "message": "获取状态成功",
  "exists": true,
  "json_file": "/Users/m007/st_draft/规则怪谈之_1228_61/phase1_analysis/style_anchor.json",
  "md_file": "/Users/m007/st_draft/规则怪谈之_1228_61/phase1_analysis/整体风格.md",
  "in_memory": true,
  "file_size": 798,
  "modified_at": "2025-12-29T08:16:31.212019"
}
```

### ✅ GET `/`

**描述**: 获取风格锚点详情
**状态码**: 200
**响应时间**: 2ms

**响应**:
```json
{
  "success": true,
  "message": "获取风格锚点成功",
  "style_anchor": {
    "anchor_line": "以赛博朋克为主风格的现代商业插画，采用硬朗利落的清晰线稿，写实造型配平涂上色叠加肌理，冷色调霓虹灯光，细节清晰饱满",
    "dimensions": {
      "main_style": "赛博朋克",
      "art_mother": "现代商业插画风格",
      "linework": "硬朗利落的清晰线稿",
      "coloring_texture": "写实造型搭配平涂上色，叠加肌理质感",
      "lighting": "霓虹灯光",
      "color_palette": "冷色调",
      "clarity_detail": "画面细节清晰饱满"
    },
    "confidence": 0.85,
    "source_scope": "worldbuilding_data",
    "violations": [],
    "fix_suggestions": []
  },
  "created_at": "2025-12-29T08:16:31.211526",
  "source": "legacy"
}
```

### ✅ GET `/dependencies`

**描述**: 检查依赖项
**状态码**: 200
**响应时间**: 4ms

**响应**:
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

### ✅ POST `/validate`

**描述**: 验证风格锚点
**状态码**: 200
**响应时间**: 4ms

**响应**:
```json
{
  "success": true,
  "message": "验证完成",
  "passed": true,
  "violations": [],
  "missing_dimensions": [
    "color"
  ],
  "fix_suggestions": []
}
```

### ✅ PUT `/anchor-line`

**描述**: 更新锚点句
**状态码**: 200
**响应时间**: 5ms

**请求体**:
```json
{
  "anchor_line": "赛博朋克风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技低生活美学"
}
```

**响应**:
```json
{
  "success": true,
  "message": "风格锚点句已更新",
  "old_value": "以赛博朋克为主风格的现代商业插画，采用硬朗利落的清晰线稿，写实造型配平涂上色叠加肌理，冷色调霓虹灯光，细节清晰饱满",
  "new_value": "赛博朋克风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技低生活美学",
  "updated_field": "anchor_line"
}
```

### ✅ PUT `/dimension`

**描述**: 更新单个维度
**状态码**: 200
**响应时间**: 2ms

**请求体**:
```json
{
  "dimension_key": "main_style",
  "dimension_value": "写实风格"
}
```

**响应**:
```json
{
  "success": true,
  "message": "维度 main_style 已更新",
  "dimension_key": "main_style",
  "old_value": "赛博朋克",
  "new_value": "写实风格"
}
```

### ✅ PUT `/dimensions`

**描述**: 批量更新维度
**状态码**: 200
**响应时间**: 3ms

**请求体**:
```json
{
  "main_style": "赛博朋克",
  "lighting": "霓虹灯光",
  "color_palette": "冷色调"
}
```

**响应**:
```json
{
  "success": true,
  "message": "已更新 3 个维度",
  "updated_dimensions": [
    "main_style",
    "lighting",
    "color_palette"
  ],
  "dimensions": {
    "main_style": "赛博朋克",
    "art_mother": "现代商业插画风格",
    "linework": "硬朗利落的清晰线稿",
    "coloring_texture": "写实造型搭配平涂上色，叠加肌理质感",
    "lighting": "霓虹灯光",
    "color_palette": "冷色调",
    "clarity_detail": "画面细节清晰饱满"
  }
}
```

### ✅ PUT `/confidence`

**描述**: 更新置信度
**状态码**: 200
**响应时间**: 6ms

**请求体**:
```json
{
  "confidence": 0.85
}
```

**响应**:
```json
{
  "success": true,
  "message": "置信度已更新",
  "old_value": "0.85",
  "new_value": "0.85",
  "updated_field": "confidence"
}
```

### ✅ POST `/fix`

**描述**: 修正风格锚点
**状态码**: 200
**响应时间**: 19880ms

**响应**:
```json
{
  "success": true,
  "message": "锚点已修正",
  "style_anchor": {
    "anchor_line": "赛博朋克风格，硬朗清晰线稿，霓虹撞暗灰配色，平涂渐变上色，低光强化明暗，细节饱满精致",
    "dimensions": {
      "main_style": "赛博朋克",
      "art_mother": "都市科幻插画",
      "linework": "硬朗利落的清晰闭合线稿",
      "coloring_texture": "平涂结合霓虹光效渐变的细腻上色",
      "lighting": "暗调低对比布光，强化明暗反差",
      "color_palette": "霓虹粉蓝亮色搭配大面积暗灰底色",
      "clarity_detail": "画面细节清晰饱满，层次分明"
    },
    "confidence": 0.85,
    "source_scope": "worldbuilding_data",
    "violations": [],
    "fix_suggestions": [
      "补充具体画风类别，例如明确是手绘厚涂、平涂或是3D渲染风格；增加线稿相关描述，比如硬朗粗犷线稿或是无清晰线稿；补充上色细节，例如带有复古胶片颗粒感的霓虹渐变上色"
    ]
  },
  "created_at": "2025-12-29T08:17:00.938419",
  "source": "fix"
}
```

### ✅ POST `/regenerate`

**描述**: 重新生成锚点句
**状态码**: 200
**响应时间**: 5465ms

**响应**:
```json
{
  "success": true,
  "message": "锚点句已重新生成",
  "style_anchor": {
    "anchor_line": "主打赛博朋克主风格的现代商业插画，采用硬朗利落的清晰线稿，写实造型配平涂上色叠加肌理，冷调霓虹灯光，细节清晰饱满",
    "dimensions": {
      "main_style": "赛博朋克",
      "art_mother": "现代商业插画风格",
      "linework": "硬朗利落的清晰线稿",
      "coloring_texture": "写实造型搭配平涂上色，叠加肌理质感",
      "lighting": "霓虹灯光",
      "color_palette": "冷色调",
      "clarity_detail": "画面细节清晰饱满"
    },
    "confidence": 0.85,
    "source_scope": "worldbuilding_data",
    "violations": [],
    "fix_suggestions": []
  },
  "created_at": "2025-12-29T08:17:06.403297",
  "source": "regenerate"
}
```

### ❌ POST `/run`

**描述**: 异步运行风格提取
**状态码**: 500
**响应时间**: 8ms
**错误**: 创建任务失败: TaskManager.create_task() got an unexpected keyword argument 'task_func'

### ❌ POST `/run/sync`

**描述**: 同步运行风格提取
**响应时间**: 30002ms
**错误**: 请求超时 (30s)

## 🎯 结论

⚠️ **大部分测试通过** (83%)，部分功能需要检查。