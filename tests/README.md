# 测试目录

## 目录结构

```
tests/
├── README.md           # 本文件
├── output/             # 测试输出目录（小说处理结果）
│   ├── 《大唐第一家丁》作者：君如意/
│   ├── 《末世之恐怖风暴》作者：古羲/
│   └── ...
├── reports/            # 测试报告
│   └── test_report_*.md
└── fixtures/           # 测试固定数据（可选）
```

## 测试脚本

测试脚本位于 `scripts/` 目录：

| 脚本 | 说明 |
|------|------|
| `test_datang_summary.py` | 测试 SummaryAgent 章节概要生成 |
| `test_novel_agents.py` | 测试 NovelChapterAgent 章节分割 |
| `test_summary_agent.py` | SummaryAgent 通用测试 |

## 运行测试

```bash
# 激活虚拟环境
source venv/bin/activate

# 测试章节概要生成
python scripts/test_datang_summary.py --test single    # 单章节
python scripts/test_datang_summary.py --test concurrent --chapters 10  # 并发
python scripts/test_datang_summary.py --test overall   # 总概要
python scripts/test_datang_summary.py --test full      # 完整流程

# 测试章节分割
python scripts/test_novel_agents.py
```

## 输出目录说明

每个小说的输出目录结构：

```
《小说名》作者：xxx/
├── manifest.json           # 项目清单
├── phase1_analysis/        # 第一阶段：分析
│   ├── chapters/           # 分割后的章节
│   │   ├── chapter_000.txt
│   │   ├── chapter_001.txt
│   │   └── ...
│   ├── chapters_metadata.json  # 章节元数据
│   └── summaries.json      # 章节概要（SummaryAgent 输出）
├── phase2_screenplay/      # 第二阶段：剧本
├── phase3_visual/          # 第三阶段：视觉
├── reviews/                # 审核记录
└── state/                  # 状态文件
```
