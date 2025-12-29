# 风格锚点 API 测试报告

**测试时间**: 2025-12-29T08:16:17.662930
**API 地址**: `http://127.0.0.1:8765/api/style-anchor`

## 📊 测试摘要

| 指标 | 值 |
|------|-----|
| 总测试数 | 10 |
| 通过数 | 10 |
| 失败数 | 0 |
| 跳过数 | 0 |
| 通过率 | 100.0% |
| 总耗时 | 13551ms |

## 📋 测试详情

### ✅ GET `/status`

**描述**: 获取风格锚点状态
**状态码**: 200
**响应时间**: 6ms

**响应**:
```json
{
  "success": true,
  "message": "获取状态成功",
  "exists": true,
  "json_file": "/Users/m007/st_draft/规则怪谈之_1228_61/phase1_analysis/style_anchor.json",
  "md_file": "/Users/m007/st_draft/规则怪谈之_1228_61/phase1_analysis/整体风格.md",
  "in_memory": true,
  "file_size": 848,
  "modified_at": "2025-12-29T07:53:45.508058"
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
    "anchor_line": "暗黑赛博朋克都市风格，写实造型搭配平涂上色叠加肌理，硬朗线稿，极端明暗光影，幽蓝猩红配色，细节饱满",
    "dimensions": {
      "main_style": "暗黑赛博朋克都市风格",
      "art_mother": "现代商业插画风格",
      "linework": "硬朗利落的清晰线稿",
      "coloring_texture": "写实造型搭配平涂上色，叠加肌理质感",
      "lighting": "极端明暗对冲的强烈光影效果",
      "color_palette": "幽蓝与猩红撞色为主的配色方案",
      "clarity_detail": "画面细节清晰饱满"
    },
    "confidence": 0.95,
    "source_scope": "worldbuilding_data",
    "violations": [],
    "fix_suggestions": []
  },
  "created_at": "2025-12-29T07:53:45.507303",
  "source": null
}
```

### ✅ GET `/dependencies`

**描述**: 检查依赖项
**状态码**: 200
**响应时间**: 2ms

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
**响应时间**: 2ms

**响应**:
```json
{
  "success": true,
  "message": "验证完成",
  "passed": true,
  "violations": [],
  "missing_dimensions": [],
  "fix_suggestions": []
}
```

### ✅ PUT `/anchor-line`

**描述**: 更新锚点句
**状态码**: 200
**响应时间**: 3ms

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
  "old_value": "暗黑赛博朋克都市风格，写实造型搭配平涂上色叠加肌理，硬朗线稿，极端明暗光影，幽蓝猩红配色，细节饱满",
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
  "old_value": "暗黑赛博朋克都市风格",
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
  "old_value": "0.95",
  "new_value": "0.85",
  "updated_field": "confidence"
}
```

### ✅ POST `/fix`

**描述**: 修正风格锚点
**状态码**: 200
**响应时间**: 8955ms

**响应**:
```json
{
  "success": true,
  "message": "锚点已通过验证，无需修正",
  "style_anchor": {
    "anchor_line": "赛博朋克风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技低生活美学",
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
    "fix_suggestions": [
      "补充具体画风类别，例如添加「概念原画」「游戏美术插画」明确画风载体；补充上色风格说明，如「半厚涂质感」「高对比度上色」；补充赛博朋克标志性细节元素，比如「锈蚀金属构件、全息投影广告、潮湿反光的积水地面」来强化风格落地性"
    ]
  },
  "created_at": "2025-12-29T08:16:26.639865",
  "source": "fix"
}
```

### ✅ POST `/regenerate`

**描述**: 重新生成锚点句
**状态码**: 200
**响应时间**: 4571ms

**响应**:
```json
{
  "success": true,
  "message": "锚点句已重新生成",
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
  "created_at": "2025-12-29T08:16:31.212552",
  "source": "regenerate"
}
```

## 🎯 结论

✅ **所有测试通过！** API 功能正常。