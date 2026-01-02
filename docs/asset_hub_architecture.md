# 🎬 统一素材中心架构设计 (Asset Hub)

> 本文档描述了小说影视化平台的统一素材管理架构，支持图片、视频、音频等多媒体素材的统一管理和关联查询。

## 一、现有架构分析

### 1.1 当前接口分布

| 模块 | 路由前缀 | 素材类型 | 功能 |
|------|---------|---------|------|
| `character_visual` | `/api/character-visual/` | 角色图片 | 头像(portrait)、全身照(full_body)生成 |
| `image_gen` | `/api/image-gen/` | 分镜图片 | 基于会话的对话式图片生成 |
| `storyboard` | `/api/storyboard/` | 分镜数据 | 集/场景/帧管理 |

### 1.2 现有数据模型

```
┌────────────────────────────────────────────────────────────────────────────┐
│                          NovelAnalysis (小说分析记录)                        │
│                    analysis_id: UUID (唯一标识一次分析)                       │
└────────────────────────────────────────────────────────────────────────────┘
           │                        │                         │
           ▼                        ▼                         ▼
┌─────────────────────┐  ┌─────────────────────┐   ┌─────────────────────────┐
│  Character (角色)    │  │   Scene (场景)       │   │ StoryboardScene (分镜场景)│
│  id, analysis_id    │  │   id, analysis_id   │   │   id, analysis_id       │
│  name               │  │   name              │   │   scene_id, scene_name   │
│  prompt (提示词)     │  │   prompt            │   │   location, atmosphere   │
│  front_image_url    │  │   image_url         │   └───────────┬─────────────┘
│  front_image_path   │  │   image_path        │               │
│  image_status       │  │   image_status      │               ▼
└─────────────────────┘  └─────────────────────┘   ┌─────────────────────────┐
                                                    │  StoryboardShot (分镜头)  │
                                                    │   id, storyboard_scene_id│
                                                    │   image_url, image_path  │
                                                    │   video_url, video_path  │
                                                    └───────────┬─────────────┘
                                                                │
                    ┌───────────────────────────────────────────┼───────────────┐
                    ▼                                           ▼               ▼
        ┌───────────────────┐                    ┌────────────────────┐  ┌────────────────────┐
        │  ShotCharacter    │                    │   ShotDialogue     │  │ ShotImageHistory   │
        │  (镜头-角色关联)   │                    │   (镜头对白)        │  │ (图片生成历史)       │
        └───────────────────┘                    └────────────────────┘  └────────────────────┘
```

### 1.3 现有问题

| 问题 | 描述 |
|------|------|
| **职责分散** | 图片生成逻辑分布在多个模块，缺乏统一管理 |
| **模式不统一** | `character_visual` 使用批量生成，`image_gen` 使用会话式对话 |
| **扩展性差** | 新增视频/音频素材需要完全独立的模块 |
| **提示词管理分散** | 不同模块各自管理提示词，无法统一优化和复用 |
| **生成历史缺失** | 角色图片没有历史版本，难以追溯 |
| **角色素材单一** | 每个角色只有1张图片，无法存储多角度、表情包等 |
| **关联查询困难** | 无法方便地查询"角色出现在哪些镜头图片中" |

---

## 二、新架构设计

### 2.1 核心设计理念

采用 **统一素材中心（Asset Hub）** 架构，将所有可生成/可存储的媒体资源抽象为"素材"（Asset），统一管理生命周期。

```
┌─────────────────────────────────────────────────────────────────┐
│                        Asset Hub (素材中心)                       │
├─────────────────────────────────────────────────────────────────┤
│   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│   │  Image Asset │  │  Video Asset │  │  Audio Asset │         │
│   │   图片素材    │  │   视频素材    │  │   音频素材    │         │
│   └──────┬───────┘  └──────┬───────┘  └──────┬───────┘         │
│          │                 │                 │                  │
│          └─────────────────┼─────────────────┘                  │
│                            ▼                                    │
│               ┌────────────────────────┐                        │
│               │   Asset Base Model     │                        │
│               │   (统一素材基类)         │                        │
│               └────────────────────────┘                        │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 素材分类体系

```
Asset (素材)
├── ImageAsset (图片素材)
│   ├── CharacterImage (角色图)
│   │   ├── portrait (头像)
│   │   ├── full_body (全身)
│   │   ├── side_view (侧面)
│   │   ├── back_view (背面)
│   │   └── expression (表情包)
│   ├── SceneImage (场景图)
│   │   ├── background (背景)
│   │   └── environment (环境)
│   └── ShotImage (分镜图)
│       ├── storyboard (分镜草图)
│       └── keyframe (关键帧)
│
├── VideoAsset (视频素材)
│   ├── CharacterVideo (角色视频)
│   │   ├── animation (动作动画)
│   │   ├── intro (角色介绍)
│   │   └── lip_sync (口型同步)
│   ├── SceneVideo (场景视频)
│   │   └── transition (转场)
│   └── ShotVideo (镜头视频)
│       └── clip (片段)
│
└── AudioAsset (音频素材)
    ├── VoiceAsset (语音)
    │   ├── dialogue (对白)
    │   └── narration (旁白)
    ├── SoundAsset (音效)
    │   └── sfx (环境音效)
    └── MusicAsset (音乐)
        └── bgm (背景音乐)
```

---

## 三、数据模型设计

### 3.1 核心表结构

#### 素材主表 (assets)

```sql
CREATE TABLE assets (
    -- 主键
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- 素材类型分类
    asset_type VARCHAR(20) NOT NULL,          -- image / video / audio
    asset_subtype VARCHAR(30) NOT NULL,       -- character / scene / shot
    asset_category VARCHAR(30) NOT NULL,      -- portrait / full_body / keyframe / dialogue
    
    -- 主所有者（素材归属）
    owner_type VARCHAR(30) NOT NULL,          -- character / scene / shot / dialogue
    owner_id INTEGER NOT NULL,
    
    -- 项目归属
    project_id VARCHAR(100),
    analysis_id UUID,
    
    -- 文件信息
    file_path TEXT,                           -- 本地文件路径
    file_url TEXT,                            -- 远程URL
    file_format VARCHAR(20),                  -- png / jpg / mp4 / mp3
    file_size INTEGER,                        -- 文件大小(bytes)
    thumbnail_path TEXT,                      -- 缩略图路径
    duration_ms INTEGER,                      -- 时长(毫秒)，视频/音频用
    
    -- 尺寸信息（图片/视频）
    width INTEGER,
    height INTEGER,
    aspect_ratio VARCHAR(10),                 -- 16:9 / 1:1 / 9:16
    
    -- 生成信息
    generation_mode VARCHAR(30),              -- txt2img / img2img / txt2video / voice_clone
    model_id VARCHAR(100),                    -- 使用的模型ID
    model_version VARCHAR(100),
    prompt_cn TEXT,                           -- 中文提示词
    prompt_en TEXT,                           -- 英文提示词
    negative_prompt TEXT,                     -- 负向提示词
    style_anchor TEXT,                        -- 风格锚点
    generation_params JSON,                   -- 其他生成参数
    generation_time_ms INTEGER,               -- 生成耗时
    
    -- 版本控制
    version INTEGER DEFAULT 1,
    is_current BOOLEAN DEFAULT TRUE,
    parent_id UUID REFERENCES assets(id),     -- 父版本ID（用于迭代）
    
    -- 状态
    status VARCHAR(20) DEFAULT 'pending',     -- pending / generating / completed / failed
    error_message TEXT,
    
    -- 元数据
    metadata JSON,                            -- 扩展元数据
    tags TEXT[],                              -- 标签数组
    
    -- 审计字段
    created_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- 索引
    INDEX idx_owner (owner_type, owner_id),
    INDEX idx_type (asset_type, asset_subtype, asset_category),
    INDEX idx_analysis (analysis_id),
    INDEX idx_status (status),
    INDEX idx_current (is_current)
);
```

#### 素材-实体关联表 (asset_entity_links)

用于支持一个素材关联多个实体（如一张镜头图包含多个角色）。

```sql
CREATE TABLE asset_entity_links (
    id SERIAL PRIMARY KEY,
    asset_id UUID REFERENCES assets(id) ON DELETE CASCADE,
    
    -- 关联实体
    entity_type VARCHAR(30) NOT NULL,         -- character / scene / shot / dialogue
    entity_id INTEGER NOT NULL,
    
    -- 关联类型
    relation_type VARCHAR(30) NOT NULL,       -- owner / appears_in / reference / derived_from
    
    -- 扩展元数据
    metadata JSON,                            -- 如：角色在图中的位置框 {"bbox": [x,y,w,h]}
    confidence FLOAT,                         -- 置信度（AI检测时使用）
    position_hint VARCHAR(50),                -- 位置提示：left / center / right
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- 约束
    UNIQUE (asset_id, entity_type, entity_id, relation_type),
    INDEX idx_entity (entity_type, entity_id),
    INDEX idx_relation (relation_type)
);
```

#### 提示词模板表 (prompt_templates)

```sql
CREATE TABLE prompt_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- 模板分类
    name VARCHAR(100) NOT NULL,
    asset_type VARCHAR(20) NOT NULL,          -- image / video / audio
    asset_subtype VARCHAR(30),                -- character / scene / shot
    asset_category VARCHAR(30),               -- portrait / keyframe
    
    -- 模板内容
    template_cn TEXT NOT NULL,                -- 中文模板（支持变量占位符）
    template_en TEXT,                         -- 英文模板
    negative_template TEXT,                   -- 负向提示词模板
    
    -- 变量定义
    variables JSON,                           -- [{"name": "character_name", "type": "string", "required": true}]
    
    -- 推荐参数
    recommended_model VARCHAR(100),
    recommended_params JSON,
    
    -- 状态
    is_default BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 3.2 关联类型说明

| `relation_type` | 含义 | 示例 |
|-----------------|------|------|
| `owner` | 素材的所有者 | 角色头像属于该角色 |
| `appears_in` | 出现在素材中 | 角色A出现在镜头5的图片中 |
| `reference` | 用作参考 | 生成镜头图时参考了角色头像 |
| `derived_from` | 衍生自 | 表情包衍生自角色头像 |

### 3.3 Pydantic 模型

```python
# backend/models/asset_models.py

from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID


class AssetType(str, Enum):
    """素材大类"""
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"


class AssetSubtype(str, Enum):
    """素材子类"""
    CHARACTER = "character"
    SCENE = "scene"
    SHOT = "shot"


class ImageCategory(str, Enum):
    """图片类别"""
    PORTRAIT = "portrait"           # 头像
    FULL_BODY = "full_body"         # 全身图
    SIDE_VIEW = "side_view"         # 侧面图
    BACK_VIEW = "back_view"         # 背面图
    EXPRESSION = "expression"       # 表情
    BACKGROUND = "background"       # 背景
    ENVIRONMENT = "environment"     # 环境
    KEYFRAME = "keyframe"           # 关键帧
    STORYBOARD = "storyboard"       # 分镜草图


class VideoCategory(str, Enum):
    """视频类别"""
    ANIMATION = "animation"         # 动画
    INTRO = "intro"                 # 介绍视频
    LIP_SYNC = "lip_sync"           # 口型同步
    TRANSITION = "transition"       # 转场
    CLIP = "clip"                   # 片段


class AudioCategory(str, Enum):
    """音频类别"""
    DIALOGUE = "dialogue"           # 对白
    NARRATION = "narration"         # 旁白
    SFX = "sfx"                     # 音效
    BGM = "bgm"                     # 背景音乐


class GenerationMode(str, Enum):
    """生成模式"""
    TXT2IMG = "txt2img"             # 文生图
    IMG2IMG = "img2img"             # 图生图
    INPAINT = "inpaint"             # 局部重绘
    CONTROLNET = "controlnet"       # ControlNet
    TXT2VIDEO = "txt2video"         # 文生视频
    IMG2VIDEO = "img2video"         # 图生视频
    TXT2SPEECH = "txt2speech"       # 文本转语音
    VOICE_CLONE = "voice_clone"     # 音色克隆
    MUSIC_GEN = "music_gen"         # 音乐生成


class AssetStatus(str, Enum):
    """素材状态"""
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class RelationType(str, Enum):
    """关联类型"""
    OWNER = "owner"                 # 所有者
    APPEARS_IN = "appears_in"       # 出现在其中
    REFERENCE = "reference"         # 引用参考
    DERIVED_FROM = "derived_from"   # 衍生自


class AssetBase(BaseModel):
    """素材基础模型"""
    asset_type: AssetType
    asset_subtype: AssetSubtype
    asset_category: str
    
    owner_type: str
    owner_id: int
    
    project_id: Optional[str] = None
    analysis_id: Optional[UUID] = None


class AssetCreate(AssetBase):
    """创建素材请求"""
    generation_mode: Optional[GenerationMode] = None
    model_id: Optional[str] = None
    prompt_cn: Optional[str] = None
    prompt_en: Optional[str] = None
    negative_prompt: Optional[str] = None
    generation_params: Optional[Dict[str, Any]] = None
    reference_asset_id: Optional[UUID] = None
    tags: Optional[List[str]] = None


class AssetInfo(AssetBase):
    """素材信息"""
    id: UUID
    
    file_path: Optional[str] = None
    file_url: Optional[str] = None
    file_format: Optional[str] = None
    file_size: Optional[int] = None
    thumbnail_path: Optional[str] = None
    
    width: Optional[int] = None
    height: Optional[int] = None
    duration_ms: Optional[int] = None
    
    generation_mode: Optional[str] = None
    model_id: Optional[str] = None
    prompt_cn: Optional[str] = None
    
    version: int = 1
    is_current: bool = True
    parent_id: Optional[UUID] = None
    
    status: AssetStatus = AssetStatus.PENDING
    
    tags: List[str] = Field(default_factory=list)
    
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class AssetEntityLinkInfo(BaseModel):
    """素材-实体关联信息"""
    asset_id: UUID
    entity_type: str
    entity_id: int
    relation_type: RelationType
    metadata: Optional[Dict[str, Any]] = None
    confidence: Optional[float] = None


class CharacterAssetView(BaseModel):
    """角色素材视图"""
    character_id: int
    character_name: str
    
    own_assets: Dict[str, List[AssetInfo]] = Field(
        default_factory=dict,
        description="角色自己的素材，按类别分组"
    )
    
    appearances: List[AssetInfo] = Field(
        default_factory=list,
        description="角色出现在其中的素材"
    )
    
    statistics: Dict[str, int] = Field(
        default_factory=dict,
        description="统计信息"
    )
```

---

## 四、服务层架构

### 4.1 整体架构图

```
┌──────────────────────────────────────────────────────────────────┐
│                         API Layer (FastAPI)                       │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐     │
│  │ /api/assets/*  │  │/api/generation/*│  │/api/models/*   │     │
│  │  素材管理       │  │  生成控制       │  │  模型管理       │     │
│  └────────────────┘  └────────────────┘  └────────────────┘     │
├──────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                  Asset Service (素材服务)                     │ │
│  │  - 统一 CRUD 操作                                            │ │
│  │  - 素材检索与过滤                                            │ │
│  │  - 版本管理                                                  │ │
│  │  - 关联查询                                                  │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                               │                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │               Generation Service (生成服务)                   │ │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐              │ │
│  │  │ Image Gen  │ │ Video Gen  │ │ Audio Gen  │              │ │
│  │  │ (图片生成)  │ │ (视频生成)  │ │ (音频生成)  │              │ │
│  │  └─────┬──────┘ └─────┬──────┘ └─────┬──────┘              │ │
│  │        │              │              │                      │ │
│  │        └──────────────┼──────────────┘                      │ │
│  │                       ▼                                      │ │
│  │  ┌──────────────────────────────────────────────────────┐  │ │
│  │  │           ModelRegistry (模型注册表)                   │  │ │
│  │  │  详见: docs/image_model_provider_architecture.md      │  │ │
│  │  └──────────────────────────────────────────────────────┘  │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                               │                                   │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │            Provider Layer (模型提供商层)                      │ │
│  │  ┌────────────────┐ ┌────────────────┐ ┌────────────────┐  │ │
│  │  │ ImageProvider  │ │ VideoProvider  │ │ AudioProvider  │  │ │
│  │  │ (图片模型)      │ │ (视频模型)      │ │ (音频模型)      │  │ │
│  │  └───────┬────────┘ └───────┬────────┘ └───────┬────────┘  │ │
│  │          │                  │                  │            │ │
│  │  ┌───────┴──────┐   ┌──────┴───────┐   ┌──────┴───────┐   │ │
│  │  │ Seedream     │   │ Runway       │   │ ElevenLabs   │   │ │
│  │  │ Flux         │   │ Pika         │   │ Fish Audio   │   │ │
│  │  │ Midjourney   │   │ Kling        │   │ Suno         │   │ │
│  │  └──────────────┘   └──────────────┘   └──────────────┘   │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                   │
├──────────────────────────────────────────────────────────────────┤
│                       Storage Layer (存储层)                       │
│  ┌────────────────────────┐  ┌────────────────────────┐         │
│  │   SQLite/PostgreSQL    │  │    File Storage        │         │
│  │   (素材元数据)          │  │    (素材文件)           │         │
│  └────────────────────────┘  └────────────────────────┘         │
└──────────────────────────────────────────────────────────────────┘
```

### 4.2 与 ImageModelProvider 架构的关系

本文档（Asset Hub）与 `docs/image_model_provider_architecture.md` 是**互补关系**：

| 架构文档 | 职责 | 核心组件 |
|---------|------|---------|
| **Asset Hub** (本文档) | 素材存储与管理 | `Asset`, `AssetService`, `AssetEntityLink` |
| **ImageModelProvider** | 图片生成调用 | `ImageModelProvider`, `ImageModelRegistry` |

**协作流程**：

```
用户请求生成图片
      │
      ▼
┌─────────────────────┐
│  Generation Service │
│  1. 创建 Asset 记录  │ ──────► Asset 表 (status=generating)
│  2. 获取模型 Provider│
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  ImageModelRegistry │  ← 来自 image_model_provider_architecture.md
│  获取指定的 Provider │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  ImageModelProvider │  ← 来自 image_model_provider_architecture.md
│  (如 SeedreamProvider)│
│  调用实际的 AI API   │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  Generation Service │
│  3. 下载/保存图片    │
│  4. 更新 Asset 记录  │ ──────► Asset 表 (status=completed)
│  5. 创建关联记录    │ ──────► AssetEntityLink 表
└─────────────────────┘
```

### 4.3 生成服务中的模型集成示例

```python
# backend/services/generation_service.py

from typing import Optional
from uuid import uuid4

from agents.image_providers import (
    image_model_registry,
    ImageModelProvider,
    GenerationResult,
)
from backend.models.asset_models import Asset, AssetStatus, GenerationMode


class GenerationService:
    """生成服务 - 连接 Asset Hub 与 ModelProvider"""
    
    def __init__(self, session):
        self.session = session
    
    async def generate_image(
        self,
        owner_type: str,
        owner_id: int,
        category: str,
        prompt: str,
        model_id: Optional[str] = None,
        **kwargs
    ) -> Asset:
        """
        生成图片素材
        
        整合了:
        - Asset Hub 的素材管理
        - ImageModelProvider 的模型调用
        """
        
        # 1. 获取模型 Provider (来自 image_model_provider_architecture.md)
        if model_id:
            provider = image_model_registry.get_provider(model_id)
        else:
            provider = image_model_registry.get_default_model()
        
        if not provider:
            raise ValueError("未找到可用的图片生成模型")
        
        model_info = provider.get_model_info()
        
        # 2. 创建 Asset 记录 (来自 asset_hub_architecture.md)
        asset = Asset(
            id=uuid4(),
            asset_type='image',
            asset_subtype=owner_type,
            asset_category=category,
            owner_type=owner_type,
            owner_id=owner_id,
            generation_mode=GenerationMode.TXT2IMG,
            model_id=model_info.model_id,
            prompt_cn=prompt,
            status=AssetStatus.GENERATING,
        )
        self.session.add(asset)
        self.session.flush()
        
        # 3. 调用模型生成 (来自 image_model_provider_architecture.md)
        result: GenerationResult = provider.text_to_image(
            prompt=prompt,
            size=kwargs.get('size', '2K'),
            aspect_ratio=kwargs.get('aspect_ratio', '16:9'),
        )
        
        # 4. 更新 Asset (来自 asset_hub_architecture.md)
        if result.success:
            asset.file_url = result.image_urls[0] if result.image_urls else None
            asset.status = AssetStatus.COMPLETED
            # 下载并保存本地...
        else:
            asset.status = AssetStatus.FAILED
            asset.error_message = result.error
        
        self.session.commit()
        return asset
```

---

## 五、API 设计

### 5.1 素材中心 API

```yaml
# ============ 通用素材操作 ============

GET /api/assets
# 素材列表（支持过滤）
# Query params:
#   - asset_type: image/video/audio
#   - asset_subtype: character/scene/shot
#   - asset_category: portrait/keyframe/...
#   - owner_type: character/scene/shot
#   - owner_id: 123
#   - analysis_id: uuid
#   - status: completed/pending/...
#   - is_current: true/false
#   - limit: 50
#   - offset: 0

GET /api/assets/{asset_id}
# 素材详情

DELETE /api/assets/{asset_id}
# 删除素材

GET /api/assets/{asset_id}/file
# 获取素材文件

GET /api/assets/{asset_id}/thumbnail
# 获取缩略图

GET /api/assets/{asset_id}/history
# 获取版本历史

POST /api/assets/{asset_id}/regenerate
# 重新生成（创建新版本）

POST /api/assets/{asset_id}/set-current
# 设为当前版本

# ============ 图片素材 ============

POST /api/assets/images/generate
# 通用图片生成入口
# Body: {
#   owner_type: "character",
#   owner_id: 42,
#   category: "portrait",
#   mode: "txt2img",
#   model_id: "seedream-4.5",
#   prompt_cn: "...",
#   ...
# }

POST /api/assets/images/character
# 角色图片生成（简化入口）

POST /api/assets/images/scene
# 场景图片生成

POST /api/assets/images/shot
# 分镜图片生成

# ============ 视频素材 ============

POST /api/assets/videos/generate
# 通用视频生成

POST /api/assets/videos/character
# 角色视频生成

POST /api/assets/videos/shot
# 镜头视频生成

# ============ 音频素材 ============

POST /api/assets/audio/generate
# 通用音频生成

POST /api/assets/audio/voice
# 语音合成

POST /api/assets/audio/sfx
# 音效生成

POST /api/assets/audio/music
# 背景音乐生成

# ============ 实体关联查询 ============

GET /api/assets/by-entity
# 按实体查询素材
# Query: entity_type=character&entity_id=42&relation=appears_in

GET /api/assets/characters/{character_id}/all
# 获取角色的所有素材（直属 + 出镜）

GET /api/assets/characters/{character_id}/own
# 获取角色直属素材

GET /api/assets/characters/{character_id}/appearances
# 获取角色出镜的所有镜头素材

GET /api/assets/shots/{shot_id}/all
# 获取镜头的所有素材（图片 + 视频 + 音频）

# ============ 生成控制 ============

POST /api/generation/sessions
# 创建对话式生成会话

GET /api/generation/sessions/{session_id}
# 获取会话信息

POST /api/generation/sessions/{session_id}/chat
# 对话生成

GET /api/generation/sessions/{session_id}/history
# 获取对话历史

# ============ 提示词管理 ============

GET /api/prompts/templates
# 获取提示词模板列表

GET /api/prompts/templates/{template_id}
# 获取模板详情

POST /api/prompts/optimize
# 提示词优化

POST /api/prompts/translate
# 提示词翻译（中英互译）

# ============ 模型配置 ============

GET /api/models
# 获取可用模型列表

GET /api/models/{model_id}
# 获取模型详情

GET /api/models/{model_id}/params
# 获取模型参数说明
```

### 5.2 响应模型

```python
# backend/models/asset_responses.py

class AssetListResponse(BaseModel):
    """素材列表响应"""
    success: bool
    message: str
    total: int
    assets: List[AssetInfo]


class AssetDetailResponse(BaseModel):
    """素材详情响应"""
    success: bool
    message: str
    asset: Optional[AssetInfo] = None
    links: List[AssetEntityLinkInfo] = Field(default_factory=list)


class AssetGenerateResponse(BaseModel):
    """素材生成响应"""
    success: bool
    message: str
    asset_id: Optional[UUID] = None
    task_id: Optional[str] = None  # 异步任务ID
    status: AssetStatus = AssetStatus.PENDING


class CharacterAssetsResponse(BaseModel):
    """角色素材响应"""
    success: bool
    message: str
    data: Optional[CharacterAssetView] = None


class AssetHistoryResponse(BaseModel):
    """素材历史响应"""
    success: bool
    message: str
    current_version: int
    total_versions: int
    history: List[AssetInfo]
```

---

## 六、关联查询示例

### 6.1 获取角色的完整素材视图

```python
async def get_character_full_asset_view(
    character_id: int,
    session: Session
) -> CharacterAssetView:
    """获取角色相关的所有素材"""
    
    from backend.models.analysis_db import Character
    
    # 1. 获取角色信息
    character = session.query(Character).get(character_id)
    if not character:
        raise HTTPException(404, "角色不存在")
    
    # 2. 获取角色自己的素材
    own_assets = session.query(Asset).filter(
        Asset.owner_type == 'character',
        Asset.owner_id == character_id,
        Asset.is_current == True
    ).all()
    
    # 按类别分组
    own_by_category = {}
    for asset in own_assets:
        cat = asset.asset_category
        if cat not in own_by_category:
            own_by_category[cat] = []
        own_by_category[cat].append(AssetInfo.from_orm(asset))
    
    # 3. 获取角色出镜的素材
    appearance_links = session.query(AssetEntityLink).filter(
        AssetEntityLink.entity_type == 'character',
        AssetEntityLink.entity_id == character_id,
        AssetEntityLink.relation_type == 'appears_in'
    ).all()
    
    appearance_asset_ids = [link.asset_id for link in appearance_links]
    appearance_assets = []
    if appearance_asset_ids:
        appearance_assets = session.query(Asset).filter(
            Asset.id.in_(appearance_asset_ids),
            Asset.is_current == True
        ).all()
    
    # 4. 统计信息
    stats = {
        "own_image_count": len([a for a in own_assets if a.asset_type == 'image']),
        "own_video_count": len([a for a in own_assets if a.asset_type == 'video']),
        "appearance_count": len(appearance_assets),
        "total_versions": session.query(Asset).filter(
            Asset.owner_type == 'character',
            Asset.owner_id == character_id
        ).count()
    }
    
    return CharacterAssetView(
        character_id=character_id,
        character_name=character.name,
        own_assets=own_by_category,
        appearances=[AssetInfo.from_orm(a) for a in appearance_assets],
        statistics=stats
    )
```

### 6.2 获取镜头的所有关联素材

```python
async def get_shot_all_assets(
    shot_id: int,
    session: Session
) -> Dict[str, Any]:
    """获取镜头的所有素材（图片、视频、音频）"""
    
    # 1. 获取镜头直属素材
    shot_assets = session.query(Asset).filter(
        Asset.owner_type == 'shot',
        Asset.owner_id == shot_id,
        Asset.is_current == True
    ).all()
    
    # 2. 获取该镜头中出现的角色
    from backend.models.analysis_db import ShotCharacter
    shot_chars = session.query(ShotCharacter).filter(
        ShotCharacter.shot_id == shot_id
    ).all()
    
    # 3. 获取这些角色的参考图片
    character_refs = {}
    for sc in shot_chars:
        if sc.character_id:
            char_portrait = session.query(Asset).filter(
                Asset.owner_type == 'character',
                Asset.owner_id == sc.character_id,
                Asset.asset_category == 'portrait',
                Asset.is_current == True
            ).first()
            if char_portrait:
                character_refs[sc.character_name] = AssetInfo.from_orm(char_portrait)
    
    # 4. 按类型组织
    return {
        "shot_id": shot_id,
        "images": [AssetInfo.from_orm(a) for a in shot_assets if a.asset_type == 'image'],
        "videos": [AssetInfo.from_orm(a) for a in shot_assets if a.asset_type == 'video'],
        "audios": [AssetInfo.from_orm(a) for a in shot_assets if a.asset_type == 'audio'],
        "character_references": character_refs,
        "characters_in_shot": [sc.character_name for sc in shot_chars]
    }
```

### 6.3 生成镜头图片时自动记录角色关联

```python
async def generate_shot_image(
    shot_id: int,
    prompt: str,
    model_id: str,
    session: Session
) -> Asset:
    """生成镜头图片并自动记录角色关联"""
    
    # 1. 获取镜头中的角色
    from backend.models.analysis_db import ShotCharacter
    shot_chars = session.query(ShotCharacter).filter(
        ShotCharacter.shot_id == shot_id
    ).all()
    
    # 2. 创建素材记录
    asset = Asset(
        asset_type='image',
        asset_subtype='shot',
        asset_category='keyframe',
        owner_type='shot',
        owner_id=shot_id,
        prompt_cn=prompt,
        model_id=model_id,
        status='generating'
    )
    session.add(asset)
    session.flush()
    
    # 3. 记录角色关联
    for sc in shot_chars:
        link = AssetEntityLink(
            asset_id=asset.id,
            entity_type='character',
            entity_id=sc.character_id or 0,
            relation_type='appears_in',
            metadata={"character_name": sc.character_name}
        )
        session.add(link)
    
    # 4. 调用生成服务...
    # result = await image_gen_service.generate(...)
    
    # 5. 更新素材信息
    # asset.file_url = result.image_url
    # asset.status = 'completed'
    
    session.commit()
    return asset
```

---

## 七、完整关联示意图

```
┌────────────────────────────────────────────────────────────────────────────────┐
│                               Character (角色)                                   │
│                                  id = 42                                         │
│                              name = "林动"                                        │
└────────────────────────────────────────────────────────────────────────────────┘
                                      │
           ┌──────────────────────────┼──────────────────────────┐
           │                          │                          │
           ▼                          ▼                          ▼
┌─────────────────────┐   ┌─────────────────────┐   ┌─────────────────────┐
│  Asset: 角色头像     │   │  Asset: 角色全身图   │   │  Asset: 表情包 x5    │
│  owner=character:42 │   │  owner=character:42 │   │  owner=character:42 │
│  category=portrait  │   │  category=full_body │   │  category=expression│
│  type=image         │   │  type=image         │   │  type=image         │
│  version=3          │   │  version=1          │   │  version=1          │
└─────────────────────┘   └─────────────────────┘   └─────────────────────┘
           │
           │ (作为参考图生成镜头图)
           ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                             AssetEntityLink 关联表                                │
├─────────────────────────────────────────────────────────────────────────────────┤
│  asset_id=A001, entity=character:42, relation=appears_in, meta={pos:"left"}      │
│  asset_id=A001, entity=character:15, relation=appears_in, meta={pos:"right"}     │
│  asset_id=A002, entity=character:42, relation=appears_in                         │
│  asset_id=A003, entity=character:42, relation=appears_in                         │
│  asset_id=A001, entity=dialogue:88, relation=owner        ← 镜头对白音频归属      │
└─────────────────────────────────────────────────────────────────────────────────┘
                                      │
           ┌──────────────────────────┼──────────────────────────┐
           │                          │                          │
           ▼                          ▼                          ▼
┌─────────────────────┐   ┌─────────────────────┐   ┌─────────────────────┐
│  Asset A001         │   │  Asset A002         │   │  Asset A003         │
│  镜头5 关键帧        │   │  镜头5 视频片段      │   │  镜头12 关键帧       │
│  owner=shot:5       │   │  owner=shot:5       │   │  owner=shot:12      │
│  type=image         │   │  type=video         │   │  type=image         │
│  category=keyframe  │   │  category=clip      │   │  category=keyframe  │
│                     │   │                     │   │                     │
│  ★ 林动 在左侧      │   │  ★ 林动 出镜        │   │  ★ 林动 出镜        │
│  ★ 小炎 在右侧      │   │                     │   │                     │
└─────────────────────┘   └─────────────────────┘   └─────────────────────┘
           │
           ▼
┌─────────────────────┐
│  Asset: 对白音频     │
│  owner=dialogue:88  │
│  type=audio         │
│  category=dialogue  │
│  speaker="林动"      │
└─────────────────────┘
```

---

## 八、迁移策略

### 阶段一：基础设施（1-2周）
1. 创建新的 `assets` 和 `asset_entity_links` 表
2. 创建 `AssetService` 统一服务层
3. 创建新的 API 路由 `/api/assets/`

### 阶段二：数据迁移（1周）
1. 迁移 `Character.front_image_*` 到 `assets` 表
2. 迁移 `Scene.image_*` 到 `assets` 表
3. 迁移 `StoryboardShot.image_*` 和 `ShotImageHistory` 到 `assets` 表
4. 生成 `asset_entity_links` 关联记录

### 阶段三：API 替换（2周）
1. 新增 `/api/assets/` 系列接口
2. 旧接口内部调用新服务
3. 旧接口标记为 Deprecated

### 阶段四：扩展素材类型（按需）
1. 实现视频素材生成
2. 实现音频素材生成
3. 集成对应的 AI 服务提供商

### 阶段五：清理旧代码
1. 前端迁移到新接口
2. 移除旧的 `character_visual` 和部分 `image_gen` 代码
3. 移除冗余数据库字段

---

## 九、优势对比

| 特性 | 现有架构 | 新架构 |
|------|---------|--------|
| **统一性** | 分散在多个模块 | 统一素材中心 |
| **扩展性** | 新增类型需新模块 | 只需新增子类型 |
| **角色素材** | 只有1张图片 | 支持多张多类型 |
| **版本历史** | 仅镜头有历史 | 统一版本管理 |
| **关联查询** | 需多表联合 | 统一关联表 |
| **提示词管理** | 分散管理 | 统一模板 |
| **API一致性** | 接口风格不一 | RESTful 一致性 |
| **角色出镜查询** | 复杂JOIN | 直接查关联表 |

---

## 十、附录

### A. 生成模式枚举完整定义

```python
class GenerationMode(str, Enum):
    """生成模式枚举"""
    # 图片生成
    TXT2IMG = "txt2img"           # 文生图
    IMG2IMG = "img2img"           # 图生图
    INPAINT = "inpaint"           # 局部重绘
    OUTPAINT = "outpaint"         # 外扩
    UPSCALE = "upscale"           # 超分辨率
    CONTROLNET = "controlnet"     # ControlNet
    STYLE_TRANSFER = "style_transfer"  # 风格迁移
    
    # 视频生成
    TXT2VIDEO = "txt2video"       # 文生视频
    IMG2VIDEO = "img2video"       # 图生视频
    VIDEO2VIDEO = "video2video"   # 视频转视频
    
    # 音频生成
    TXT2SPEECH = "txt2speech"     # 文本转语音
    VOICE_CLONE = "voice_clone"   # 音色克隆
    SPEECH2SPEECH = "speech2speech"  # 变声
    MUSIC_GEN = "music_gen"       # 音乐生成
    SFX_GEN = "sfx_gen"           # 音效生成
```

### B. 素材状态流转

```
                    ┌───────────────┐
                    │   pending     │
                    │   (待处理)     │
                    └───────┬───────┘
                            │ 开始生成
                            ▼
                    ┌───────────────┐
                    │  generating   │
                    │   (生成中)     │
                    └───────┬───────┘
                            │
              ┌─────────────┴─────────────┐
              │ 成功                       │ 失败
              ▼                           ▼
      ┌───────────────┐           ┌───────────────┐
      │  completed    │           │    failed     │
      │   (已完成)     │           │    (失败)     │
      └───────────────┘           └───────────────┘
              │
              │ 重新生成
              ▼
      ┌───────────────┐
      │  新版本素材    │
      │  version+1    │
      └───────────────┘
```

---

## 十一、相关文档

| 文档 | 说明 |
|------|------|
| [image_model_provider_architecture.md](./image_model_provider_architecture.md) | 画图模型提供者架构，详细描述 `ImageModelProvider` 抽象和多模型支持 |
| [novel_to_anime_architecture_guide.md](./novel_to_anime_architecture_guide.md) | 整体项目架构指南 |
| [storyboard_agent_architecture.md](./storyboard_agent_architecture.md) | 分镜生成 Agent 架构 |
| [character_visual_agent_architecture.md](./character_visual_agent_architecture.md) | 角色视觉生成 Agent 架构 |

### 架构文档关系图

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    Novel-to-Anime 架构文档体系                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │             novel_to_anime_architecture_guide.md                  │   │
│  │                      (整体架构指南)                                │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                │                                         │
│           ┌────────────────────┼────────────────────┐                   │
│           │                    │                    │                   │
│           ▼                    ▼                    ▼                   │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐         │
│  │ Phase 1-2 Agents│  │  Phase 3 Visual │  │  Phase 4 Media  │         │
│  │ 分析/剧本 Agent │  │   视觉生成       │  │   媒体生成       │         │
│  └─────────────────┘  └────────┬────────┘  └────────┬────────┘         │
│                                │                    │                   │
│                    ┌───────────┴───────────┐        │                   │
│                    ▼                       ▼        ▼                   │
│           ┌─────────────────┐     ┌─────────────────────────┐          │
│           │ character_visual│     │   asset_hub_architecture │◄─本文档  │
│           │ _agent_arch.md  │     │        (素材中心)         │          │
│           └─────────────────┘     └────────────┬────────────┘          │
│                                                │                        │
│                                                ▼                        │
│                                   ┌─────────────────────────┐          │
│                                   │ image_model_provider    │          │
│                                   │ _architecture.md        │          │
│                                   │   (画图模型抽象层)        │          │
│                                   └─────────────────────────┘          │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

*文档版本: 1.0*
*创建日期: 2025-01-02*
*最后更新: 2025-01-02*
*作者: AI Assistant*

