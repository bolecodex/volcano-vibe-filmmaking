# 🔧 MCP 服务器实现指南

> novel-project-mcp-server 详细实现方案

## 目录

- [1. 技术选型](#1-技术选型)
- [2. 项目结构](#2-项目结构)
- [3. 核心实现](#3-核心实现)
- [4. 工具定义](#4-工具定义)
- [5. 资源定义](#5-资源定义)
- [6. 后端桥接](#6-后端桥接)
- [7. 配置与部署](#7-配置与部署)
- [8. 测试指南](#8-测试指南)

---

## 1. 技术选型

### 1.1 开发语言

**推荐: TypeScript**

| 方案 | 优点 | 缺点 |
|------|------|------|
| **TypeScript** | MCP 官方 SDK 完善、类型安全、Cursor 原生支持 | 需要 Node.js 运行环境 |
| Python | 与现有后端一致 | MCP SDK 不够成熟 |

### 1.2 传输方式

**推荐: Stdio (标准输入输出)**

```
┌──────────────┐    stdio    ┌──────────────┐
│  Cursor AI   │ ◄────────► │  MCP Server  │
│  (客户端)    │  JSON-RPC   │  (进程)      │
└──────────────┘             └──────────────┘
```

- **Stdio**: 本地进程通信，最简单可靠
- HTTP+SSE: 适合远程服务器，本项目不需要

### 1.3 后端通信

**推荐: HTTP API 调用现有 FastAPI 服务**

```
MCP Server ──HTTP──► FastAPI ──► SQLite
              │
              └──► 复用现有的 db_tools
```

---

## 2. 项目结构

### 2.1 目录结构

```
mcp-server/
├── package.json              # 依赖配置
├── tsconfig.json             # TypeScript 配置
├── .env.example              # 环境变量示例
├── README.md                 # 使用说明
│
├── src/
│   ├── index.ts              # 服务入口
│   ├── server.ts             # MCP 服务器核心
│   │
│   ├── tools/                # 工具定义
│   │   ├── index.ts          # 工具注册
│   │   ├── project.ts        # 项目管理工具
│   │   ├── character.ts      # 角色管理工具
│   │   ├── scene.ts          # 场景管理工具
│   │   ├── shot.ts           # 分镜管理工具
│   │   ├── prop.ts           # 道具管理工具
│   │   ├── screenplay.ts     # 剧本管理工具
│   │   ├── image.ts          # 图片生成工具
│   │   └── style.ts          # 风格管理工具
│   │
│   ├── resources/            # 资源定义
│   │   ├── index.ts          # 资源注册
│   │   └── project.ts        # 项目相关资源
│   │
│   ├── backend/              # 后端桥接
│   │   ├── client.ts         # HTTP 客户端
│   │   ├── types.ts          # 类型定义
│   │   └── config.ts         # 配置管理
│   │
│   └── utils/                # 工具函数
│       ├── logger.ts         # 日志工具
│       └── errors.ts         # 错误处理
│
├── tests/                    # 测试文件
│   ├── tools.test.ts
│   └── integration.test.ts
│
└── scripts/                  # 脚本
    ├── build.sh
    └── dev.sh
```

### 2.2 package.json

```json
{
  "name": "novel-project-mcp-server",
  "version": "1.0.0",
  "description": "MCP Server for Novel-to-Anime Project",
  "main": "dist/index.js",
  "type": "module",
  "scripts": {
    "build": "tsc",
    "start": "node dist/index.js",
    "dev": "tsx watch src/index.ts",
    "test": "vitest",
    "lint": "eslint src/"
  },
  "dependencies": {
    "@modelcontextprotocol/sdk": "^1.0.0",
    "zod": "^3.22.0",
    "node-fetch": "^3.3.0",
    "dotenv": "^16.3.0"
  },
  "devDependencies": {
    "@types/node": "^20.0.0",
    "typescript": "^5.3.0",
    "tsx": "^4.7.0",
    "vitest": "^1.0.0",
    "eslint": "^8.56.0",
    "@typescript-eslint/eslint-plugin": "^6.0.0"
  }
}
```

### 2.3 tsconfig.json

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "forceConsistentCasingInFileNames": true,
    "outDir": "./dist",
    "rootDir": "./src",
    "declaration": true,
    "declarationMap": true,
    "sourceMap": true
  },
  "include": ["src/**/*"],
  "exclude": ["node_modules", "dist", "tests"]
}
```

---

## 3. 核心实现

### 3.1 服务入口 (src/index.ts)

```typescript
#!/usr/bin/env node
/**
 * novel-project-mcp-server 入口
 * 
 * 使用 Stdio 传输与 Cursor 通信
 */

import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { createServer } from "./server.js";
import { loadConfig } from "./backend/config.js";
import { logger } from "./utils/logger.js";

async function main() {
  try {
    // 加载配置
    const config = loadConfig();
    logger.info("配置加载完成", { backendUrl: config.backendUrl });

    // 创建服务器
    const server = createServer(config);

    // 创建传输层
    const transport = new StdioServerTransport();

    // 连接
    await server.connect(transport);
    logger.info("MCP 服务器已启动");

  } catch (error) {
    logger.error("服务器启动失败", error);
    process.exit(1);
  }
}

main();
```

### 3.2 服务器核心 (src/server.ts)

```typescript
/**
 * MCP 服务器核心实现
 */

import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
  ListResourcesRequestSchema,
  ReadResourceRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";

import { registerAllTools, handleToolCall } from "./tools/index.js";
import { registerAllResources, handleResourceRead } from "./resources/index.js";
import { Config } from "./backend/config.js";
import { BackendClient } from "./backend/client.js";

export function createServer(config: Config): Server {
  // 创建后端客户端
  const backendClient = new BackendClient(config.backendUrl);

  // 创建 MCP 服务器
  const server = new Server(
    {
      name: "novel-project-mcp-server",
      version: "1.0.0",
    },
    {
      capabilities: {
        tools: {},
        resources: {},
      },
    }
  );

  // ============ 工具处理 ============

  // 列出所有工具
  server.setRequestHandler(ListToolsRequestSchema, async () => {
    return { tools: registerAllTools() };
  });

  // 调用工具
  server.setRequestHandler(CallToolRequestSchema, async (request) => {
    const { name, arguments: args } = request.params;
    return await handleToolCall(name, args || {}, backendClient);
  });

  // ============ 资源处理 ============

  // 列出所有资源
  server.setRequestHandler(ListResourcesRequestSchema, async () => {
    return { resources: registerAllResources() };
  });

  // 读取资源
  server.setRequestHandler(ReadResourceRequestSchema, async (request) => {
    const { uri } = request.params;
    return await handleResourceRead(uri, backendClient);
  });

  return server;
}
```

---

## 4. 工具定义

### 4.1 工具注册 (src/tools/index.ts)

```typescript
/**
 * 工具注册与路由
 */

import { Tool } from "@modelcontextprotocol/sdk/types.js";
import { BackendClient } from "../backend/client.js";

import { projectTools, handleProjectTool } from "./project.js";
import { characterTools, handleCharacterTool } from "./character.js";
import { sceneTools, handleSceneTool } from "./scene.js";
import { shotTools, handleShotTool } from "./shot.js";
import { propTools, handlePropTool } from "./prop.js";
import { screenplayTools, handleScreenplayTool } from "./screenplay.js";
import { imageTools, handleImageTool } from "./image.js";
import { styleTools, handleStyleTool } from "./style.js";

// 所有工具定义
export function registerAllTools(): Tool[] {
  return [
    ...projectTools,
    ...characterTools,
    ...sceneTools,
    ...shotTools,
    ...propTools,
    ...screenplayTools,
    ...imageTools,
    ...styleTools,
  ];
}

// 工具路由
export async function handleToolCall(
  name: string,
  args: Record<string, unknown>,
  client: BackendClient
): Promise<{ content: Array<{ type: string; text: string }> }> {
  
  // 根据工具名称前缀路由
  if (name.startsWith("project_") || name === "get_project_info" || name === "get_project_stats") {
    return await handleProjectTool(name, args, client);
  }
  
  if (name.startsWith("character_") || name.includes("character")) {
    return await handleCharacterTool(name, args, client);
  }
  
  if (name.startsWith("scene_") || name.includes("scene")) {
    return await handleSceneTool(name, args, client);
  }
  
  if (name.startsWith("shot_") || name.includes("shot")) {
    return await handleShotTool(name, args, client);
  }
  
  if (name.startsWith("prop_") || name.includes("prop")) {
    return await handlePropTool(name, args, client);
  }
  
  if (name.startsWith("screenplay_") || name.includes("screenplay")) {
    return await handleScreenplayTool(name, args, client);
  }
  
  if (name.startsWith("image_") || name.includes("generate")) {
    return await handleImageTool(name, args, client);
  }
  
  if (name.startsWith("style_") || name.includes("style")) {
    return await handleStyleTool(name, args, client);
  }

  return {
    content: [{ type: "text", text: `未知工具: ${name}` }],
  };
}
```

### 4.2 角色工具示例 (src/tools/character.ts)

```typescript
/**
 * 角色管理工具
 */

import { Tool } from "@modelcontextprotocol/sdk/types.js";
import { z } from "zod";
import { BackendClient } from "../backend/client.js";

// ============ 工具定义 ============

export const characterTools: Tool[] = [
  {
    name: "query_characters",
    description: "查询项目角色列表，支持分页和过滤",
    inputSchema: {
      type: "object",
      properties: {
        project_id: {
          type: "string",
          description: "项目 UUID (必填)",
        },
        role_type: {
          type: "string",
          enum: ["protagonist", "supporting", "minor", "extra"],
          description: "角色类型过滤",
        },
        limit: {
          type: "number",
          description: "返回数量限制，默认 50",
        },
        offset: {
          type: "number",
          description: "偏移量，用于分页",
        },
      },
      required: ["project_id"],
    },
  },
  {
    name: "get_character",
    description: "获取单个角色的详细信息",
    inputSchema: {
      type: "object",
      properties: {
        character_id: {
          type: "number",
          description: "角色 ID",
        },
      },
      required: ["character_id"],
    },
  },
  {
    name: "create_character",
    description: "创建新角色。注意：创建前应先查询已有角色，新角色的 prompt 格式必须与已有角色保持一致",
    inputSchema: {
      type: "object",
      properties: {
        project_id: {
          type: "string",
          description: "项目 UUID",
        },
        name: {
          type: "string",
          description: "角色名称 (必填)",
        },
        gender: {
          type: "string",
          enum: ["male", "female", "unknown"],
          description: "性别",
        },
        age: {
          type: "string",
          description: "年龄描述",
        },
        role_type: {
          type: "string",
          enum: ["protagonist", "supporting", "minor", "extra"],
          description: "角色类型",
        },
        personality: {
          type: "string",
          description: "性格特点",
        },
        appearance: {
          type: "string",
          description: "外貌描述",
        },
        background: {
          type: "string",
          description: "背景故事",
        },
        abilities: {
          type: "string",
          description: "能力/技能",
        },
        prompt: {
          type: "string",
          description: "绘画提示词 (重要：格式必须与已有角色一致)",
        },
      },
      required: ["project_id", "name"],
    },
  },
  {
    name: "update_character",
    description: "更新角色信息",
    inputSchema: {
      type: "object",
      properties: {
        character_id: {
          type: "number",
          description: "角色 ID",
        },
        name: { type: "string" },
        gender: { type: "string" },
        age: { type: "string" },
        role_type: { type: "string" },
        personality: { type: "string" },
        appearance: { type: "string" },
        background: { type: "string" },
        abilities: { type: "string" },
        prompt: { type: "string" },
      },
      required: ["character_id"],
    },
  },
  {
    name: "delete_character",
    description: "删除角色 (危险操作，需要 confirm=true)",
    inputSchema: {
      type: "object",
      properties: {
        character_id: {
          type: "number",
          description: "角色 ID",
        },
        confirm: {
          type: "boolean",
          description: "确认删除 (必须为 true)",
        },
      },
      required: ["character_id", "confirm"],
    },
  },
  {
    name: "count_characters",
    description: "统计项目角色数量",
    inputSchema: {
      type: "object",
      properties: {
        project_id: {
          type: "string",
          description: "项目 UUID",
        },
      },
      required: ["project_id"],
    },
  },
  {
    name: "add_shot_character",
    description: "为分镜添加角色关联",
    inputSchema: {
      type: "object",
      properties: {
        shot_id: {
          type: "number",
          description: "分镜 ID",
        },
        character_id: {
          type: "number",
          description: "角色 ID",
        },
        position_hint: {
          type: "string",
          enum: ["left", "center", "right", "background"],
          description: "角色在画面中的位置",
        },
        action: {
          type: "string",
          description: "角色动作描述",
        },
        expression: {
          type: "string",
          description: "角色表情描述",
        },
        is_main_focus: {
          type: "boolean",
          description: "是否为主焦点",
        },
      },
      required: ["shot_id", "character_id"],
    },
  },
  {
    name: "remove_shot_character",
    description: "移除分镜中的角色关联",
    inputSchema: {
      type: "object",
      properties: {
        shot_id: {
          type: "number",
          description: "分镜 ID",
        },
        character_id: {
          type: "number",
          description: "角色 ID",
        },
      },
      required: ["shot_id", "character_id"],
    },
  },
];

// ============ 工具处理 ============

export async function handleCharacterTool(
  name: string,
  args: Record<string, unknown>,
  client: BackendClient
): Promise<{ content: Array<{ type: string; text: string }> }> {
  
  try {
    const result = await client.callTool(name, args);
    
    return {
      content: [
        {
          type: "text",
          text: typeof result === "string" ? result : JSON.stringify(result, null, 2),
        },
      ],
    };
  } catch (error) {
    return {
      content: [
        {
          type: "text",
          text: `工具调用失败: ${error instanceof Error ? error.message : String(error)}`,
        },
      ],
    };
  }
}
```

### 4.3 分镜工具示例 (src/tools/shot.ts)

```typescript
/**
 * 分镜管理工具
 */

import { Tool } from "@modelcontextprotocol/sdk/types.js";
import { BackendClient } from "../backend/client.js";

export const shotTools: Tool[] = [
  {
    name: "query_shots",
    description: "查询场景下的分镜列表",
    inputSchema: {
      type: "object",
      properties: {
        scene_id: {
          type: "number",
          description: "场景 ID (必填)",
        },
        limit: {
          type: "number",
          description: "返回数量限制",
        },
      },
      required: ["scene_id"],
    },
  },
  {
    name: "get_shot",
    description: "获取分镜详情",
    inputSchema: {
      type: "object",
      properties: {
        shot_id: {
          type: "number",
          description: "分镜 ID",
        },
      },
      required: ["shot_id"],
    },
  },
  {
    name: "create_shot",
    description: `创建分镜。重要：创建前必须先执行以下查询：
1. get_scene(scene_id) - 获取场景信息
2. query_characters() - 获取角色列表和 ID
3. query_shots(scene_id) - 查看已有分镜确保连贯性

创建后必须调用 add_shot_character() 关联角色！`,
    inputSchema: {
      type: "object",
      properties: {
        scene_id: {
          type: "number",
          description: "所属场景 ID (必填)",
        },
        shot_number: {
          type: "number",
          description: "分镜序号 (0 表示自动分配)",
        },
        shot_type: {
          type: "string",
          enum: ["extreme_wide", "wide", "full", "medium", "close_up", "extreme_close", "insert", "pov"],
          description: "景别类型",
        },
        camera_angle: {
          type: "string",
          enum: ["eye_level", "high_angle", "low_angle", "dutch_angle", "bird_eye", "worm_eye"],
          description: "相机角度",
        },
        camera_movement: {
          type: "string",
          enum: ["static", "pan", "tilt", "zoom_in", "zoom_out", "dolly", "tracking", "crane", "handheld"],
          description: "相机运动",
        },
        action_description: {
          type: "string",
          description: "动作描述",
        },
        dialogue: {
          type: "string",
          description: "台词内容",
        },
        dialogue_speaker: {
          type: "string",
          description: "说话角色名",
        },
        dialogue_type: {
          type: "string",
          enum: ["dialogue", "os", "vo", "narration"],
          description: "台词类型",
        },
        duration_seconds: {
          type: "number",
          description: "时长(秒)",
        },
        image_prompt: {
          type: "string",
          description: `图片提示词 (必填)，格式：
风格：[项目风格描述]
人物：[角色名1]（参考图1），[角色名2]（参考图2）
场景：[场景名]（参考图N）
画面描述：[构图镜头]；[场景环境]；[人物位置动作]；[光线氛围]`,
        },
        video_prompt: {
          type: "string",
          description: "视频提示词 (必填)，在图片描述基础上增加动态效果描述",
        },
      },
      required: ["scene_id", "image_prompt", "video_prompt"],
    },
  },
  {
    name: "update_shot",
    description: "更新分镜信息",
    inputSchema: {
      type: "object",
      properties: {
        shot_id: {
          type: "number",
          description: "分镜 ID",
        },
        shot_type: { type: "string" },
        camera_angle: { type: "string" },
        camera_movement: { type: "string" },
        action_description: { type: "string" },
        dialogue: { type: "string" },
        dialogue_speaker: { type: "string" },
        duration_seconds: { type: "number" },
        image_prompt: { type: "string" },
        video_prompt: { type: "string" },
      },
      required: ["shot_id"],
    },
  },
  {
    name: "delete_shot",
    description: "删除分镜",
    inputSchema: {
      type: "object",
      properties: {
        shot_id: {
          type: "number",
          description: "分镜 ID",
        },
        confirm: {
          type: "boolean",
          description: "确认删除",
        },
      },
      required: ["shot_id", "confirm"],
    },
  },
  {
    name: "reorder_shots",
    description: "重新排序分镜",
    inputSchema: {
      type: "object",
      properties: {
        scene_id: {
          type: "number",
          description: "场景 ID",
        },
        shot_ids: {
          type: "array",
          items: { type: "number" },
          description: "按新顺序排列的分镜 ID 列表",
        },
      },
      required: ["scene_id", "shot_ids"],
    },
  },
  {
    name: "batch_create_shots",
    description: "批量创建分镜",
    inputSchema: {
      type: "object",
      properties: {
        scene_id: {
          type: "number",
          description: "场景 ID",
        },
        shots_json: {
          type: "string",
          description: "分镜数据 JSON 数组",
        },
      },
      required: ["scene_id", "shots_json"],
    },
  },
];

export async function handleShotTool(
  name: string,
  args: Record<string, unknown>,
  client: BackendClient
): Promise<{ content: Array<{ type: string; text: string }> }> {
  
  try {
    const result = await client.callTool(name, args);
    
    return {
      content: [
        {
          type: "text",
          text: typeof result === "string" ? result : JSON.stringify(result, null, 2),
        },
      ],
    };
  } catch (error) {
    return {
      content: [
        {
          type: "text",
          text: `工具调用失败: ${error instanceof Error ? error.message : String(error)}`,
        },
      ],
    };
  }
}
```

### 4.4 图片生成工具 (src/tools/image.ts)

```typescript
/**
 * 图片生成工具
 * 
 * 注意：图片生成是异步操作，返回任务 ID 而非直接结果
 */

import { Tool } from "@modelcontextprotocol/sdk/types.js";
import { BackendClient } from "../backend/client.js";

export const imageTools: Tool[] = [
  {
    name: "generate_character_image",
    description: "为角色生成 AI 图片 (异步任务，返回任务 ID)",
    inputSchema: {
      type: "object",
      properties: {
        character_id: {
          type: "number",
          description: "角色 ID",
        },
        prompt: {
          type: "string",
          description: "自定义提示词 (可选，默认使用角色的 prompt)",
        },
        model: {
          type: "string",
          enum: ["seedream-4.5", "seedream-4.0", "jimeng-4.5"],
          description: "模型选择，默认 seedream-4.5",
        },
        size: {
          type: "string",
          enum: ["2K", "4K"],
          description: "尺寸，默认 2K",
        },
        aspect_ratio: {
          type: "string",
          enum: ["1:1", "3:4", "4:3", "16:9", "9:16"],
          description: "宽高比",
        },
      },
      required: ["character_id"],
    },
  },
  {
    name: "generate_scene_image",
    description: "为场景生成 AI 图片",
    inputSchema: {
      type: "object",
      properties: {
        scene_id: {
          type: "number",
          description: "场景 ID",
        },
        angle_id: {
          type: "number",
          description: "场景角度 ID (可选)",
        },
        prompt: {
          type: "string",
          description: "自定义提示词",
        },
        model: {
          type: "string",
          description: "模型选择",
        },
      },
      required: ["scene_id"],
    },
  },
  {
    name: "generate_shot_image",
    description: "为分镜生成 AI 图片",
    inputSchema: {
      type: "object",
      properties: {
        shot_id: {
          type: "number",
          description: "分镜 ID",
        },
        prompt: {
          type: "string",
          description: "自定义提示词 (可选，默认使用分镜的 image_prompt)",
        },
        model: {
          type: "string",
          description: "模型选择",
        },
        use_references: {
          type: "boolean",
          description: "是否使用角色/场景参考图",
        },
      },
      required: ["shot_id"],
    },
  },
  {
    name: "get_entity_image_status",
    description: "查询图片生成状态",
    inputSchema: {
      type: "object",
      properties: {
        entity_type: {
          type: "string",
          enum: ["character", "scene", "shot", "prop"],
          description: "实体类型",
        },
        entity_id: {
          type: "number",
          description: "实体 ID",
        },
      },
      required: ["entity_type", "entity_id"],
    },
  },
  {
    name: "batch_generate_shot_images",
    description: "批量生成场景下所有分镜的图片",
    inputSchema: {
      type: "object",
      properties: {
        scene_id: {
          type: "number",
          description: "场景 ID",
        },
        model: {
          type: "string",
          description: "模型选择",
        },
        pending_only: {
          type: "boolean",
          description: "是否只生成未生成的分镜",
        },
      },
      required: ["scene_id"],
    },
  },
];

export async function handleImageTool(
  name: string,
  args: Record<string, unknown>,
  client: BackendClient
): Promise<{ content: Array<{ type: string; text: string }> }> {
  
  try {
    const result = await client.callTool(name, args);
    
    // 图片生成工具返回任务信息
    let response = typeof result === "string" ? result : JSON.stringify(result, null, 2);
    
    // 添加提示信息
    if (name.includes("generate")) {
      response += "\n\n💡 提示: 图片生成是异步任务，可使用 get_entity_image_status 查询状态";
    }
    
    return {
      content: [{ type: "text", text: response }],
    };
  } catch (error) {
    return {
      content: [
        {
          type: "text",
          text: `工具调用失败: ${error instanceof Error ? error.message : String(error)}`,
        },
      ],
    };
  }
}
```

---

## 5. 资源定义

### 5.1 资源注册 (src/resources/index.ts)

```typescript
/**
 * MCP 资源定义
 * 
 * Resources 提供只读数据访问，适合频繁读取的信息
 */

import { Resource } from "@modelcontextprotocol/sdk/types.js";
import { BackendClient } from "../backend/client.js";

// ============ 资源列表 ============

export function registerAllResources(): Resource[] {
  return [
    {
      uri: "project://current/info",
      name: "当前项目信息",
      description: "获取当前项目的基本信息和统计数据",
      mimeType: "application/json",
    },
    {
      uri: "project://current/characters",
      name: "角色列表",
      description: "获取当前项目的所有角色",
      mimeType: "application/json",
    },
    {
      uri: "project://current/scenes",
      name: "场景列表",
      description: "获取当前项目的所有场景",
      mimeType: "application/json",
    },
    {
      uri: "project://current/props",
      name: "道具列表",
      description: "获取当前项目的所有道具",
      mimeType: "application/json",
    },
    {
      uri: "project://current/screenplay",
      name: "项目剧本",
      description: "获取当前项目的剧本内容",
      mimeType: "text/markdown",
    },
    {
      uri: "project://current/style",
      name: "风格锚点",
      description: "获取当前项目的风格设置",
      mimeType: "application/json",
    },
    {
      uri: "project://current/stats",
      name: "项目统计",
      description: "获取当前项目的详细统计信息",
      mimeType: "application/json",
    },
  ];
}

// ============ 资源读取 ============

export async function handleResourceRead(
  uri: string,
  client: BackendClient
): Promise<{ contents: Array<{ uri: string; mimeType: string; text: string }> }> {
  
  try {
    // 解析 URI
    const resourceType = uri.replace("project://current/", "");
    
    let data: unknown;
    let mimeType = "application/json";
    
    switch (resourceType) {
      case "info":
        data = await client.callTool("get_project_info", {});
        break;
        
      case "characters":
        data = await client.callTool("query_characters", { limit: 100 });
        break;
        
      case "scenes":
        data = await client.callTool("query_scenes", { limit: 100 });
        break;
        
      case "props":
        data = await client.callTool("query_props", { limit: 100 });
        break;
        
      case "screenplay":
        data = await client.callTool("get_screenplay", {});
        mimeType = "text/markdown";
        break;
        
      case "style":
        data = await client.callTool("get_style_anchor", {});
        break;
        
      case "stats":
        data = await client.callTool("get_project_stats", {});
        break;
        
      default:
        throw new Error(`未知资源: ${uri}`);
    }
    
    return {
      contents: [
        {
          uri,
          mimeType,
          text: typeof data === "string" ? data : JSON.stringify(data, null, 2),
        },
      ],
    };
  } catch (error) {
    return {
      contents: [
        {
          uri,
          mimeType: "text/plain",
          text: `读取资源失败: ${error instanceof Error ? error.message : String(error)}`,
        },
      ],
    };
  }
}
```

---

## 6. 后端桥接

### 6.1 HTTP 客户端 (src/backend/client.ts)

```typescript
/**
 * 后端 HTTP 客户端
 * 
 * 调用现有的 FastAPI 后端服务
 */

import fetch from "node-fetch";
import { logger } from "../utils/logger.js";

export class BackendClient {
  private baseUrl: string;
  private projectId?: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl.replace(/\/$/, ""); // 移除末尾斜杠
  }

  /**
   * 设置当前项目 ID
   */
  setProjectId(projectId: string) {
    this.projectId = projectId;
    logger.info("设置项目上下文", { projectId });
  }

  /**
   * 调用工具
   */
  async callTool(toolName: string, args: Record<string, unknown>): Promise<unknown> {
    // 自动注入项目 ID
    if (this.projectId && !args.project_id) {
      args.project_id = this.projectId;
    }

    const url = `${this.baseUrl}/api/mcp/${toolName}`;
    
    logger.debug("调用工具", { toolName, args });

    try {
      const response = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(args),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`HTTP ${response.status}: ${errorText}`);
      }

      const result = await response.json();
      logger.debug("工具返回", { toolName, result });
      
      return result;
    } catch (error) {
      logger.error("工具调用失败", { toolName, error });
      throw error;
    }
  }

  /**
   * 健康检查
   */
  async healthCheck(): Promise<boolean> {
    try {
      const response = await fetch(`${this.baseUrl}/health`);
      return response.ok;
    } catch {
      return false;
    }
  }
}
```

### 6.2 配置管理 (src/backend/config.ts)

```typescript
/**
 * 配置管理
 */

import { config as dotenvConfig } from "dotenv";

dotenvConfig();

export interface Config {
  backendUrl: string;
  logLevel: string;
  defaultProjectId?: string;
}

export function loadConfig(): Config {
  return {
    backendUrl: process.env.BACKEND_URL || "http://localhost:8000",
    logLevel: process.env.LOG_LEVEL || "info",
    defaultProjectId: process.env.DEFAULT_PROJECT_ID,
  };
}
```

### 6.3 后端 API 端点 (Python)

需要在现有 FastAPI 后端添加 MCP 端点：

```python
# backend/api/mcp_endpoints.py

from fastapi import APIRouter, HTTPException
from typing import Any, Dict
from backend.db_tools import set_project_context

# 导入所有工具
from backend.db_tools.character_tools import (
    query_characters, get_character, create_character,
    update_character, delete_character, count_characters,
)
from backend.db_tools.scene_tools import (
    query_scenes, get_scene, create_scene,
    update_scene, delete_scene,
)
from backend.db_tools.shot_tools import (
    query_shots, get_shot, create_shot,
    update_shot, delete_shot, reorder_shots,
)
from backend.db_tools.relation_tools import (
    add_shot_character, remove_shot_character,
)
from backend.db_tools.screenplay_tools import (
    get_screenplay, update_screenplay, rewrite_screenplay,
)
from backend.db_tools.image_generation_tools import (
    generate_character_image, generate_scene_image,
    generate_shot_image, get_entity_image_status,
)

router = APIRouter(prefix="/api/mcp", tags=["MCP"])

# 工具映射
TOOL_MAP = {
    # 角色工具
    "query_characters": query_characters,
    "get_character": get_character,
    "create_character": create_character,
    "update_character": update_character,
    "delete_character": delete_character,
    "count_characters": count_characters,
    
    # 场景工具
    "query_scenes": query_scenes,
    "get_scene": get_scene,
    "create_scene": create_scene,
    "update_scene": update_scene,
    "delete_scene": delete_scene,
    
    # 分镜工具
    "query_shots": query_shots,
    "get_shot": get_shot,
    "create_shot": create_shot,
    "update_shot": update_shot,
    "delete_shot": delete_shot,
    "reorder_shots": reorder_shots,
    
    # 关系工具
    "add_shot_character": add_shot_character,
    "remove_shot_character": remove_shot_character,
    
    # 剧本工具
    "get_screenplay": get_screenplay,
    "update_screenplay": update_screenplay,
    "rewrite_screenplay": rewrite_screenplay,
    
    # 图片生成工具
    "generate_character_image": generate_character_image,
    "generate_scene_image": generate_scene_image,
    "generate_shot_image": generate_shot_image,
    "get_entity_image_status": get_entity_image_status,
}


@router.post("/{tool_name}")
async def call_mcp_tool(tool_name: str, args: Dict[str, Any]) -> Any:
    """
    MCP 工具调用端点
    
    统一入口，根据 tool_name 路由到对应的工具函数
    """
    if tool_name not in TOOL_MAP:
        raise HTTPException(status_code=404, detail=f"未知工具: {tool_name}")
    
    tool_func = TOOL_MAP[tool_name]
    
    # 设置项目上下文
    if "project_id" in args:
        set_project_context(args["project_id"])
    
    try:
        # LangChain 工具使用 invoke 方法
        result = tool_func.invoke(args)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

---

## 7. 配置与部署

### 7.1 Cursor 配置

在 Cursor 中配置 MCP 服务器：

**方式 1: 全局配置 (~/.cursor/mcp.json)**

```json
{
  "mcpServers": {
    "novel-project": {
      "command": "node",
      "args": ["/path/to/mcp-server/dist/index.js"],
      "env": {
        "BACKEND_URL": "http://localhost:8000",
        "LOG_LEVEL": "info"
      }
    }
  }
}
```

**方式 2: 项目配置 (.cursor/mcp.json)**

```json
{
  "mcpServers": {
    "novel-project": {
      "command": "npx",
      "args": ["tsx", "./mcp-server/src/index.ts"],
      "env": {
        "BACKEND_URL": "http://localhost:8000"
      }
    }
  }
}
```

### 7.2 环境变量 (.env)

```bash
# MCP Server 配置
BACKEND_URL=http://localhost:8000
LOG_LEVEL=info

# 默认项目 ID (可选)
DEFAULT_PROJECT_ID=da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9
```

### 7.3 启动顺序

```bash
# 1. 启动后端服务
cd /path/to/novel_split
python -m uvicorn backend.server:app --reload --port 8000

# 2. MCP Server 会在 Cursor 启动时自动运行
# 或手动测试:
cd /path/to/mcp-server
npm run dev
```

---

## 8. 测试指南

### 8.1 单元测试

```typescript
// tests/tools.test.ts

import { describe, it, expect, vi } from "vitest";
import { characterTools, handleCharacterTool } from "../src/tools/character.js";

describe("Character Tools", () => {
  it("should have all required tools defined", () => {
    const toolNames = characterTools.map(t => t.name);
    
    expect(toolNames).toContain("query_characters");
    expect(toolNames).toContain("create_character");
    expect(toolNames).toContain("update_character");
    expect(toolNames).toContain("delete_character");
  });

  it("create_character should have required fields", () => {
    const createTool = characterTools.find(t => t.name === "create_character");
    
    expect(createTool?.inputSchema.required).toContain("project_id");
    expect(createTool?.inputSchema.required).toContain("name");
  });
});
```

### 8.2 集成测试

```typescript
// tests/integration.test.ts

import { describe, it, expect, beforeAll, afterAll } from "vitest";
import { BackendClient } from "../src/backend/client.js";

describe("Backend Integration", () => {
  let client: BackendClient;

  beforeAll(() => {
    client = new BackendClient("http://localhost:8000");
    client.setProjectId("test-project-id");
  });

  it("should query characters successfully", async () => {
    const result = await client.callTool("query_characters", {
      limit: 10,
    });

    expect(result).toBeDefined();
    expect(Array.isArray(result.characters) || result.error).toBe(true);
  });

  it("should handle errors gracefully", async () => {
    const result = await client.callTool("get_character", {
      character_id: 99999, // 不存在的 ID
    });

    expect(result.error || result.message).toBeDefined();
  });
});
```

### 8.3 手动测试

使用 MCP Inspector 工具测试：

```bash
# 安装 MCP Inspector
npm install -g @modelcontextprotocol/inspector

# 测试服务器
mcp-inspector ./mcp-server/dist/index.js
```

---

## 附录

### A. 完整工具清单

详见 [MCP 工具参考手册](./mcp_tools_reference.md)

### B. 错误代码

| 代码 | 说明 | 处理方式 |
|------|------|----------|
| 400 | 参数错误 | 检查必填参数 |
| 404 | 资源不存在 | 确认 ID 正确 |
| 409 | 冲突 | 如删除有关联的实体 |
| 500 | 服务器错误 | 检查后端日志 |

### C. 性能建议

1. **批量操作**: 使用 `batch_create_shots` 而非循环调用 `create_shot`
2. **分页查询**: 大量数据使用 `limit` 和 `offset` 分页
3. **异步任务**: 图片生成使用轮询而非同步等待
4. **缓存**: 频繁访问的数据考虑使用 Resources

---

*文档版本: 1.0.0*
*最后更新: 2026-01-27*
