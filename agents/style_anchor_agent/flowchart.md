# StyleAnchorAgent 流程图

```mermaid
flowchart TD
  A[Start: StyleAnchorAgent.process_quick] --> B{项目已初始化?}
  B -- 否 --> B1[返回错误: 先运行 ChapterSplitterAgent 分章] --> Z[End]
  B -- 是 --> C[Phase1: load_chapters_from_project]

  C --> D[Phase2: 章节抽样/分段读取]
  D --> E[对每个样本章: extract_style_signals]
  E --> F[聚合 signals]

  F --> G[Phase3: draft_style_anchor]
  G --> H[Phase4: validate_style_anchor]

  H --> I{通过?}
  I -- 是 --> K[Phase5: save_results\n输出 JSON + 整体风格.md]
  I -- 否 --> J[fix_style_anchor]
  J --> H

  K --> Z[End]
```
