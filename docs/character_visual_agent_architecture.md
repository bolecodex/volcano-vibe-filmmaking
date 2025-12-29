# CharacterVisualAgent 架构设计文档

## 概述

**CharacterVisualAgent（人物视觉设计Agent）** 负责根据角色信息和风格锚点生成 AI 绘图提示词，并调用绘图工具生成角色视觉图像。

### 核心功能

1. 接收 `CharacterAgent` 提取的人物信息和 `StyleAnchorAgent` 的风格锚点
2. 融合风格信息，生成符合风格的 AI 绘图提示词
3. 调用 AI 绘图工具生成角色视觉图像

---

## 数据流位置

```
Phase 1 (分析)          Phase 2 (剧本)         Phase 3 (视觉)
─────────────          ────────────          ────────────
CharacterAgent ──┐
                 ├──→ [CharacterVisualAgent] ──→ 角色图像
StyleAnchorAgent ┘
```

---

## 架构图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      CharacterVisualAgent 架构图                             │
└─────────────────────────────────────────────────────────────────────────────┘

                        ┌──────────────────────┐
                        │      输入数据层       │
                        └──────────────────────┘
                                   │
          ┌────────────────────────┼────────────────────────┐
          │                        │                        │
          ▼                        ▼                        ▼
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│ characters.json  │    │ style_anchor.json│    │ worldbuilding.json│
│                  │    │                  │    │   (可选)          │
│ • name           │    │ • anchor_line    │    │ • visual_guidelines│
│ • visual_profile │    │ • dimensions     │    │ • clothing_style   │
│ • appearance     │    │   - 时代         │    │ • color_palette    │
│ • gender         │    │   - 画风         │    │                    │
│ • personality    │    │   - 色调         │    │                    │
└────────┬─────────┘    └────────┬─────────┘    └────────┬─────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
                                 ▼
                  ┌──────────────────────────┐
                  │    CharacterVisualAgent   │
                  │         核心处理层         │
                  └──────────────────────────┘
                                 │
         ┌───────────────────────┼───────────────────────┐
         │                       │                       │
         ▼                       ▼                       ▼
┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
│ PromptGenerator  │  │  StyleMerger     │  │  ImageGenerator  │
│                  │  │                  │  │                  │
│ • 合并视觉信息    │  │ • 风格维度融合    │  │ • 调用绘图API     │
│ • 生成结构化提示词│  │ • 一致性约束     │  │ • 图像保存        │
│ • 中英双语输出   │  │ • 画风适配       │  │ • 结果验证        │
└────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘
         │                     │                     │
         └─────────────────────┼─────────────────────┘
                               │
                               ▼
                  ┌──────────────────────────┐
                  │       输出数据层          │
                  └──────────────────────────┘
                               │
          ┌────────────────────┼────────────────────┐
          │                    │                    │
          ▼                    ▼                    ▼
┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
│ character_visuals│ │    images/       │ │   prompts.md     │
│    .json         │ │                  │ │                  │
│                  │ │ • portrait/      │ │ • 提示词记录     │
│ • prompts        │ │   ├ char_001.png│ │ • 生成参数       │
│ • image_paths    │ │   └ char_002.png│ │ • 修改历史       │
│ • generation_log │ │ • full_body/     │ │                  │
└──────────────────┘ └──────────────────┘ └──────────────────┘

输出目录: phase3_visual/character_visuals/
```

---

## 数据模型

### CharacterVisualRequest（输入）

```python
@dataclass
class CharacterVisualRequest:
    # 角色信息
    character_id: str           # 角色ID
    character_name: str         # 角色名
    visual_profile: Dict        # 视觉档案 (VisualProfile)
    appearance: str             # 外貌描述
    gender: str                 # 性别
    personality: List[str]      # 性格特点
    
    # 风格信息
    style_anchor: Dict          # 风格锚点 (StyleAnchor)
    visual_guidelines: Dict     # 视觉指南 (来自 Worldbuilding)
    
    # Seedream 生成配置
    output_types: List[str]     # 输出类型: ["portrait", "full_body", "expression_sheet"]
    size: str                   # Seedream 分辨率: "2K" / "4K"
    portrait_aspect_ratio: str  # 头像宽高比: "3:4" (竖屏肖像)
    full_body_aspect_ratio: str # 全身宽高比: "9:16" (竖屏全身)
    image_style: str            # 风格覆写 (可选)
```

### CharacterVisualResult（输出）

```python
@dataclass
class CharacterVisualResult:
    character_id: str
    character_name: str
    
    # 生成的提示词
    prompts: Dict[str, str]     # portrait_cn, portrait_en, full_body_cn, full_body_en
    
    # 生成的图像
    images: Dict[str, ImageResult]  # portrait, full_body 的生成结果
    
    # 状态
    status: str                 # "success" / "failed"
    error: Optional[str]        # 错误信息


@dataclass
class ImageResult:
    """单个图像的生成结果"""
    urls: List[str]             # Replicate 返回的图像 URL
    files: List[str]            # 本地保存的文件路径
    generation_type: str        # "txt2img" / "img2img" / "sequence"


@dataclass
class SeedreamConfig:
    """Seedream 4.5 生成配置"""
    size: str                       # "2K" / "4K" / "custom"
    aspect_ratio: str               # "1:1", "3:4", "9:16" 等
    width: Optional[int]            # 自定义宽度 (size="custom"时)
    height: Optional[int]           # 自定义高度 (size="custom"时)
    save_path: Optional[str]        # 本地保存路径
    image_format: str               # "png" / "jpg"


@dataclass
class Img2ImgConfig:
    """图生图配置，用于保持角色一致性"""
    reference_images: List[str]     # 参考图片 URL/Base64 列表 (最多14张)
    size: str                       # "2K" / "4K"
    aspect_ratio: str               # 默认 "match_input_image" 保持原图比例
    save_path: Optional[str]        # 本地保存路径


@dataclass
class ConcurrencyConfig:
    """并发处理配置"""
    max_concurrency: int = 10       # 最大并发数，默认10
    retry_count: int = 3            # 失败重试次数
    retry_delay: float = 1.0        # 重试延迟(秒)
    timeout: float = 300.0          # 单个角色处理超时时间(秒)
```

---

## 处理流程

### 并发架构设计

角色之间没有依赖关系，采用**并发处理**策略，最大并发数为 **10**。每个角色内部（头像→全身照）保持串行。

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         并发处理架构                                         │
└─────────────────────────────────────────────────────────────────────────────┘

                              ┌──────────────────┐
                              │   输入角色列表    │
                              │  [角色1...角色N]  │
                              └────────┬─────────┘
                                       │
                                       ▼
                    ┌─────────────────────────────────────┐
                    │        并发调度器 (Semaphore)        │
                    │          max_concurrency = 10       │
                    └─────────────────────────────────────┘
                                       │
         ┌─────────────┬─────────────┬─┴─┬─────────────┬─────────────┐
         │             │             │   │             │             │
         ▼             ▼             ▼   ▼             ▼             ▼
    ┌─────────┐   ┌─────────┐   ┌─────────┐       ┌─────────┐   ┌─────────┐
    │ Worker1 │   │ Worker2 │   │ Worker3 │  ...  │ Worker9 │   │Worker10 │
    │  角色A  │   │  角色B  │   │  角色C  │       │  角色I  │   │  角色J  │
    └────┬────┘   └────┬────┘   └────┬────┘       └────┬────┘   └────┬────┘
         │             │             │                 │             │
         ▼             ▼             ▼                 ▼             ▼
    ┌─────────┐   ┌─────────┐   ┌─────────┐       ┌─────────┐   ┌─────────┐
    │ 1.提示词 │   │ 1.提示词 │   │ 1.提示词 │       │ 1.提示词 │   │ 1.提示词 │
    │ 2.头像   │   │ 2.头像   │   │ 2.头像   │       │ 2.头像   │   │ 2.头像   │
    │ 3.全身照 │   │ 3.全身照 │   │ 3.全身照 │       │ 3.全身照 │   │ 3.全身照 │
    └────┬────┘   └────┬────┘   └────┬────┘       └────┬────┘   └────┬────┘
         │             │             │                 │             │
         └─────────────┴─────────────┴────────┬────────┴─────────────┘
                                              │
                                              ▼
                              ┌──────────────────────────┐
                              │     汇总结果 & 保存       │
                              │  character_visuals.json  │
                              └──────────────────────────┘
```

### 详细处理流程

```
[START] 开始
    │
    ▼
┌─────────────────────────────────────┐
│ 步骤1: 加载输入数据                  │
│ load_inputs()                       │
│ • 读取 characters.json              │
│ • 读取 style_anchor.json            │
│ • 读取 worldbuilding.json (可选)    │
│ • 筛选目标角色 (主角/配角)           │
└─────────────────┬───────────────────┘
                  │
                  ▼
┌─────────────────────────────────────┐
│ 步骤2: 融合风格信息                  │
│ merge_style()                       │
│ • 解析 StyleAnchor.dimensions       │
│ • 提取 worldbuilding.visual_guidelines│
│ • 生成统一的风格上下文               │
└─────────────────┬───────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ 步骤3: 并发处理角色 (max_concurrency=10)                                     │
│ process_characters_concurrent()                                             │
│                                                                             │
│   for each character (并发执行):                                            │
│   ┌───────────────────────────────────────────────────────────────────────┐ │
│   │ 3.1 generate_prompts_for_character()                                  │ │
│   │     • 获取 visual_profile                                             │ │
│   │     • 调用 LLM 生成提示词                                              │ │
│   │     • 应用风格约束                                                     │ │
│   ├───────────────────────────────────────────────────────────────────────┤ │
│   │ 3.2 generate_portrait() - 文生图                                      │ │
│   │     • 调用 seedream_text_to_image                                     │ │
│   │     • 保存头像到本地 (PNG)                                             │ │
│   │     • 记录头像文件路径                                                 │ │
│   ├───────────────────────────────────────────────────────────────────────┤ │
│   │ 3.3 generate_full_body() - 图生图                                     │ │
│   │     • 读取头像文件转为 Base64 Data URL                                 │ │
│   │     • 传入 Base64 作为 reference_images                               │ │
│   │     • 调用 seedream_image_to_image                                    │ │
│   │     • 保存全身照到本地                                                 │ │
│   └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────┬───────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────┐
│ 步骤4: 汇总并保存结果                │
│ save_results()                      │
│ • 收集所有角色的处理结果             │
│ • 保存 character_visuals.json       │
│ • 生成 README.md                    │
└─────────────────┬───────────────────┘
                  │
                  ▼
              [END] 完成
```

### 并发实现代码示例

```python
import asyncio
from typing import List, Dict
from dataclasses import dataclass

# 并发配置
MAX_CONCURRENCY = 10

@dataclass
class CharacterVisualConfig:
    max_concurrency: int = 10           # 最大并发数
    retry_count: int = 3                # 失败重试次数
    retry_delay: float = 1.0            # 重试延迟(秒)


async def process_single_character(
    character: Dict,
    style_context: Dict,
    semaphore: asyncio.Semaphore
) -> Dict:
    """处理单个角色的完整流程（头像→全身照）"""
    async with semaphore:  # 控制并发数
        character_name = character["name"]
        print(f"🚀 开始处理角色: {character_name}")
        
        try:
            # 3.1 生成提示词
            prompts = await generate_prompts_for_character(character, style_context)
            
            # 3.2 生成头像 (文生图)
            portrait_result = await generate_portrait(
                character_name=character_name,
                prompt=prompts["portrait_en"],
                save_path=f"output/portraits/{character_name}"
            )
            portrait_file = portrait_result["files"][0]
            
            # 3.3 生成全身照 (图生图，依赖头像)
            full_body_result = await generate_full_body(
                character_name=character_name,
                prompt=prompts["full_body_en"],
                portrait_path=portrait_file,  # 使用头像作为参考
                save_path=f"output/full_body/{character_name}"
            )
            
            print(f"✅ 角色处理完成: {character_name}")
            return {
                "character_id": character["id"],
                "character_name": character_name,
                "status": "success",
                "prompts": prompts,
                "portrait": portrait_result,
                "full_body": full_body_result
            }
            
        except Exception as e:
            print(f"❌ 角色处理失败: {character_name}, 错误: {e}")
            return {
                "character_id": character["id"],
                "character_name": character_name,
                "status": "failed",
                "error": str(e)
            }


async def process_characters_concurrent(
    characters: List[Dict],
    style_context: Dict,
    max_concurrency: int = MAX_CONCURRENCY
) -> List[Dict]:
    """并发处理多个角色，最大并发数为 10"""
    
    # 创建信号量控制并发
    semaphore = asyncio.Semaphore(max_concurrency)
    
    # 创建所有角色的处理任务
    tasks = [
        process_single_character(char, style_context, semaphore)
        for char in characters
    ]
    
    # 并发执行所有任务
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # 处理异常结果
    processed_results = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            processed_results.append({
                "character_id": characters[i]["id"],
                "character_name": characters[i]["name"],
                "status": "failed",
                "error": str(result)
            })
        else:
            processed_results.append(result)
    
    return processed_results


async def run_character_visual_agent(
    characters_path: str,
    style_anchor_path: str,
    output_dir: str,
    max_concurrency: int = MAX_CONCURRENCY
):
    """CharacterVisualAgent 主入口"""
    
    # 步骤1: 加载输入数据
    characters = load_characters(characters_path)
    style_anchor = load_style_anchor(style_anchor_path)
    
    # 步骤2: 融合风格信息
    style_context = merge_style(style_anchor)
    
    # 步骤3: 并发处理所有角色
    print(f"📊 开始处理 {len(characters)} 个角色，并发数: {max_concurrency}")
    results = await process_characters_concurrent(
        characters=characters,
        style_context=style_context,
        max_concurrency=max_concurrency
    )
    
    # 步骤4: 汇总并保存结果
    save_results(results, output_dir)
    
    # 统计结果
    success_count = sum(1 for r in results if r["status"] == "success")
    failed_count = len(results) - success_count
    print(f"🎉 处理完成: 成功 {success_count}, 失败 {failed_count}")
    
    return results
```

### 并发执行时序图

```
时间线 ─────────────────────────────────────────────────────────────────────►

角色A  ║══════[提示词]══[头像]══════════[全身照]══════════║
角色B  ║══════[提示词]══[头像]══════════[全身照]══════════║
角色C  ║══════[提示词]══[头像]══════════[全身照]══════════║
角色D  ║══════[提示词]══[头像]══════════[全身照]══════════║
角色E  ║══════[提示词]══[头像]══════════[全身照]══════════║
角色F  ║══════[提示词]══[头像]══════════[全身照]══════════║
角色G  ║══════[提示词]══[头像]══════════[全身照]══════════║
角色H  ║══════[提示词]══[头像]══════════[全身照]══════════║
角色I  ║══════[提示词]══[头像]══════════[全身照]══════════║
角色J  ║══════[提示词]══[头像]══════════[全身照]══════════║
       ├───────────────────────────────────────────────────┤
       │            并发槽位: 10 个角色同时处理              │
       ├───────────────────────────────────────────────────┤
角色K  ·等待·║══════[提示词]══[头像]══[全身照]══║  (有槽位释放后执行)
角色L  ·等待·║══════[提示词]══[头像]══[全身照]══║
...
```

---

## 角色一致性保持策略

### Seedream 图生图 (img2img) 流程

为了保持同一角色在不同图像（头像、全身照、表情包）中的外观一致性，采用**渐进式生成**策略：

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    Seedream 角色一致性生成流程                               │
└─────────────────────────────────────────────────────────────────────────────┘

   Step 1: 文生图               Step 2: 图生图               Step 3: 序列生成
   ─────────────────           ─────────────────           ─────────────────
   
   ┌─────────────┐             ┌─────────────┐             ┌─────────────┐
   │  提示词     │             │头像 Base64  │             │头像 Base64  │
   │  (prompt)   │             │ (portrait)  │             │ (portrait)  │
   └──────┬──────┘             └──────┬──────┘             └──────┬──────┘
          │                           │                           │
          ▼                           ▼                           ▼
   ┌─────────────┐             ┌─────────────┐             ┌─────────────┐
   │ seedream_   │────────────▶│ seedream_   │             │ seedream_   │
   │ text_to_    │             │ image_to_   │             │ generate_   │
   │ image       │             │ image       │             │ sequence    │
   └──────┬──────┘             └──────┬──────┘             └──────┬──────┘
          │                           │                           │
          ▼                           ▼                           ▼
   ┌─────────────┐             ┌─────────────┐             ┌─────────────┐
   │   头像      │             │   全身照    │             │  表情包     │
   │  (portrait) │             │ (full_body) │             │(expressions)│
   │   3:4       │             │    9:16     │             │    1:1      │
   └─────────────┘             └─────────────┘             └─────────────┘

   Seedream 参数:               Seedream 参数:               Seedream 参数:
   • size: "2K"                 • size: "2K"                 • size: "2K"
   • aspect_ratio: "3:4"        • aspect_ratio: "9:16"       • aspect_ratio: "1:1"
   • save_path: portraits/      • reference_images:          • max_images: 4
                                  [头像Base64 Data URL]       • sequential: "auto"
                                • aspect_ratio: 也可用        • reference_images:
                                  "match_input_image"          [头像Base64 Data URL]
```

### Seedream img2img 参数说明

| 参数 | 说明 | 推荐值 |
|------|------|--------|
| `reference_images` | 参考图像 Base64 Data URL | 传入头像的 Base64 编码 |
| `aspect_ratio` | 输出图像宽高比 | `"match_input_image"` 或指定比例 |
| `size` | 分辨率 | `"2K"` (高清) 或 `"4K"` (超高清) |

### Seedream 一致性原理

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      Seedream 4.5 图生图一致性机制                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Seedream 的 image_input 参数:                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │ • 支持最多 14 张参考图像                                                │ │
│  │ • 自动提取图像特征进行风格/角色迁移                                      │ │
│  │ • 无需手动调节 denoising_strength                                       │ │
│  │ • 模型内部自动平衡参考图与提示词的权重                                   │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  一致性策略:                                                                 │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │ 1. 先用 text_to_image 生成高质量头像                                    │ │
│  │ 2. 获取生成的图像 URL                                                   │ │
│  │ 3. 将 URL 作为 reference_images 传入 image_to_image                    │ │
│  │ 4. 使用更详细的全身描述提示词                                           │ │
│  │ 5. Seedream 自动保持角色外观一致性                                      │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  最佳实践:                                                                   │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │ • 头像提示词中明确描述面部特征、发型、配饰                               │ │
│  │ • 全身提示词中保持相同的角色描述，添加服装和姿态                         │ │
│  │ • 使用 "match_input_image" 自动匹配宽高比，或指定更适合全身的比例        │ │
│  │ • 保存头像到本地后，读取并转为 Base64 Data URL 用于图生图               │ │
│  │ • Base64 格式避免了 URL 过期问题，更加稳定可靠                          │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 提示词生成策略

### 分层提示词结构

```
┌───────────────────────────────────────────────────────────────┐
│                    提示词分层结构                              │
├───────────────────────────────────────────────────────────────┤
│                                                               │
│  Layer 1: 质量标签 (Quality)                                  │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │ masterpiece, best quality, highly detailed, 8k          │  │
│  └─────────────────────────────────────────────────────────┘  │
│                           │                                   │
│                           ▼                                   │
│  Layer 2: 风格标签 (Style) ← 来自 StyleAnchor                 │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │ anime style, cel shading, cool color palette,           │  │
│  │ soft lighting, modern urban setting                     │  │
│  └─────────────────────────────────────────────────────────┘  │
│                           │                                   │
│                           ▼                                   │
│  Layer 3: 角色特征 (Character) ← 来自 Character               │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │ 1 girl, 25 years old, long black hair, ponytail,        │  │
│  │ sharp eyes, white lab coat, confident expression        │  │
│  └─────────────────────────────────────────────────────────┘  │
│                           │                                   │
│                           ▼                                   │
│  Layer 4: 构图与背景 (Composition)                            │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │ portrait, upper body, simple background,                │  │
│  │ looking at viewer, professional photography             │  │
│  └─────────────────────────────────────────────────────────┘  │
│                                                               │
└───────────────────────────────────────────────────────────────┘

最终提示词 = Layer1 + Layer2 + Layer3 + Layer4
```

### 提示词生成 Prompt 模板

```yaml
系统指令:
  你是一个专业的 AI 绘画提示词专家。
  你需要根据角色信息和风格要求，生成适合 Seedream 4.5 的提示词。
  Seedream 4.5 是字节跳动的高质量图像生成模型，支持中英文提示词。

输入信息:
  角色名: {character_name}
  性别: {gender}
  视觉档案: {visual_profile}
  外貌描述: {appearance}
  性格特点: {personality}
  
  风格要求:
    时代背景: {style.era}
    画风: {style.art_style}
    色调: {style.color_tone}
    参考: {style.references}

输出要求:
  1. portrait_prompt_en: 英文肖像提示词 (用于 seedream_text_to_image)
  2. portrait_prompt_cn: 中文肖像提示词 (用于记录)
  3. full_body_prompt_en: 英文全身提示词 (用于 seedream_image_to_image)
  
  提示词要求:
  - 使用自然语言描述，Seedream 对自然语言理解能力强
  - 也可使用逗号分隔的标签格式
  - 确保风格一致性
  - 头像和全身提示词中保持角色描述一致
  - 全身提示词添加服装、姿态、背景描述
  
  注: Seedream 不需要 negative_prompt，模型内部已优化
```

---

## 提示词生成示例

### 输入数据

```yaml
角色名: 胡芳
性别: 女
视觉档案:
  age_range: "28-32"
  build: "匀称"
  skin_tone: "白皙"
  face_shape: "鹅蛋脸"
  eyes: "明亮有神"
  hair_length: "中长发"
  hair_style: "马尾"
  hair_color: "黑色"
  default_outfit: "白大褂"
  aura: "干练专业"
  typical_expression: "严肃认真"
  accessories: ["银边眼镜"]

风格要求:
  时代背景: "现代都市"
  画风: "动漫风格"
  色调: "冷色调"
  参考: "新海诚质感"
```

### 生成的提示词

#### portrait_prompt_en（英文肖像提示词）

```
masterpiece, best quality, highly detailed, 8k,
anime style, cel shading, cool color palette, soft lighting, modern urban,
1 girl, solo, 28 years old, chinese woman,
oval face, bright intelligent eyes, black eyes,
black medium-length hair, ponytail, side bangs,
fair skin, slender build,
wearing white lab coat, silver-rimmed glasses,
professional aura, serious expression, confident,
portrait, upper body, simple gradient background,
looking at viewer, sharp focus
```

#### portrait_prompt_cn（中文肖像提示词）

```
杰作，最佳质量，高度细节，8K画质，
动漫风格，赛璐璐着色，冷色调，柔和打光，现代都市，
一位女性，独自，28岁左右，中国女性，
鹅蛋脸，眼神明亮有神，黑色眼睛，
黑色中长发，马尾辫，侧刘海，
白皙肤色，身材匀称，
身穿白大褂，佩戴银边眼镜，
气质干练专业，表情严肃认真，自信，
肖像，上半身，简洁渐变背景，
看向观众，锐利对焦
```

#### full_body_prompt_en（英文全身提示词）

```
masterpiece, best quality, highly detailed, 8k,
anime style, cel shading, cool color palette, soft lighting, modern urban,
1 girl, solo, full body, standing,
28 years old, chinese woman,
oval face, bright intelligent eyes, black eyes,
black medium-length hair, ponytail,
fair skin, slender build, tall,
wearing white lab coat, formal shirt underneath, dark pants, flat shoes,
silver-rimmed glasses,
professional aura, serious expression, arms crossed,
hospital corridor background, clean environment,
sharp focus, depth of field
```

#### 关于 Negative Prompt

> **注意**: Seedream 4.5 不需要 negative_prompt 参数。模型内部已经过优化，能够自动避免常见的图像质量问题。如需使用传统 SD 模型，可参考以下负面提示词模板：
>
> ```
> lowres, bad anatomy, bad hands, text, error, missing fingers, 
> extra digit, fewer digits, cropped, worst quality, low quality, 
> jpeg artifacts, signature, watermark, blurry, deformed
> ```

---

## 绘图工具集成

本项目使用 **即梦 4.5 (Seedream 4.5)** 作为 AI 绘图后端，这是字节跳动推出的高质量图像生成模型，通过 Replicate API 调用。

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    Seedream 4.5 绘图工具集成架构                             │
└─────────────────────────────────────────────────────────────────────────────┘

                    ┌──────────────────────────┐
                    │   agents/image_tools.py   │
                    │    (LangChain Tools)      │
                    └──────────────────────────┘
                                 │
          ┌──────────────────────┼──────────────────────┐
          │                      │                      │
          ▼                      ▼                      ▼
┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
│ seedream_text_   │  │ seedream_image_  │  │ seedream_generate│
│ to_image         │  │ to_image         │  │ _sequence        │
│                  │  │                  │  │                  │
│ • 文生图         │  │ • 图生图         │  │ • 序列生成       │
│ • 生成头像       │  │ • 保持一致性     │  │ • 表情包/动作    │
│ • 2K/4K 分辨率   │  │ • 参考图输入     │  │ • 批量生成       │
└──────────────────┘  └──────────────────┘  └──────────────────┘
          │                      │                      │
          └──────────────────────┼──────────────────────┘
                                 │
                                 ▼
                    ┌──────────────────────────┐
                    │   Replicate API          │
                    │   bytedance/seedream-4.5 │
                    └──────────────────────────┘
```

### 可用的 LangChain Tools

| Tool 名称 | 功能 | 用途 |
|-----------|------|------|
| `seedream_text_to_image` | 文生图 | 生成角色头像 (Step 1) |
| `seedream_image_to_image` | 图生图 | 基于头像生成全身照 (Step 2) |
| `seedream_generate_sequence` | 序列生成 | 生成表情包/动作序列 |

### 配置示例

```yaml
image_generator:
  backend: "seedream"                     # 使用 Seedream 4.5
  api_provider: "replicate"               # 通过 Replicate API 调用
  model: "bytedance/seedream-4.5"
  
  # 环境变量
  env:
    REPLICATE_API_TOKEN: "${REPLICATE_API_TOKEN}"
  
  # 头像生成参数 (txt2img)
  portrait_params:
    size: "2K"                            # 2K (2048px) 或 4K (4096px)
    aspect_ratio: "3:4"                   # 竖屏肖像
    save_format: "png"
  
  # 全身照生成参数 (img2img)
  full_body_params:
    size: "2K"
    aspect_ratio: "9:16"                  # 竖屏全身
    # 注: Seedream 的 img2img 通过 image_input 参数传入参考图
  
  # 序列生成参数
  sequence_params:
    size: "2K"
    aspect_ratio: "1:1"
    max_images: 4                         # 最多生成 15 张
    sequential_image_generation: "auto"
```

### Seedream 参数说明

| 参数 | 说明 | 可选值 |
|------|------|--------|
| `size` | 图像分辨率 | `"2K"` (2048px), `"4K"` (4096px), `"custom"` |
| `aspect_ratio` | 宽高比 | `"1:1"`, `"4:3"`, `"3:4"`, `"16:9"`, `"9:16"`, `"3:2"`, `"2:3"`, `"21:9"`, `"match_input_image"` |
| `image_input` | 参考图像列表 | HTTP URL 或 Base64 Data URL (最多14张) |
| `sequential_image_generation` | 序列生成模式 | `"disabled"`, `"auto"` |
| `max_images` | 最大图像数 | 1-15 |

### 文生图 API 调用示例 (生成头像)

```python
from agents.image_tools import seedream_text_to_image
import json

# 生成角色头像
result = seedream_text_to_image.invoke({
    "prompt": """masterpiece, best quality, highly detailed,
        anime style, cel shading, cool color palette,
        1 girl, 28 years old, chinese woman,
        oval face, bright intelligent eyes,
        black medium-length hair, ponytail,
        wearing white lab coat, silver-rimmed glasses,
        professional aura, serious expression,
        portrait, upper body, simple gradient background""",
    "size": "2K",
    "aspect_ratio": "3:4",
    "save_path": "output/portraits/胡芳"
})

result_data = json.loads(result)
# 获取本地保存的文件路径，用于后续 img2img
portrait_file = result_data["files"][0]  # output/portraits/胡芳/seedream_0.png

# 注: portrait_file 将用于生成全身照时转为 Base64
```

### 图生图 API 调用示例 (生成全身照)

```python
from agents.image_tools import seedream_image_to_image
import json
import base64
from pathlib import Path

def image_to_base64_data_url(image_path: str) -> str:
    """将本地图片转换为 Base64 Data URL"""
    path = Path(image_path)
    suffix = path.suffix.lower()
    mime_type = "image/png" if suffix == ".png" else "image/jpeg"
    
    with open(path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode()
    
    return f"data:{mime_type};base64,{encoded}"


def generate_full_body_from_portrait(
    portrait_path: str,  # 头像本地文件路径
    full_body_prompt: str,
    save_dir: str
) -> dict:
    """基于头像生成全身照，保持角色一致性"""
    
    # 将头像转为 Base64 Data URL
    portrait_base64 = image_to_base64_data_url(portrait_path)
    
    result = seedream_image_to_image.invoke({
        "prompt": full_body_prompt,
        "reference_images": portrait_base64,  # 传入 Base64 作为参考
        "size": "2K",
        "aspect_ratio": "9:16",               # 竖屏全身照
        "save_path": save_dir
    })
    
    return json.loads(result)

# 使用示例
full_body_result = generate_full_body_from_portrait(
    portrait_path="output/portraits/胡芳/seedream_0.png",  # 本地头像文件
    full_body_prompt="""masterpiece, best quality, highly detailed,
        anime style, cel shading, cool color palette,
        1 girl, full body, standing,
        28 years old, chinese woman,
        black medium-length hair, ponytail,
        wearing white lab coat, formal shirt, dark pants,
        professional aura, arms crossed,
        hospital corridor background""",
    save_dir="output/full_body/胡芳"
)
```

### 序列生成 API 调用示例 (生成表情包)

```python
from agents.image_tools import seedream_generate_sequence
import json

# 生成角色表情序列
result = seedream_generate_sequence.invoke({
    "prompt": """character expression sheet, same character,
        1 girl, 28 years old, chinese woman,
        black ponytail, silver-rimmed glasses, white lab coat,
        multiple expressions: happy, sad, angry, surprised,
        portrait, simple white background, anime style""",
    "max_images": 4,
    "size": "2K",
    "aspect_ratio": "1:1",
    "save_path": "output/expressions/胡芳"
})

result_data = json.loads(result)
print(f"生成了 {result_data['count']} 张表情图")
```

### 完整的角色图像生成流程示例

```python
from agents.image_tools import seedream_text_to_image, seedream_image_to_image
import json
import base64
from pathlib import Path


def image_to_base64_data_url(image_path: str) -> str:
    """将本地图片转换为 Base64 Data URL"""
    path = Path(image_path)
    suffix = path.suffix.lower()
    mime_type = "image/png" if suffix == ".png" else "image/jpeg"
    
    with open(path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode()
    
    return f"data:{mime_type};base64,{encoded}"


def generate_character_images(character_name: str, portrait_prompt: str, full_body_prompt: str):
    """完整的角色图像生成流程：头像 → 全身照"""
    
    # Step 1: 生成头像
    portrait_result = seedream_text_to_image.invoke({
        "prompt": portrait_prompt,
        "size": "2K",
        "aspect_ratio": "3:4",
        "save_path": f"output/portraits/{character_name}"
    })
    portrait_data = json.loads(portrait_result)
    portrait_file = portrait_data["files"][0]
    print(f"✅ 头像已生成: {portrait_file}")
    
    # Step 2: 将头像转为 Base64
    portrait_base64 = image_to_base64_data_url(portrait_file)
    
    # Step 3: 基于头像生成全身照 (保持一致性)
    full_body_result = seedream_image_to_image.invoke({
        "prompt": full_body_prompt,
        "reference_images": portrait_base64,  # 使用 Base64 传入
        "size": "2K",
        "aspect_ratio": "9:16",
        "save_path": f"output/full_body/{character_name}"
    })
    full_body_data = json.loads(full_body_result)
    full_body_file = full_body_data["files"][0]
    print(f"✅ 全身照已生成: {full_body_file}")
    
    return {
        "portrait": portrait_file,
        "full_body": full_body_file
    }
```

---

## 输出目录结构

```
phase3_visual/
├── character_visuals/
│   ├── character_visuals.json    # 结果汇总
│   ├── prompts/
│   │   ├── 刘天铎_prompts.md     # 提示词记录
│   │   └── 胡芳_prompts.md
│   ├── images/
│   │   ├── portrait/
│   │   │   ├── 刘天铎_portrait.png
│   │   │   └── 胡芳_portrait.png
│   │   └── full_body/
│   │       ├── 刘天铎_full_body.png
│   │       └── 胡芳_full_body.png
│   └── README.md                 # 生成说明
```

---

## API 接口设计

### 同步处理

```
POST /api/character-visual/generate
Content-Type: application/json

{
    "character_ids": ["刘天铎", "胡芳"],  // 可选，空则处理所有主角/配角
    "output_types": ["portrait", "full_body"],
    "generate_images": true               // false 则只生成提示词
}
```

### 异步处理

```
POST /api/character-visual/generate/async
→ 返回 task_id

GET /api/character-visual/status/{task_id}
→ 返回处理进度和结果
```

---

## 核心组件

| 组件 | 职责 |
|------|------|
| `CharacterVisualAgent` | 主控制器，协调整个流程 |
| `ConcurrentScheduler` | 并发调度器，控制最大并发数为 10 |
| `PromptGenerator` | 提示词生成器，调用 LLM 生成提示词 |
| `StyleMerger` | 风格融合器，整合各来源的风格信息 |
| `SeedreamTools` | Seedream 绘图工具集 (`agents/image_tools.py`) |
| `CharacterVisualState` | 状态管理，跟踪处理进度 |

### Seedream 工具依赖

```python
# agents/image_tools.py 提供的 LangChain Tools
from agents.image_tools import (
    seedream_text_to_image,      # 文生图 - 生成头像
    seedream_image_to_image,     # 图生图 - 生成全身照 (保持一致性)
    seedream_generate_sequence,  # 序列生成 - 表情包/动作序列
    SEEDREAM_TOOLS,              # 工具列表，供 Agent 使用
)

# 环境变量要求
# REPLICATE_API_TOKEN - Replicate API 密钥
```

---

## 更新日志

- 2024-12-29: 添加并发处理架构，支持 10 个角色同时处理，提升批量生成效率
- 2024-12-29: 更新绘图工具为 Seedream 4.5 (agents/image_tools.py)，集成 Replicate API
- 2024-12-29: 添加 img2img 一致性策略，全身照基于头像生成以保持角色一致性
- 2024-12-29: 初始版本，完成架构设计
