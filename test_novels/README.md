# 测试小说目录

本目录包含各种格式的小说，用于测试小说章节分割器的效果。

## 目录结构

- `chinese_numeral/` - 中文数字格式小说
  - `chapters/` - 章格式（第一章、第二章）
  - `volumes/` - 集格式（第一集、第二集）
  - `books/` - 回格式（第一回、第二回）
  - `sections/` - 节格式（第一节、第二节）
  - `acts/` - 幕格式（第一幕、第二幕）

- `arabic_numeral/` - 阿拉伯数字格式小说
  - `chapters/` - 章格式（第1章、第2章）
  - `volumes/` - 集格式（第1集、第2集）
  - `books/` - 回格式（第1回、第2回）
  - `sections/` - 节格式（第1节、第2节）
  - `acts/` - 幕格式（第1幕、第2幕）

- `english_format/` - 英文格式小说
  - `chapters/` - Chapter格式（Chapter 1、Chapter 2）

- `roman_format/` - 罗马数字格式小说
  - `chapters/` - Chapter格式（Chapter I、Chapter II）

- `special_formats/` - 特殊章节格式小说
  - `special_chapters.txt` - 序章、楔子、引子、尾声、后记、番外等

- `mixed_formats/` - 混合格式小说
  - `mixed_chapters.txt` - 多种格式混合使用

- `edge_cases/` - 边界情况测试
  - `no_markers.txt` - 没有章节标记的小说
  - `outline_format.txt` - 大纲格式小说
  - `very_long_chapters.txt` - 超长章节小说
  - `very_short_chapters.txt` - 超短章节小说

## 测试说明

每个小说文件都包含多个章节，用于测试分割器的：
1. 章节标记识别能力
2. 章节内容正确分割
3. 边界情况处理
4. 大纲内容过滤

## 运行测试

使用以下命令测试分割器：

```bash
python -m agents.splitter_agent.cli test_novels/chinese_numeral/chapters/chinese_numeral_chapters.txt
```

或者使用Python脚本：

```python
from agents.splitter_agent.agent import ChapterSplitterAgent

agent = ChapterSplitterAgent()
result = agent.process_quick("test_novels/chinese_numeral/chapters/chinese_numeral_chapters.txt")
print(result)
```
