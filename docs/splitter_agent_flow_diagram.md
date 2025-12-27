# 📖 Splitter Agent 数据流程图

## 1. 整体架构图

```mermaid
flowchart TB
    subgraph "入口层 Entry Layer"
        CLI["💻 CLI<br/>命令行入口"]
        API["🔌 API<br/>organize_novel()"]
        DIRECT["📦 Direct<br/>ChapterSplitterAgent"]
    end

    subgraph "Agent 层"
        AGENT["🤖 ChapterSplitterAgent<br/>主控制器"]
        LLM["🧠 LLM<br/>语言模型"]
        TOOLS["🔧 Agent Tools<br/>工具集"]
    end

    subgraph "核心处理层 Core Layer"
        SPLITTER["✂️ ChapterSplitter<br/>章节切割器"]
        OUTPUT_MGR["📁 OutputManager<br/>输出管理器"]
    end

    subgraph "数据模型 Data Models"
        STATE["📊 SplitState<br/>切割状态"]
        CHAPTER["📖 ChapterInfo<br/>章节信息"]
    end

    subgraph "存储层 Storage"
        FILES["📄 Chapter Files<br/>章节文件"]
        METADATA["📋 Metadata<br/>元数据JSON"]
    end

    CLI --> API
    API --> AGENT
    DIRECT --> AGENT
    
    AGENT --> LLM
    AGENT --> TOOLS
    AGENT --> SPLITTER
    AGENT --> STATE
    
    TOOLS --> SPLITTER
    SPLITTER --> CHAPTER
    SPLITTER --> OUTPUT_MGR
    
    STATE --> CHAPTER
    
    OUTPUT_MGR --> FILES
    OUTPUT_MGR --> METADATA
```

## 2. 数据处理流程图 (Quick Mode)

```mermaid
flowchart TD
    START([开始]) --> INPUT{{"📥 输入源<br/>novel_file / novel_content"}}
    
    INPUT --> INIT["🔧 初始化<br/>OutputManager.ensure_initialized()"]
    INIT --> RESET["🔄 重置状态<br/>SplitState()"]
    
    subgraph "Step 1: 检测输入"
        RESET --> DETECT["🔍 detect_input_type()"]
        DETECT --> INPUT_TYPE{"输入类型?"}
        INPUT_TYPE -->|single_txt| SINGLE["单个TXT文件"]
        INPUT_TYPE -->|multiple_txt| MULTI["多个TXT文件"]
        INPUT_TYPE -->|directory| DIR["目录"]
        INPUT_TYPE -->|raw_text| RAW["纯文本"]
    end
    
    subgraph "Step 2: 加载内容"
        SINGLE --> LOAD["📂 load_content()"]
        MULTI --> LOAD
        DIR --> LOAD
        RAW --> LOAD
        LOAD --> CONTENT["raw_content"]
    end
    
    subgraph "Step 3: 切割章节"
        CONTENT --> PATTERN["🔍 find_chapter_pattern()<br/>自动检测章节模式"]
        PATTERN --> MARKERS["📍 find_chapter_markers()<br/>定位章节标记"]
        MARKERS --> SPLIT["✂️ split_chapters()"]
        SPLIT --> CHAPTERS["List[ChapterInfo]"]
    end
    
    subgraph "Step 4: 审核"
        CHAPTERS --> REVIEW["🔎 review_chapters()"]
        REVIEW --> PASSED{审核通过?}
    end
    
    subgraph "Step 5: 修正"
        PASSED -->|否| FIX["🔧 自动修正"]
        FIX --> MERGE["合并过短章节<br/>merge_chapters()"]
        FIX --> SPLITLONG["拆分过长章节<br/>split_long_chapter()"]
        MERGE --> RECHECK["重新检查"]
        SPLITLONG --> RECHECK
        RECHECK --> PASSED
    end
    
    subgraph "Step 6: 保存"
        PASSED -->|是| SAVE["💾 save_chapters()"]
        SAVE --> WRITE_FILES["写入章节文件<br/>chapter_XXX.txt"]
        SAVE --> WRITE_META["写入元数据<br/>chapters_metadata.json"]
    end
    
    subgraph "Step 7: 总结"
        WRITE_FILES --> SUMMARY["📊 生成总结报告"]
        WRITE_META --> SUMMARY
        SUMMARY --> RESULT{{"📤 返回结果<br/>Dict[str, Any]"}}
    end
    
    RESULT --> END([结束])
```

## 3. Agent 模式执行流程

```mermaid
sequenceDiagram
    participant User as 👤 用户
    participant Agent as 🤖 ChapterSplitterAgent
    participant LLM as 🧠 LLM
    participant Tools as 🔧 Tools
    participant Splitter as ✂️ ChapterSplitter
    participant Output as 📁 OutputManager

    User->>Agent: process(novel_file)
    Agent->>Agent: 构建任务描述
    Agent->>LLM: invoke(HumanMessage)
    
    loop Agent 决策循环
        LLM->>LLM: 分析任务
        LLM->>Tools: 调用工具
        
        alt detect_input_type
            Tools->>Splitter: detect_input_type()
            Splitter-->>Tools: 输入类型信息
        else load_novel_content
            Tools->>Splitter: load_content()
            Splitter-->>Tools: 内容 + 加载信息
        else split_into_chapters
            Tools->>Splitter: split_chapters()
            Splitter-->>Tools: 章节列表
        else review_chapters
            Tools->>Splitter: review_chapters()
            Splitter-->>Tools: 审核结果
        else merge/split/delete
            Tools->>Splitter: merge_chapters() / split_long_chapter()
            Splitter-->>Tools: 修正后的章节
        else save_chapters
            Tools->>Splitter: save_chapters()
            Splitter->>Output: save_file() / save_artifact()
            Output-->>Tools: 保存结果
        else generate_summary
            Tools->>Agent: 获取状态信息
            Agent-->>Tools: SplitState
        end
        
        Tools-->>LLM: 工具执行结果
    end
    
    LLM-->>Agent: 最终响应
    Agent-->>User: 处理结果
```

## 4. 数据模型关系图

```mermaid
classDiagram
    class ChapterSplitterAgent {
        +OutputManager output_manager
        +ChapterSplitter splitter
        +SplitState state
        +LLM llm
        +int max_revisions
        +process()
        +process_quick()
        +stream_process()
    }
    
    class ChapterSplitter {
        +OutputManager output_manager
        +SplitState state
        +detect_input_type()
        +load_content()
        +split_chapters()
        +review_chapters()
        +merge_chapters()
        +split_long_chapter()
        +save_chapters()
    }
    
    class SplitState {
        +str input_type
        +Dict input_info
        +str raw_content
        +List~ChapterInfo~ chapters
        +Dict review_result
        +int revision_count
        +List messages
        +str output_dir
        +to_dict()
        +reset()
    }
    
    class ChapterInfo {
        +int index
        +str title
        +str content
        +int char_count
        +int start_position
        +int end_position
        +ChapterStatus status
        +List issues
        +to_dict()
    }
    
    class InputType {
        <<enumeration>>
        SINGLE_TXT
        MULTIPLE_TXT
        RAW_TEXT
        DIRECTORY
    }
    
    class ChapterStatus {
        <<enumeration>>
        PENDING
        SPLIT
        REVIEWED
        MODIFIED
        FINALIZED
    }
    
    ChapterSplitterAgent --> ChapterSplitter
    ChapterSplitterAgent --> SplitState
    ChapterSplitter --> SplitState
    SplitState --> ChapterInfo
    ChapterInfo --> ChapterStatus
    SplitState --> InputType
```

## 5. Agent 工具集

```mermaid
mindmap
  root((🔧 Agent Tools))
    输入处理
      detect_input_type
        检测输入源类型
      load_novel_content
        加载小说内容
    章节切割
      split_into_chapters
        自动检测模式切割
      resplit_with_pattern
        指定正则重新切割
    审核验证
      review_chapters
        审核切割质量
      get_chapter_detail
        获取章节详情
    修正操作
      merge_chapters
        合并章节
      split_chapter
        拆分章节
      delete_chapter
        删除章节
      reorder_chapters
        重新排序
    输出保存
      save_chapters
        保存到文件
      generate_summary
        生成总结报告
```

## 6. 章节模式匹配

```mermaid
flowchart LR
    subgraph "支持的章节格式"
        P1["第一章 / 第1章"]
        P2["第一集 / 第1集"]
        P3["第一回 / 第1回"]
        P4["第一节 / 第1节"]
        P5["第一幕 / 第1幕"]
        P6["Chapter 1 / Chapter I"]
        P7["卷一"]
        P8["序章/楔子/引子/尾声/后记/番外"]
    end
    
    INPUT["📥 小说内容"] --> DETECT["🔍 自动检测"]
    DETECT --> BEST["选择匹配数最多的模式"]
    BEST --> P1
    BEST --> P2
    BEST --> P3
    BEST --> P4
    BEST --> P5
    BEST --> P6
    BEST --> P7
    BEST --> P8
```

## 7. 输出目录结构

```
📁 {project_root}/
├── 📄 manifest.json              # 项目清单
├── 📁 phase1_analysis/           # 第一阶段分析
│   ├── 📁 chapters/              # 章节文件
│   │   ├── 📄 chapter_000.txt    # 前言/大纲
│   │   ├── 📄 chapter_001.txt    # 第一章
│   │   ├── 📄 chapter_002.txt    # 第二章
│   │   ├── 📄 ...
│   │   └── 📄 index.json         # 章节索引
│   └── 📄 chapters_metadata.json # 章节元数据
├── 📁 state/                     # 状态文件
└── 📁 reviews/                   # 审核记录
```

## 8. 审核规则

| 检查项 | 阈值 | 处理建议 |
|-------|------|---------|
| 章节过短 | < 300 字 | 与下一章合并 |
| 章节过长 | > 50,000 字 | 在段落边界拆分 |
| 理想长度 | 1,000 - 20,000 字 | 无需处理 |
| 标题异常 | < 2 字 | 标记问题 |
| 疑似大纲 | 含冒号且 < 500 字 | 标记为可能是大纲 |
| 未识别标记 | 存在未使用的章节格式 | 建议重新切割 |

## 9. 错误处理流程

```mermaid
flowchart TD
    ERROR[发生错误] --> TYPE{错误类型}
    
    TYPE -->|编码错误| ENCODING["尝试多种编码<br/>utf-8, gbk, gb2312, gb18030"]
    TYPE -->|无章节标记| FALLBACK["使用段落切割备选方案<br/>split_by_paragraphs()"]
    TYPE -->|文件不存在| FILE_ERR["返回错误信息"]
    TYPE -->|切割失败| SPLIT_ERR["记录问题，返回空列表"]
    
    ENCODING --> RETRY{重试成功?}
    RETRY -->|是| CONTINUE[继续处理]
    RETRY -->|否| FILE_ERR
    
    FALLBACK --> WARN["添加警告到审核结果"]
    WARN --> CONTINUE
    
    FILE_ERR --> RETURN["返回 success: false"]
    SPLIT_ERR --> RETURN
```

---

## 总结

`splitter_agent` 是一个智能小说章节分割工具，核心流程为：

1. **输入检测** → 支持单文件、多文件、目录、纯文本
2. **内容加载** → 自动处理编码问题
3. **章节切割** → 自动检测14种章节格式
4. **审核验证** → 检查长度、标题、内容质量
5. **智能修正** → 合并过短、拆分过长
6. **保存输出** → 规范化文件和元数据
7. **生成报告** → 完整的处理总结

提供两种处理模式：
- **Quick Mode**: 直接执行标准流程，速度快
- **Agent Mode**: LLM 驱动决策，更智能但较慢

