# TTS Agent 架构设计

本文档描述基于 LangChain Deep Agent 的豆包 TTS 2.0 语音合成 Agent 架构。

采用 **两个 DeepAgent + 工具调用** 分段执行模式，复杂推理阶段使用 Agent，简单执行阶段直接调用工具。

---

## 一、架构概览

### 核心设计理念

- **两个 DeepAgent + 工具调用**：前两个阶段使用独立 Agent，合成阶段直接调用工具
- **分段执行**：Agent 执行完成后暂停等待用户确认，工具调用无需确认
- **数据传递**：上一阶段的输出作为下一阶段的输入

### 两个 DeepAgent + 工具调用架构图

```
用户输入 (主题 / 长文 / 对话)
         │
         ▼
╔═══════════════════════════════════════════════════════════════════════════╗
║                    DeepAgent 1: DialogueAnalyzerAgent                      ║
║                           (对话分析 Agent)                                 ║
╠═══════════════════════════════════════════════════════════════════════════╣
║                                                                            ║
║  上下文 (隔离):                                                            ║
║    - 豆包2.0指令与上下文使用指南.md (336行)                               ║
║    - 输入类型判断规则                                                      ║
║                                                                            ║
║  功能:                                                                     ║
║    ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                   ║
║    │ 主题输入     │  │ 长文输入     │  │ 对话输入     │                   ║
║    │ → 生成对话   │  │ → 提取对话   │  │ → 解析对话   │                   ║
║    └──────────────┘  └──────────────┘  └──────────────┘                   ║
║                                                                            ║
║  输出: DialogueList (JSON)                                                 ║
║    - character: 角色名                                                     ║
║    - character_desc: 角色描述                                              ║
║    - text: 台词                                                            ║
║    - instruction: [#语音指令]                                              ║
║    - context: 上下文描述                                                   ║
║                                                                            ║
╚═══════════════════════════════════════════════════════════════════════════╝
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  📋 用户确认/编辑对话列表                                                   │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ #1 角色: 面试官 (严肃专业的中年男性)                                │   │
│  │    指令: [#用正式专业、略带审视的语气说]                            │   │
│  │    台词: 请先做一下自我介绍吧。                                     │   │
│  │ ─────────────────────────────────────────────────────────────────── │   │
│  │ #2 角色: 求职者 (紧张但努力表现的年轻女性)                          │   │
│  │    指令: [#用略带紧张、努力保持镇定的语气说]                        │   │
│  │    台词: 好的，我叫李明，毕业于北京大学计算机系...                  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│  [✏️ 编辑] [➕ 添加] [🗑️ 删除] [✅ 确认并进入下一阶段]                     │
└─────────────────────────────────────────────────────────────────────────────┘
         │
         │ 确认后的 DialogueList (JSON)
         ▼
╔═══════════════════════════════════════════════════════════════════════════╗
║                     DeepAgent 2: VoiceMatcherAgent                         ║
║                           (音色匹配 Agent)                                 ║
╠═══════════════════════════════════════════════════════════════════════════╣
║                                                                            ║
║  上下文 (隔离):                                                            ║
║    - 音色数据库.md (533行)                                                ║
║                                                    ║
║                                                                            ║
║  输入: 确认后的 DialogueList                                               ║
║                                                                            ║
║  处理:                                                                     ║
║    1. 提取所有角色及其描述                                                 ║
║    2. 根据角色描述匹配最佳音色                                             ║
║    3. 为每个角色的第一句话生成试听音频                                     ║
║                                                                            ║
║  工具:                                                                     ║
║    - tts_preview: 生成试听音频                                            ║
║                                                                            ║
║  输出: VoiceMappingList (JSON) + 试听音频文件                              ║
║    - character: 角色名                                                     ║
║    - voice_id: 音色ID                                                      ║
║    - voice_name: 音色名称                                                  ║
║    - reason: 匹配理由                                                      ║
║    - preview_audio: 试听音频路径                                           ║
║                                                                            ║
╚═══════════════════════════════════════════════════════════════════════════╝
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  🎧 用户试听/确认音色                                                       │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 角色: 面试官                                                        │   │
│  │ 匹配音色: 通用男声-沉稳 (zh_male_zhubo_mars_bigtts)                 │   │
│  │ 试听: [▶️] "请先做一下自我介绍吧。"                                  │   │
│  │ [🔄 更换音色 ▼]                                                      │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ 角色: 求职者                                                        │   │
│  │ 匹配音色: Vivi 2.0 (zh_female_vv_uranus_bigtts)                     │   │
│  │ 试听: [▶️] "好的，我叫李明..."                                       │   │
│  │ [🔄 更换音色 ▼]                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│  [🔄 重新匹配] [✅ 确认并进入下一阶段]                                     │
└─────────────────────────────────────────────────────────────────────────────┘
         │
         │ DialogueList + VoiceMappingList (JSON)
         ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  🔄 批量语音合成 (工具直接调用)                                             │
│                                                                             │
│  输入: DialogueList + VoiceMappingList                                       │
│                                                                             │
│  处理:                                                                       │
│    1. 组装合成文本: [#指令] + 台词                                           │
│    2. 准备 context_texts 参数                                                │
│    3. 遍历调用 TTS API                                                       │
│    4. 保存单独音频文件                                                       │
│    5. 合并为完整音频                                                         │
│                                                                             │
│  输出: 音频文件                                                              │
│    ├── dialogue_001_面试官.mp3                                              │
│    ├── dialogue_002_求职者.mp3                                              │
│    └── dialogue_full.mp3 (合并音频)                                         │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
         │
         ▼
    [✅ 合成完成]
```

### 关键设计要点

1. **两个 DeepAgent + 工具调用**：
   - `DialogueAnalyzerAgent` - 分析输入，生成对话列表和指令
   - `VoiceMatcherAgent` - 匹配音色，生成试听
   - **批量合成阶段** - 直接调用工具，无需 Agent

2. **上下文完全隔离**：
   - Agent 1 加载指令规则文档 (336行)
   - Agent 2 加载音色数据库 (533行)
   - 合成阶段无需加载文档

3. **分段执行**：
   - Agent 1 和 Agent 2 独立运行
   - 合成阶段直接调用工具
   - 用户可在每个阶段暂停、编辑、确认

4. **数据流**：
   ```
   用户输入 → Agent1 → DialogueList → [用户确认]
           → Agent2 → VoiceMappingList + 试听 → [用户确认]
           → 工具调用 → 音频文件
   ```

---

## 二、DeepAgent 详细说明

### 2.1 DeepAgent 1: DialogueAnalyzerAgent (对话分析 Agent)

**职责：**
- 分析用户输入的类型（主题/长文/对话）
- 根据不同类型进行相应处理
- **生成符合豆包2.0格式的语音指令** `[#指令]`
- **生成上下文描述**（用于 `context_texts` 参数）
- 输出标准化的对话列表
- **支持对话式修改**（refine 模式）

**上下文加载（隔离）：**
- 加载 `豆包2.0指令与上下文使用指南.md`（336行）
- 用于学习指令语法和最佳实践

**双模式设计：**

```
╔═══════════════════════════════════════════════════════════════════════════╗
║                    DialogueAnalyzerAgent                                   ║
║                    (对话分析 Agent - 双模式)                               ║
╠═══════════════════════════════════════════════════════════════════════════╣
║                                                                            ║
║  模式 1: analyze (首次分析)                                                ║
║    输入: 用户原始输入 (主题/长文/对话)                                      ║
║    输出: DialogueList                                                       ║
║                                                                            ║
║  模式 2: refine (对话修改)                        ◄──────────────────────┐ ║
║    输入: 当前 DialogueList + 用户修改指令 + 目标索引(可选)                │ ║
║    输出: 更新后的 DialogueList ─────────────────────────────────────────┘ ║
║                               (循环直到用户确认)                            ║
╚═══════════════════════════════════════════════════════════════════════════╝
```

| 模式 | 触发条件 | 输入 | 输出 |
|------|----------|------|------|
| **analyze** | 首次输入 | 用户原始输入 | 完整 DialogueList |
| **refine** | 用户修改请求 | DialogueList + 修改指令 + 目标索引 | 局部更新的 DialogueList |

**refine 模式 - 局部修改：**

```python
# 精准模式：指定修改第2条
POST /api/tts/sessions/{id}/dialogue/refine
{
    "target_indices": [2],
    "instruction": "语气改得更紧张，加点结巴"
}

# 智能模式：LLM 自动识别
POST /api/tts/sessions/{id}/dialogue/refine
{
    "instruction": "第二句改紧张点"
}
```

**输入类型判断逻辑 (analyze 模式)：**

| 输入类型 | 判断条件 | 处理方式 |
|---------|---------|---------|
| **主题** | 短文本，无对话格式，如"职场面试"、"恋人分手" | 根据主题生成多轮对话 |
| **长文** | 长文本，包含叙述和对话混合内容 | 提取其中的对话部分 |
| **对话** | 已经是对话格式（如"A：xxx"或JSON格式） | 直接解析使用 |

**输出示例：**
```json
{
  "input_type": "topic",
  "dialogue_list": [
    {
      "index": 1,
      "character": "面试官",
      "character_desc": "严肃专业的中年男性",
      "text": "请先做一下自我介绍吧。",
      "instruction": "[#用正式专业、略带审视的语气说]",
      "context": "职场面试场景，面试官提问"
    },
    {
      "index": 2,
      "character": "求职者",
      "character_desc": "紧张但努力表现的年轻女性",
      "text": "好的，我叫李明，毕业于北京大学计算机系...",
      "instruction": "[#用略带紧张、努力保持镇定的语气说]",
      "context": "求职者自我介绍，有些紧张"
    }
  ]
}
```

---

### 2.2 用户确认界面 (DialogueEditor)

**职责：**
- 展示对话列表供用户查看
- 支持编辑对话内容、指令、上下文
- 支持添加/删除对话条目
- **支持对话式修改（调用 refine 模式）**
- 收集用户确认

**界面功能：**
| 功能 | 说明 |
|-----|------|
| 编辑台词 | 修改对话文本内容 |
| 编辑指令 | 修改语音指令（如 `[#用悲伤的语气说]` → `[#用绝望哭泣的语气说]`）|
| 编辑上下文 | 修改场景描述（影响 context_texts 参数）|
| 编辑角色描述 | 修改角色特征（影响音色匹配）|
| 添加对话 | 在任意位置插入新对话 |
| 删除对话 | 移除不需要的对话 |
| 调整顺序 | 拖拽调整对话顺序 |
| **💬 对话修改** | 通过自然语言指令修改对话（支持选中定位） |

**对话式修改流程：**
```
┌─────────────────────────────────────────────────────────────────────────────┐
│  📋 对话列表编辑界面                                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ ☐ #1 面试官: [#正式专业语气] 请先做一下自我介绍吧。                 │   │
│  │ ☑ #2 求职者: [#略带紧张语气] 好的，我叫李明...           ← 选中     │   │
│  │ ☐ #3 面试官: [#追问语气] 你最大的优势是什么？                       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  💬 修改指令: [ 语气再紧张点，加点结巴__________________________ ] [发送]  │
│                                                                             │
│         │ 调用 DialogueAnalyzerAgent (refine 模式)                          │
│         ▼                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ ☐ #1 面试官: [#正式专业语气] 请先做一下自我介绍吧。                 │   │
│  │ ☑ #2 求职者: [#紧张结巴、声音颤抖] 好...好的，我、我叫李明...  🆕  │   │
│  │ ☐ #3 面试官: [#追问语气] 你最大的优势是什么？                       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  [✏️ 编辑] [➕ 添加] [🗑️ 删除] [💬 对话修改] [✅ 确认并进入下一阶段]        │
└─────────────────────────────────────────────────────────────────────────────┘
```

**指令编辑提示：**
```
✅ 好的指令 - 具体、有画面感
- "[#用颤抖沙哑、带着崩溃与绝望的哭腔说]"
- "[#用试探性的犹豫、带点害羞又藏着温柔期待的语气说]"

❌ 不好的指令 - 太抽象
- "[#悲伤]"
- "[#开心]"
```

---

### 2.3 DeepAgent 2: VoiceMatcherAgent (音色匹配 Agent)

**职责：**
- 读取音色数据库
- 分析每个角色的特征描述
- 为每个角色匹配最佳音色
- 为每个角色生成第一句话的试听音频
- **支持对话式重新匹配**（rematch 模式）

**上下文加载（隔离）：**
- 加载 `音色数据库.md`（533行）
- 加载 `音色列表.md`（786行）

**双模式设计：**

```
╔═══════════════════════════════════════════════════════════════════════════╗
║                     VoiceMatcherAgent                                      ║
║                    (音色匹配 Agent - 双模式)                               ║
╠═══════════════════════════════════════════════════════════════════════════╣
║                                                                            ║
║  模式 1: match (首次匹配)                                                  ║
║    输入: DialogueList                                                       ║
║    输出: VoiceMappingList + 试听音频                                        ║
║                                                                            ║
║  模式 2: rematch (重新匹配)                       ◄──────────────────────┐ ║
║    输入: 当前 VoiceMappingList + 用户修改指令 + 目标角色(可选)            │ ║
║    输出: 更新后的 VoiceMappingList + 新试听音频 ────────────────────────┘ ║
║                               (循环直到用户确认)                            ║
╚═══════════════════════════════════════════════════════════════════════════╝
```

| 模式 | 触发条件 | 输入 | 输出 |
|------|----------|------|------|
| **match** | 对话确认后 | DialogueList | 完整 VoiceMappingList + 试听 |
| **rematch** | 用户修改请求 | VoiceMappingList + 修改指令 + 目标角色 | 局部更新的映射 + 新试听 |

**rematch 模式 - 局部重匹配：**

```python
# 精准模式：指定重新匹配面试官角色
POST /api/tts/sessions/{id}/voice/rematch
{
    "target_characters": ["面试官"],
    "instruction": "换一个更年轻的男声"
}

# 智能模式：LLM 自动识别
POST /api/tts/sessions/{id}/voice/rematch
{
    "instruction": "面试官的声音太老气了，换年轻点的"
}
```

**输入 (match 模式)：**
```json
{
  "dialogue_list": [...]  // 来自 Agent 1 确认后的输出
}
```

**输出：**
```json
{
  "voice_mapping": [
    {
      "character": "面试官",
      "voice_id": "zh_male_zhubo_mars_bigtts",
      "voice_name": "通用男声-沉稳",
      "reason": "沉稳专业，适合权威人物",
      "preview_audio": "preview_interviewer.mp3",
      "preview_text": "请先做一下自我介绍吧。"
    },
    {
      "character": "求职者",
      "voice_id": "zh_female_vv_uranus_bigtts",
      "voice_name": "Vivi 2.0",
      "reason": "年轻自然，情感表达丰富",
      "preview_audio": "preview_candidate.mp3",
      "preview_text": "好的，我叫李明，毕业于北京大学计算机系..."
    }
  ]
}
```

---

### 2.4 用户确认界面 (VoiceSelector)

**职责：**
- 展示每个角色的匹配音色
- 播放试听音频
- 支持手动更换音色
- **支持对话式重新匹配（调用 rematch 模式）**
- 收集用户确认

**界面功能：**
| 功能 | 说明 |
|-----|------|
| 播放试听 | 播放该角色第一句话的合成音频 |
| 更换音色 | 从音色列表中选择其他音色 |
| 重新试听 | 更换音色后重新生成试听 |
| **💬 对话匹配** | 通过自然语言指令重新匹配音色（支持选中定位） |
| 全部确认 | 确认所有角色的音色选择 |

**对话式重匹配流程：**
```
┌─────────────────────────────────────────────────────────────────────────────┐
│  🎧 音色选择界面                                                            │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ ☑ 面试官: 通用男声-沉稳 [▶️ 试听]                        ← 选中     │   │
│  │ ☐ 求职者: Vivi 2.0 [▶️ 试听]                                        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  💬 修改指令: [ 换一个更年轻干练的男声________________________ ] [发送]    │
│                                                                             │
│         │ 调用 VoiceMatcherAgent (rematch 模式)                             │
│         ▼                                                                   │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ ☑ 面试官: 播客男声 [▶️ 试听]                              🆕        │   │
│  │ ☐ 求职者: Vivi 2.0 [▶️ 试听]                                        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  [🔄 重新匹配] [💬 对话匹配] [✅ 确认并进入下一阶段]                        │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

### 2.5 DeepAgent 3: TTSSynthesizerAgent (语音合成 Agent)

**职责：**
- 接收对话列表和音色映射
- 组装合成参数
- 批量调用 TTS API
- 保存和合并音频

**上下文加载（隔离）：**
- 无需加载大型文档
- 仅处理传入的合成任务列表

**输入：**
```json
{
  "dialogue_list": [...],
  "voice_mapping": {
    "面试官": "zh_male_zhubo_mars_bigtts",
    "求职者": "zh_female_vv_uranus_bigtts"
  }
}
```

**处理过程：**
```python
for item in dialogue_list:
    # 组装合成文本
    final_text = item['instruction'] + item['text']
    
    # 调用 TTS API
    audio = tts_api.synthesize(
        text=final_text,
        voice_id=voice_mapping[item['character']],
        context_texts=[item['context']]
    )
    
    # 保存音频
    save_audio(audio, f"dialogue_{item['index']:03d}_{item['character']}.mp3")
```

**输出：**
```
├── dialogue_001_面试官.mp3
├── dialogue_002_求职者.mp3
├── ...
└── dialogue_full.mp3 (合并音频)
```

---

## 三、数据流与状态

### 3.1 数据流图

```
┌──────────────────────────────────────────────────────────────────────────┐
│                              数据流                                       │
└──────────────────────────────────────────────────────────────────────────┘

用户输入 (string)
    │
    ▼
┌─────────────────────┐
│ DialogueAnalyzer    │ ──► DialogueList (JSON)
│ Agent               │     {dialogue_list: [...]}
└─────────────────────┘
    │
    │ [用户确认/编辑]
    ▼
┌─────────────────────┐
│ VoiceMatcher        │ ──► VoiceMappingList (JSON) + 试听音频
│ Agent               │     {voice_mapping: [...]}
└─────────────────────┘
    │
    │ [用户确认]
    ▼
┌─────────────────────┐
│ 工具直接调用         │ ──► 音频文件
│ (批量合成)          │     dialogue_*.mp3
└─────────────────────┘
```

### 3.2 状态流转

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   输入分析    │ ──► │  对话确认    │ ──► │  音色确认    │ ──► │  批量合成    │
│   Agent 1    │     │   用户交互   │     │   用户交互   │     │   工具调用    │
│              │     │              │     │              │     │              │
│ DialogueList │     │ ✏️ 编辑     │     │ 🎧 试听     │     │ 🔄 合成中   │
│              │     │ ✅ 确认     │     │ 🔄 换音色   │     │ ✅ 完成     │
│              │     │             │     │ ✅ 确认     │     │              │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
                            │                    │
                            │    🔙 返回修改      │
                            ◄────────────────────┘
```

---

## 四、代码实现

### 4.1 数据结构

```python
from dataclasses import dataclass
from typing import List, Dict, Optional

@dataclass
class DialogueItem:
    """对话条目"""
    index: int                  # 对话序号
    character: str              # 角色名称
    character_desc: str         # 角色描述（用于匹配音色）
    text: str                   # 对话内容
    instruction: str            # 语音指令，如 "[#用悲伤的语气说]"
    context: str                # 上下文描述，用于 context_texts 参数

@dataclass
class VoiceMapping:
    """音色映射"""
    character: str              # 角色名称
    voice_id: str               # 音色ID
    voice_name: str             # 音色名称
    reason: str                 # 匹配理由
    preview_audio: str          # 试听音频路径
    preview_text: str           # 试听文本（第一句台词）
```

### 4.2 两个 DeepAgent 定义

```python
from langchain_deepagent import create_deep_agent

# Agent 1: 对话分析
dialogue_analyzer_agent = create_deep_agent(
    name="DialogueAnalyzerAgent",
    description="分析用户输入，生成对话列表和语音指令",
    context_files=["豆包2.0指令与上下文使用指南.md"],
    tools=[],  # 纯 LLM 分析，无需工具
    output_schema=DialogueListSchema
)

# Agent 2: 音色匹配
voice_matcher_agent = create_deep_agent(
    name="VoiceMatcherAgent",
    description="为每个角色匹配最佳音色并生成试听",
    context_files=["音色数据库.md"],
    tools=[tts_preview_tool],  # 生成试听音频
    output_schema=VoiceMappingSchema
)
```

### 4.3 分段执行控制器

```python
class TTSPipelineController:
    """TTS 分段执行控制器"""

    def __init__(self):
        self.dialogue_analyzer = dialogue_analyzer_agent
        self.voice_matcher = voice_matcher_agent

        self.dialogue_list = None
        self.voice_mapping = None

    # ==================== 阶段一 ====================

    async def stage1_analyze(self, user_input: str) -> Dict:
        """阶段一：运行 DialogueAnalyzerAgent"""
        result = await self.dialogue_analyzer.run(user_input)
        self.dialogue_list = result['dialogue_list']
        return result

    def stage1_update(self, updated_list: List[Dict]):
        """阶段一：用户编辑对话列表"""
        self.dialogue_list = updated_list

    # ==================== 阶段二 ====================

    async def stage2_match(self) -> Dict:
        """阶段二：运行 VoiceMatcherAgent"""
        result = await self.voice_matcher.run(
            dialogue_list=self.dialogue_list
        )
        self.voice_mapping = result['voice_mapping']
        return result

    def stage2_change_voice(self, character: str, voice_id: str):
        """阶段二：用户更换音色"""
        for mapping in self.voice_mapping:
            if mapping['character'] == character:
                mapping['voice_id'] = voice_id
                # 重新生成试听
                mapping['preview_audio'] = self._regenerate_preview(...)

    # ==================== 阶段三 ====================

    async def stage3_synthesize(self) -> Dict:
        """阶段三：直接调用工具批量合成"""
        return await self._batch_synthesize(
            dialogue_list=self.dialogue_list,
            voice_mapping=self.voice_mapping
        )

    async def _batch_synthesize(self, dialogue_list, voice_mapping) -> Dict:
        """批量合成实现"""
        results = []

        for item in dialogue_list:
            # 组装合成参数
            voice_id = voice_mapping[item['character']]
            final_text = item['instruction'] + item['text']

            # 调用 TTS API
            audio_path = await tts_synthesize_tool(
                text=final_text,
                voice_id=voice_id,
                context_texts=[item['context']]
            )

            results.append(audio_path)

        # 合并音频
        merged_audio = await audio_merge_tool(results)

        return {
            "audio_files": results,
            "merged_audio": merged_audio,
            "status": "completed"
        }
```

### 4.4 API 接口

```python
from fastapi import APIRouter

router = APIRouter(prefix="/tts")

@router.post("/stage1/analyze")
async def stage1_analyze(user_input: str):
    """阶段一：分析输入，返回对话列表"""
    return await controller.stage1_analyze(user_input)

@router.put("/stage1/dialogue")
async def stage1_update(dialogue_list: List[Dict]):
    """阶段一：更新对话列表"""
    controller.stage1_update(dialogue_list)
    return {"status": "updated"}

@router.post("/stage2/match")
async def stage2_match():
    """阶段二：匹配音色，返回试听"""
    return await controller.stage2_match()

@router.put("/stage2/voice/{character}")
async def stage2_change_voice(character: str, voice_id: str):
    """阶段二：更换音色"""
    return controller.stage2_change_voice(character, voice_id)

@router.post("/stage3/synthesize")
async def stage3_synthesize():
    """阶段三：批量合成（工具直接调用）"""
    return await controller.stage3_synthesize()
```

---

## 五、上下文优化效果

### 对比分析

| 方案 | Agent 上下文大小 | 说明 |
|------|------------------|------|
| **单一 Agent** | ~25KB | 指令规则 + 音色库 + 对话历史全部加载 |
| **三个独立 Agent** | 各 ~5KB | 每个 Agent 只加载必需的文档 |

**每个 Agent 节省约 80% 上下文空间**

### 为什么重要

1. **避免上下文溢出**：每个 Agent 只加载必需的文档
2. **提高响应速度**：更少的上下文意味着更快的 LLM 响应
3. **降低成本**：减少 token 消耗
4. **保持专注**：每个 Agent 专注于单一任务

---

## 六、UI 交互与 SSE 事件设计

### 6.1 架构时序图

基于 FastAPI + SSE 的三阶段流式交互：

```mermaid
sequenceDiagram
    participant FE as 前端
    participant API as FastAPI
    participant SSE as SSE Stream
    participant Agent as LangGraph Agent
    participant TTS as TTS 服务

    Note over FE,TTS: 阶段一：对话分析
    FE->>API: POST /tts/sessions/{id}/analyze
    API->>SSE: event: tts:analyze:start
    API->>Agent: DialogueAnalyzerAgent
    loop 流式输出
        Agent-->>SSE: event: tts:analyze:progress
    end
    Agent-->>SSE: event: tts:analyze:complete
    SSE-->>FE: DialogueList

    Note over FE,TTS: 用户编辑确认
    FE->>API: PUT /tts/sessions/{id}/dialogue
    FE->>API: POST /tts/sessions/{id}/dialogue/confirm

    Note over FE,TTS: 阶段二：音色匹配
    API->>SSE: event: tts:match:start
    API->>Agent: VoiceMatcherAgent
    loop 每个角色
        Agent->>TTS: 生成试听
        TTS-->>SSE: event: tts:preview:ready
    end
    Agent-->>SSE: event: tts:match:complete
    SSE-->>FE: VoiceMappingList + 试听 URL

    Note over FE,TTS: 用户选择音色
    FE->>API: PUT /tts/sessions/{id}/voice/{char}
    FE->>API: POST /tts/sessions/{id}/voice/confirm

    Note over FE,TTS: 阶段三：批量合成
    API->>SSE: event: tts:synth:start
    loop 每句台词
        API->>TTS: 合成音频
        TTS-->>SSE: event: tts:synth:progress
    end
    API-->>SSE: event: tts:synth:complete
    SSE-->>FE: 音频文件 URL
```

### 6.2 SSE 事件定义

| 事件类型 | 触发时机 | Payload |
|----------|----------|---------|
| `tts:session:created` | 新建 TTS 任务 | `{session_id, created_at}` |
| `tts:analyze:start` | 开始分析输入 | `{session_id}` |
| `tts:analyze:progress` | 分析进度/流式输出 | `{session_id, chunk?, progress?}` |
| `tts:analyze:complete` | 分析完成 | `{session_id, dialogue_list}` |
| `tts:match:start` | 开始匹配音色 | `{session_id}` |
| `tts:preview:ready` | 单个角色试听生成完成 | `{session_id, character, preview_url}` |
| `tts:match:complete` | 音色匹配完成 | `{session_id, voice_mapping}` |
| `tts:synth:start` | 开始批量合成 | `{session_id, total_count}` |
| `tts:synth:progress` | 单句合成进度 | `{session_id, index, total, audio_url}` |
| `tts:synth:complete` | 全部合成完成 | `{session_id, audio_files, merged_audio}` |
| `tts:error` | 任何阶段错误 | `{session_id, stage, error, message}` |

### 6.3 API 端点设计

```
POST   /api/tts/sessions              # 创建 TTS 会话
GET    /api/tts/sessions/{id}/stream  # SSE 事件流（该会话）
DELETE /api/tts/sessions/{id}         # 取消/删除会话

# 阶段一：对话分析
POST   /api/tts/sessions/{id}/analyze          # 首次分析输入 (analyze 模式)
POST   /api/tts/sessions/{id}/dialogue/refine  # 对话式修改 (refine 模式) 🆕
PUT    /api/tts/sessions/{id}/dialogue         # 手动更新对话列表
POST   /api/tts/sessions/{id}/dialogue/confirm # 确认对话

# 阶段二：音色匹配
POST   /api/tts/sessions/{id}/match            # 首次匹配音色 (match 模式)
POST   /api/tts/sessions/{id}/voice/rematch    # 对话式重匹配 (rematch 模式) 🆕
PUT    /api/tts/sessions/{id}/voice/{char}     # 手动更换角色音色
POST   /api/tts/sessions/{id}/voice/confirm    # 确认音色

# 阶段三：批量合成
POST   /api/tts/sessions/{id}/synthesize       # 批量合成
```

**refine/rematch 请求示例：**

```python
# 对话修改 - 精准模式
POST /api/tts/sessions/{id}/dialogue/refine
{
    "target_indices": [2, 3],           # 可选，指定修改哪些对话
    "instruction": "这两句的语气都改紧张点"
}

# 对话修改 - 智能模式 (LLM 自动识别)
POST /api/tts/sessions/{id}/dialogue/refine
{
    "instruction": "第二句改紧张点，加点结巴"
}

# 音色重匹配 - 精准模式
POST /api/tts/sessions/{id}/voice/rematch
{
    "target_characters": ["面试官"],    # 可选，指定重匹配哪些角色
    "instruction": "换一个更年轻干练的男声"
}

# 音色重匹配 - 智能模式 (LLM 自动识别)
POST /api/tts/sessions/{id}/voice/rematch
{
    "instruction": "面试官的声音太老气了，换年轻点的"
}
```

### 6.4 会话状态机

```
                          ┌─────────────────┐
                          │ refine (修改对话) │
                          └────────┬────────┘
                                   ▼
CREATED → ANALYZING → DIALOGUE_READY → MATCHING → VOICE_READY → SYNTHESIZING → COMPLETED
                          ▲                           │
                          │                    ┌──────┴──────┐
                          │                    │ rematch     │
                          │                    │ (重匹配音色) │
                          │                    └──────┬──────┘
                          │                           ▼
                          └───────── 返回修改 ─────────┘
```

### 6.5 关键数据结构

```python
from pydantic import BaseModel
from typing import List, Optional
from enum import Enum

class SessionStatus(str, Enum):
    CREATED = "created"
    ANALYZING = "analyzing"
    DIALOGUE_READY = "dialogue_ready"
    MATCHING = "matching"
    VOICE_READY = "voice_ready"
    SYNTHESIZING = "synthesizing"
    COMPLETED = "completed"
    ERROR = "error"

class TTSSession(BaseModel):
    """TTS 会话，支持多用户并发"""
    session_id: str
    status: SessionStatus
    user_input: Optional[str] = None
    dialogue_list: Optional[List[DialogueItem]] = None
    voice_mapping: Optional[List[VoiceMapping]] = None
    audio_files: Optional[List[str]] = None
    merged_audio: Optional[str] = None
    error: Optional[str] = None
    created_at: str
    updated_at: str
```

---

## 七、参考资料

- [豆包2.0指令与上下文使用指南](./豆包2.0指令与上下文使用指南.md)
- [音色数据库](./音色数据库.md)
- [音色列表](./音色列表.md)
- [大模型语音合成API](./大模型语音合成API.md)
- [LangGraph 官方文档](https://langchain-ai.github.io/langgraph/)
