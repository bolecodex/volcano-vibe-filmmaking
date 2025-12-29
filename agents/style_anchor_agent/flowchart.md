# StyleAnchorAgent 流程图

## 处理模式选择

```mermaid
flowchart TD
  START[Start: process_auto] --> CHK{检查依赖}
  CHK --> |worldbuilding.json 存在| WB[世界观模式]
  CHK --> |仅有章节文件| LEGACY[章节抽样模式]
  CHK --> |都不存在| ERR[返回错误]
```

---

## 模式一：世界观模式（推荐）

`process_from_worldbuilding()`

```mermaid
flowchart TD
  A[Start: process_from_worldbuilding] --> B{项目已初始化?}
  B -- 否 --> ERR1[返回错误] --> Z[End]
  B -- 是 --> C[Step1: load_worldbuilding_data]
  
  C --> D{世界观数据存在?}
  D -- 否 --> FALLBACK[提示 fallback 到章节模式] --> Z
  D -- 是 --> E[Step2: load_character_visuals（可选）]
  
  E --> F[Step3: synthesize_from_worldbuilding]
  F --> G[Step4: validate_style_anchor]
  
  G --> H{通过?}
  H -- 是 --> K[Step5: save_results]
  H -- 否 --> J[fix_style_anchor]
  J --> G
  
  K --> Z[End]
```

### 数据流

```
WorldbuildingData                     Characters
├─ meta.novel_type ──────────┐       ├─ visual_profile ───┐
├─ era.period_type ──────────┤       └───────────────────┤
├─ visual_guidelines ────────┼───→ StyleAnchorAgent ───→ anchor_line
│   ├─ overall_aesthetic     │         (1次LLM调用)
│   ├─ architecture_style    │
│   ├─ clothing_style        │
│   ├─ color_palette         │
│   └─ lighting_atmosphere   │
├─ locations[].visual_desc ──┤
├─ artifacts[].visual_desc ──┤
└─ creatures[].visual_desc ──┘
```

### LLM 调用次数

| 步骤 | 调用次数 |
|------|----------|
| synthesize_from_worldbuilding | 1 |
| validate_style_anchor | 1 |
| fix_style_anchor (如需) | 0-2 |
| **总计** | **1-4** |

---

## 模式二：章节抽样模式（Legacy）

`process_quick()`

```mermaid
flowchart TD
  A[Start: process_quick] --> B{项目已初始化?}
  B -- 否 --> B1[返回错误] --> Z[End]
  B -- 是 --> C[Step1: load_chapters_from_project]

  C --> D[Step2: 章节抽样/分段读取]
  D --> E[对每个样本章: extract_style_signals]
  E --> F[聚合 signals]

  F --> G[Step3: draft_style_anchor]
  G --> H[Step4: validate_style_anchor]

  H --> I{通过?}
  I -- 是 --> K[Step5: save_results]
  I -- 否 --> J[fix_style_anchor]
  J --> H

  K --> Z[End]
```

### LLM 调用次数

| 步骤 | 调用次数 |
|------|----------|
| extract_style_signals (每章) | 3 |
| draft_style_anchor | 1 |
| validate_style_anchor | 1 |
| fix_style_anchor (如需) | 0-2 |
| **总计** | **4-7** |

---

## 对比总结

| 特性 | 世界观模式 | 章节抽样模式 |
|------|------------|--------------|
| 依赖 | worldbuilding.json | chapters/ |
| LLM 调用 | 1-4 次 | 4-7 次 |
| 处理时间 | ~15s | ~60s |
| 数据来源 | 结构化世界观 | 原始章节文本 |
| 一致性 | 与世界观对齐 | 可能冲突 |
| 推荐场景 | 已完成世界观分析 | 快速原型/无世界观 |
