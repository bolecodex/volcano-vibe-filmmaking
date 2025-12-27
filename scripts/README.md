# 脚本目录

## 测试脚本

| 脚本 | 说明 | 用法 |
|------|------|------|
| `test_datang_summary.py` | 测试 SummaryAgent 章节概要生成 | `python scripts/test_datang_summary.py --test [load\|single\|concurrent\|overall\|full]` |
| `test_splitter_agent.py` | 测试 ChapterSplitterAgent 章节分割 | `python scripts/test_splitter_agent.py` |

## 演示脚本

| 脚本 | 说明 |
|------|------|
| `demo_output_manager.py` | 演示 OutputManager 使用 |
| `demo_agents_with_output_manager.py` | 演示 Agent 与 OutputManager 配合 |

## 工具脚本

| 脚本 | 说明 |
|------|------|
| `check_environment.py` | 检查运行环境 |
| `export_langsmith_trace.py` | 导出 LangSmith 追踪数据 |

## 使用示例

```bash
# 激活虚拟环境
source venv/bin/activate

# 测试 SummaryAgent
python scripts/test_datang_summary.py --test load       # 测试加载章节
python scripts/test_datang_summary.py --test single     # 测试单章节概要
python scripts/test_datang_summary.py --test concurrent --chapters 10  # 并发测试
python scripts/test_datang_summary.py --test overall    # 测试总概要
python scripts/test_datang_summary.py --test full       # 完整流程

# 测试 ChapterSplitterAgent
python scripts/test_splitter_agent.py

# 检查环境
python scripts/check_environment.py
```
