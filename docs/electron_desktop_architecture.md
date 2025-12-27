# 🖥️ Novel-to-Anime 桌面应用架构设计

> 基于 Electron 的跨平台桌面应用架构设计文档

## 目录

- [1. 概述](#1-概述)
- [2. 系统架构](#2-系统架构)
- [3. 技术栈选型](#3-技术栈选型)
- [4. 项目结构](#4-项目结构)
- [5. 核心模块设计](#5-核心模块设计)
- [6. UI/UX 设计](#6-uiux-设计)
- [7. 数据流设计](#7-数据流设计)
- [8. IPC 通信协议](#8-ipc-通信协议)
- [9. 状态管理](#9-状态管理)
- [10. 部署与打包](#10-部署与打包)
- [附录 D: 项目文件夹结构](#附录-d-项目文件夹结构)
- [附录 E: FastAPI 路由完整清单](#附录-e-fastapi-路由完整清单)
- [附录 F: React 组件示例](#附录-f-react-组件示例)
- [附录 G: 依赖清单](#附录-g-依赖清单)

---

## 1. 概述

### 1.1 项目目标

将现有的 Python 小说改编动漫剧本系统封装为桌面应用，提供：

- 📂 **直观的文件输入**：拖拽、选择、粘贴等多种输入方式
- 📊 **实时可视化**：处理进度、分析结果、剧本预览
- 🎛️ **交互式审核**：人工审核点的可视化操作
- 📤 **多格式输出**：JSON、Fountain、TXT、图片等
- 💾 **项目管理**：保存、恢复、历史记录

### 1.2 架构原则

```
┌─────────────────────────────────────────────────────────────────┐
│                         设计原则                                 │
├─────────────────────────────────────────────────────────────────┤
│  1. 前后端分离：Electron + Python 双进程架构                      │
│  2. 响应式设计：支持不同屏幕尺寸                                   │
│  3. 实时反馈：WebSocket/IPC 实时通信                             │
│  4. 离线优先：核心功能离线可用                                    │
│  5. 可扩展性：插件化架构，支持自定义 Agent                        │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. 系统架构

### 2.1 整体架构图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           Electron Desktop App                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                       渲染进程 (Renderer Process)                     │   │
│  │  ┌─────────────────────────────────────────────────────────────┐   │   │
│  │  │                    React 18 + TypeScript 前端                  │   │   │
│  │  │                                                             │   │   │
│  │  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │   │   │
│  │  │  │  输入面板  │  │ 处理面板  │  │ 预览面板  │  │ 输出面板  │  │   │   │
│  │  │  │  Input   │  │ Process  │  │ Preview  │  │ Output   │  │   │   │
│  │  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘  │   │   │
│  │  │                                                             │   │   │
│  │  │  ┌────────────────────────────────────────────────────────┐ │   │   │
│  │  │  │          状态管理 (Zustand) + React Query              │ │   │   │
│  │  │  └────────────────────────────────────────────────────────┘ │   │   │
│  │  │                                                             │   │   │
│  │  │  ┌────────────────────────────────────────────────────────┐ │   │   │
│  │  │  │    通信服务: Axios (REST) | EventSource (SSE) | WS     │ │   │   │
│  │  │  └────────────────────────────────────────────────────────┘ │   │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                              IPC Bridge                                     │
│                                    │                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                       主进程 (Main Process)                          │   │
│  │                                                                     │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐  │   │
│  │  │ 窗口管理器    │  │ 文件系统管理  │  │ Python 进程管理器        │  │   │
│  │  │ WindowManager│  │ FileManager  │  │ PythonBridge            │  │   │
│  │  └──────────────┘  └──────────────┘  └──────────────────────────┘  │   │
│  │                                             │                       │   │
│  │  ┌──────────────┐  ┌──────────────┐        │                       │   │
│  │  │ 菜单/快捷键   │  │ 本地存储管理  │        │                       │   │
│  │  │ MenuManager  │  │ StorageManager│       │                       │   │
│  │  └──────────────┘  └──────────────┘        │                       │   │
│  └─────────────────────────────────────────────│───────────────────────┘   │
│                                                │                            │
└────────────────────────────────────────────────│────────────────────────────┘
                                                 │
                        ┌────────────────────────┼────────────────────────┐
                        │                        │                        │
                   REST API              SSE (EventSource)           WebSocket
                  /api/*                 /stream/*                    /ws/*
                  (请求-响应)             (服务端推送)                 (双向通信)
                        │                        │                        │
                        └────────────────────────┼────────────────────────┘
                                                 │
                                                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        FastAPI Backend (Python 3.11+)                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      FastAPI + Uvicorn ASGI Server                   │   │
│  │  ┌────────────────┐ ┌────────────────┐ ┌────────────────┐          │   │
│  │  │ REST Router    │ │ SSE Endpoints  │ │ WS Endpoints   │          │   │
│  │  │ /api/*         │ │ /stream/*      │ │ /ws/*          │          │   │
│  │  └────────────────┘ └────────────────┘ └────────────────┘          │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│  ┌─────────────────────────────────┼────────────────────────────────────┐  │
│  │                     Workflow Manager + Background Tasks              │  │
│  │                                 ▼                                    │  │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐    │  │
│  │  │ Novel Agent│  │ Character  │  │ Screenplay │  │ Visual     │    │  │
│  │  │            │  │ Agent      │  │ Agent      │  │ Agent      │    │  │
│  │  └────────────┘  └────────────┘  └────────────┘  └────────────┘    │  │
│  │                                                                      │  │
│  │                     LangGraph Workflow Engine                        │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                        LLM Provider Layer                            │   │
│  │   OpenRouter | OpenAI | Anthropic | DeepSeek | 本地模型              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 进程通信架构

```
┌──────────────────┐           IPC            ┌──────────────────┐
│   Renderer       │◄────────────────────────►│      Main        │
│   (React App)    │                          │    (Node.js)     │
└────────┬─────────┘                          └────────┬─────────┘
         │                                             │
         │                                      (启动/管理 Python)
         │                                             │
         │    ┌────────────────────────────────────────┘
         │    │
         │    │   ┌─────────────────────────────────────────────┐
         │    │   │            FastAPI Backend                   │
         │    │   │                                              │
         ├────┼───┼────► REST API  (配置、项目、导出)             │
         │    │   │      /api/*                                  │
         │    │   │                                              │
         ├────┼───┼────► SSE       (进度、日志、状态推送)          │
         │    │   │      /stream/*  ◄──────────────────          │
         │    │   │                                   │          │
         │    │   │                                   │          │
         └────┼───┼────► WebSocket (审核交互、实时控制)│          │
              │   │      /ws/*     ◄─────────────────►│          │
              │   │                                              │
              │   └─────────────────────────────────────────────┘
              │
    Child Process (spawn)
```

### 2.3 通信方式选择

| 方式 | 优点 | 缺点 | 适用场景 |
|------|------|------|---------|
| **HTTP REST API** | 标准、易调试、无状态 | 无实时推送 | ✅ 项目管理、配置、文件操作 |
| **SSE (Server-Sent Events)** | 轻量级、单向实时 | 只能服务端推送 | ✅ 进度更新、日志流 |
| **WebSocket** | 双向实时通信 | 需要连接管理 | ✅ 审核交互、实时控制 |
| **Child Process (stdio)** | 简单、无需额外端口 | 只能单向流 | 简单命令执行 |
| **gRPC** | 高性能、类型安全 | 复杂度高 | 大规模部署 |

**推荐方案**：`REST API` + `SSE` + `WebSocket` 三层混合模式

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            通信层架构                                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌────────────────┐     ┌────────────────┐     ┌────────────────┐         │
│   │   REST API     │     │      SSE       │     │   WebSocket    │         │
│   │   /api/*       │     │   /stream/*    │     │    /ws/*       │         │
│   └───────┬────────┘     └───────┬────────┘     └───────┬────────┘         │
│           │                      │                      │                   │
│           ▼                      ▼                      ▼                   │
│   ┌────────────────┐     ┌────────────────┐     ┌────────────────┐         │
│   │ • 项目 CRUD    │     │ • 工作流进度   │     │ • 审核交互     │         │
│   │ • 文件上传     │     │ • 实时日志     │     │ • 命令控制     │         │
│   │ • 配置管理     │     │ • 阶段更新     │     │ • 双向通信     │         │
│   │ • 导出下载     │     │ • 状态推送     │     │ • 心跳保活     │         │
│   └────────────────┘     └────────────────┘     └────────────────┘         │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. 技术栈选型

### 3.1 前端技术栈 (Electron + React)

```yaml
框架层:
  - Electron: 29.x (最新稳定版)
  - electron-builder: 打包工具
  - electron-vite: 构建集成

UI 框架:
  - React 18 + TypeScript
    - 状态管理: Zustand (轻量级、hooks 友好)
    - 路由: React Router v6
    - UI 组件: Radix UI + Tailwind CSS
    - 图标: Lucide React
    - 表单: React Hook Form + Zod

网络通信:
  - axios: REST API 请求
  - @tanstack/react-query: 数据获取与缓存
  - EventSource API: SSE 连接
  - native WebSocket: 双向通信

可视化:
  - Monaco Editor: 代码/剧本编辑
  - React Flow: 工作流可视化
  - Recharts / ECharts: 数据图表
  - Framer Motion: 动画效果

文件处理:
  - react-dropzone: 拖拽上传
  - file-saver: 文件下载
```

### 3.2 后端技术栈 (FastAPI)

```yaml
Python 服务:
  - Python: 3.11+
  - FastAPI: REST API + SSE + WebSocket 服务
  - uvicorn: ASGI 高性能服务器
  - starlette: SSE 支持 (EventSourceResponse)
  - python-multipart: 文件上传

API 特性:
  - 自动生成 OpenAPI 文档
  - Pydantic v2 数据验证
  - 依赖注入系统
  - 后台任务 (BackgroundTasks)
  - 中间件支持 (CORS, 日志等)

实时通信:
  - sse-starlette: Server-Sent Events
  - websockets: WebSocket 双向通信
  - asyncio: 异步任务管理

AI/Agent:
  - LangChain: Agent 框架
  - LangGraph: 工作流编排
  - langchain-openai: OpenAI 集成
  - replicate: 图像生成

数据处理:
  - Pydantic v2: 数据验证与序列化
  - aiofiles: 异步文件操作
  - orjson: 高性能 JSON 序列化
```

### 3.3 开发工具

```yaml
构建工具:
  - Vite: 前端构建
  - electron-vite: Electron + Vite 集成
  - tsx: TypeScript 执行

代码质量:
  - ESLint + Prettier: 代码规范
  - TypeScript: 类型检查
  - Husky: Git Hooks
```

---

## 4. 项目结构

```
novel-to-anime-desktop/
│
├── electron/                          # Electron 主进程
│   ├── main/                          # 主进程代码
│   │   ├── index.ts                   # 主进程入口
│   │   ├── window.ts                  # 窗口管理
│   │   ├── menu.ts                    # 应用菜单
│   │   ├── tray.ts                    # 系统托盘
│   │   └── ipc/                       # IPC 处理器
│   │       ├── index.ts
│   │       ├── file.handler.ts        # 文件操作
│   │       ├── project.handler.ts     # 项目管理
│   │       └── python.handler.ts      # Python 进程
│   │
│   ├── preload/                       # 预加载脚本
│   │   └── index.ts                   # 安全桥接
│   │
│   └── python-bridge/                 # Python 进程管理
│       ├── index.ts                   # 进程管理器
│       ├── websocket-client.ts        # WebSocket 客户端
│       └── message-types.ts           # 消息类型定义
│
├── src/                               # 渲染进程 (前端)
│   ├── main.tsx                       # 入口文件
│   ├── App.tsx                        # 根组件
│   │
│   ├── components/                    # UI 组件
│   │   ├── common/                    # 通用组件
│   │   │   ├── Button/
│   │   │   ├── Modal/
│   │   │   ├── Toast/
│   │   │   ├── Progress/
│   │   │   └── FileDropzone/
│   │   │
│   │   ├── layout/                    # 布局组件
│   │   │   ├── Sidebar/
│   │   │   ├── Header/
│   │   │   ├── MainContent/
│   │   │   └── StatusBar/
│   │   │
│   │   ├── input/                     # 输入相关组件
│   │   │   ├── NovelUploader/         # 小说上传
│   │   │   ├── TextInput/             # 文本输入
│   │   │   ├── UrlInput/              # URL 输入
│   │   │   └── ConfigPanel/           # 配置面板
│   │   │
│   │   ├── process/                   # 处理相关组件
│   │   │   ├── WorkflowDiagram/       # 工作流图
│   │   │   ├── ProgressPanel/         # 进度面板
│   │   │   ├── LogViewer/             # 日志查看
│   │   │   └── ReviewDialog/          # 审核对话框
│   │   │
│   │   ├── preview/                   # 预览相关组件
│   │   │   ├── ChapterPreview/        # 章节预览
│   │   │   ├── CharacterCard/         # 角色卡片
│   │   │   ├── ScreenplayEditor/      # 剧本编辑器
│   │   │   ├── StoryboardViewer/      # 分镜查看器
│   │   │   └── RelationshipGraph/     # 人物关系图
│   │   │
│   │   └── output/                    # 输出相关组件
│   │       ├── ExportPanel/           # 导出面板
│   │       ├── FileTree/              # 文件树
│   │       └── ImageGallery/          # 图片画廊
│   │
│   ├── pages/                         # 页面组件
│   │   ├── Home/                      # 首页/项目列表
│   │   ├── Workspace/                 # 工作区
│   │   ├── Analysis/                  # 分析结果页
│   │   ├── Screenplay/                # 剧本页
│   │   ├── Visual/                    # 视觉设计页
│   │   └── Settings/                  # 设置页
│   │
│   ├── stores/                        # 状态管理
│   │   ├── index.ts                   # Store 入口
│   │   ├── project.store.ts           # 项目状态
│   │   ├── workflow.store.ts          # 工作流状态
│   │   ├── analysis.store.ts          # 分析结果状态
│   │   ├── screenplay.store.ts        # 剧本状态
│   │   └── settings.store.ts          # 设置状态
│   │
│   ├── hooks/                         # 自定义 Hooks
│   │   ├── useIPC.ts                  # IPC 通信
│   │   ├── useWebSocket.ts            # WebSocket
│   │   ├── useProject.ts              # 项目操作
│   │   └── useWorkflow.ts             # 工作流控制
│   │
│   ├── services/                      # 服务层
│   │   ├── api.ts                     # API 封装
│   │   ├── ipc.ts                     # IPC 封装
│   │   ├── websocket.ts               # WebSocket 服务
│   │   └── storage.ts                 # 本地存储
│   │
│   ├── types/                         # TypeScript 类型
│   │   ├── project.ts                 # 项目类型
│   │   ├── workflow.ts                # 工作流类型
│   │   ├── analysis.ts                # 分析类型
│   │   ├── screenplay.ts              # 剧本类型
│   │   └── ipc.ts                     # IPC 消息类型
│   │
│   ├── utils/                         # 工具函数
│   │   ├── file.ts                    # 文件处理
│   │   ├── format.ts                  # 格式化
│   │   └── validation.ts              # 验证
│   │
│   └── styles/                        # 样式
│       ├── globals.css                # 全局样式
│       ├── themes/                    # 主题
│       └── components/                # 组件样式
│
├── python-backend/                    # Python 后端
│   ├── server.py                      # FastAPI 服务入口
│   ├── websocket_handler.py           # WebSocket 处理
│   │
│   ├── api/                           # API 路由
│   │   ├── __init__.py
│   │   ├── project.py                 # 项目 API (文件夹管理)
│   │   ├── workflow.py                # 工作流 API
│   │   ├── analysis.py                # 分析 API
│   │   └── export.py                  # 导出 API
│   │
│   ├── agents/                        # Agent 定义 (现有代码)
│   │   ├── splitter_agent/
│   │   ├── character_agent/
│   │   ├── narrative_agent/
│   │   ├── worldbuilding_agent/
│   │   └── screenplay_agent/
│   │
│   ├── schemas/                       # 数据模型 (现有代码)
│   │   ├── state.py
│   │   └── output_manager.py
│   │
│   └── services/                      # 业务服务
│       ├── workflow_service.py        # 工作流服务
│       ├── project_service.py         # 项目文件夹服务
│       └── export_service.py          # 导出服务
│
├── project-template/                  # 项目模板 (创建新项目时复制)
│   ├── manifest.json                  # 项目配置模板
│   ├── source/                        # 原始小说目录
│   ├── phase1_analysis/               # 分析阶段输出
│   ├── phase2_screenplay/             # 剧本阶段输出
│   └── phase3_visual/                 # 视觉阶段输出
│
├── resources/                         # 资源文件
│   ├── icons/                         # 应用图标
│   │   ├── icon.ico                   # Windows
│   │   ├── icon.icns                  # macOS
│   │   └── icon.png                   # Linux
│   │
│   └── python/                        # 打包的 Python 环境
│       └── .gitkeep
│
├── electron.vite.config.ts            # Electron Vite 配置
├── package.json
├── tsconfig.json
├── tailwind.config.js
└── README.md
```

---

## 5. 核心模块设计

### 5.1 Python 进程管理器

```typescript
// electron/python-bridge/index.ts

import { spawn, ChildProcess } from 'child_process';
import { EventEmitter } from 'events';
import WebSocket from 'ws';

interface PythonBridgeConfig {
  pythonPath: string;      // Python 解释器路径
  scriptPath: string;      // 服务脚本路径
  port: number;            // WebSocket 端口
}

class PythonBridge extends EventEmitter {
  private process: ChildProcess | null = null;
  private ws: WebSocket | null = null;
  private config: PythonBridgeConfig;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;

  constructor(config: PythonBridgeConfig) {
    super();
    this.config = config;
  }

  // 启动 Python 进程
  async start(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.process = spawn(this.config.pythonPath, [
        this.config.scriptPath,
        '--port', String(this.config.port)
      ]);

      this.process.stdout?.on('data', (data) => {
        const message = data.toString();
        if (message.includes('Server started')) {
          this.connectWebSocket().then(resolve).catch(reject);
        }
        this.emit('stdout', message);
      });

      this.process.stderr?.on('data', (data) => {
        this.emit('stderr', data.toString());
      });

      this.process.on('error', (err) => {
        this.emit('error', err);
        reject(err);
      });

      this.process.on('exit', (code) => {
        this.emit('exit', code);
      });
    });
  }

  // 连接 WebSocket
  private async connectWebSocket(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(`ws://localhost:${this.config.port}/ws`);

      this.ws.on('open', () => {
        this.reconnectAttempts = 0;
        this.emit('connected');
        resolve();
      });

      this.ws.on('message', (data) => {
        const message = JSON.parse(data.toString());
        this.emit('message', message);
      });

      this.ws.on('close', () => {
        this.emit('disconnected');
        this.attemptReconnect();
      });

      this.ws.on('error', (err) => {
        this.emit('error', err);
        reject(err);
      });
    });
  }

  // 发送消息
  send(type: string, payload: any): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type, payload, timestamp: Date.now() }));
    }
  }

  // 停止进程
  async stop(): Promise<void> {
    this.ws?.close();
    this.process?.kill();
    this.process = null;
    this.ws = null;
  }

  // 重连逻辑
  private attemptReconnect(): void {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++;
      setTimeout(() => {
        this.connectWebSocket().catch(() => {});
      }, 1000 * this.reconnectAttempts);
    }
  }
}

export default PythonBridge;
```

### 5.2 IPC 预加载脚本

```typescript
// electron/preload/index.ts

import { contextBridge, ipcRenderer } from 'electron';

// 定义暴露给渲染进程的 API
const api = {
  // ========== 文件操作 ==========
  file: {
    // 打开文件选择对话框
    openFile: (options?: OpenDialogOptions) => 
      ipcRenderer.invoke('file:open', options),
    
    // 打开文件夹选择对话框
    openFolder: () => 
      ipcRenderer.invoke('file:openFolder'),
    
    // 保存文件对话框
    saveFile: (options?: SaveDialogOptions) => 
      ipcRenderer.invoke('file:save', options),
    
    // 读取文件内容
    readFile: (path: string) => 
      ipcRenderer.invoke('file:read', path),
    
    // 写入文件
    writeFile: (path: string, content: string) => 
      ipcRenderer.invoke('file:write', path, content),
    
    // 检查文件是否存在
    exists: (path: string) => 
      ipcRenderer.invoke('file:exists', path),
  },

  // ========== 项目管理 ==========
  project: {
    // 创建新项目
    create: (name: string, novelPath: string) => 
      ipcRenderer.invoke('project:create', name, novelPath),
    
    // 打开项目
    open: (projectPath: string) => 
      ipcRenderer.invoke('project:open', projectPath),
    
    // 保存项目
    save: (projectData: ProjectData) => 
      ipcRenderer.invoke('project:save', projectData),
    
    // 获取最近项目列表
    getRecent: () => 
      ipcRenderer.invoke('project:getRecent'),
    
    // 导出项目
    export: (projectId: string, format: ExportFormat) => 
      ipcRenderer.invoke('project:export', projectId, format),
  },

  // ========== 工作流控制 ==========
  workflow: {
    // 启动工作流
    start: (projectId: string, config: WorkflowConfig) => 
      ipcRenderer.invoke('workflow:start', projectId, config),
    
    // 暂停工作流
    pause: (projectId: string) => 
      ipcRenderer.invoke('workflow:pause', projectId),
    
    // 恢复工作流
    resume: (projectId: string, userInput?: string) => 
      ipcRenderer.invoke('workflow:resume', projectId, userInput),
    
    // 停止工作流
    stop: (projectId: string) => 
      ipcRenderer.invoke('workflow:stop', projectId),
    
    // 获取工作流状态
    getStatus: (projectId: string) => 
      ipcRenderer.invoke('workflow:getStatus', projectId),
  },

  // ========== 事件监听 ==========
  on: {
    // 工作流进度更新
    workflowProgress: (callback: (data: ProgressData) => void) => {
      ipcRenderer.on('workflow:progress', (_, data) => callback(data));
      return () => ipcRenderer.removeAllListeners('workflow:progress');
    },
    
    // 工作流审核请求
    workflowReview: (callback: (data: ReviewRequest) => void) => {
      ipcRenderer.on('workflow:review', (_, data) => callback(data));
      return () => ipcRenderer.removeAllListeners('workflow:review');
    },
    
    // 工作流完成
    workflowComplete: (callback: (data: CompleteData) => void) => {
      ipcRenderer.on('workflow:complete', (_, data) => callback(data));
      return () => ipcRenderer.removeAllListeners('workflow:complete');
    },
    
    // 工作流错误
    workflowError: (callback: (error: ErrorData) => void) => {
      ipcRenderer.on('workflow:error', (_, error) => callback(error));
      return () => ipcRenderer.removeAllListeners('workflow:error');
    },
    
    // 日志消息
    log: (callback: (log: LogMessage) => void) => {
      ipcRenderer.on('log', (_, log) => callback(log));
      return () => ipcRenderer.removeAllListeners('log');
    },
  },

  // ========== 设置 ==========
  settings: {
    get: (key: string) => ipcRenderer.invoke('settings:get', key),
    set: (key: string, value: any) => ipcRenderer.invoke('settings:set', key, value),
    getAll: () => ipcRenderer.invoke('settings:getAll'),
  },

  // ========== 窗口操作 ==========
  window: {
    minimize: () => ipcRenderer.invoke('window:minimize'),
    maximize: () => ipcRenderer.invoke('window:maximize'),
    close: () => ipcRenderer.invoke('window:close'),
    isMaximized: () => ipcRenderer.invoke('window:isMaximized'),
  },

  // ========== Shell 操作 ==========
  shell: {
    openExternal: (url: string) => ipcRenderer.invoke('shell:openExternal', url),
    showItemInFolder: (path: string) => ipcRenderer.invoke('shell:showItemInFolder', path),
  },
};

// 暴露到渲染进程
contextBridge.exposeInMainWorld('api', api);

// 类型声明
export type API = typeof api;
```

### 5.3 FastAPI 后端服务

```python
# python-backend/server.py

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel
from typing import Optional, AsyncGenerator
import asyncio
import json
import uuid
from datetime import datetime

app = FastAPI(
    title="Novel to Anime API",
    description="小说改编动漫剧本处理服务",
    version="1.0.0"
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Electron 应用
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ========== 数据模型 ==========

class ProjectCreate(BaseModel):
    name: str
    novel_path: str
    config: Optional[dict] = None

class WorkflowConfig(BaseModel):
    llm_provider: str = "openrouter"
    llm_model: str = "deepseek/deepseek-chat"
    output_dir: str
    skip_phases: list[str] = []

class ReviewSubmit(BaseModel):
    action: str  # approve, revise, edit, reject
    feedback: Optional[str] = None
    edited_data: Optional[dict] = None

# ========== 全局状态管理 ==========

class WorkflowManager:
    def __init__(self):
        self.workflows: dict[str, dict] = {}
        self.progress_queues: dict[str, asyncio.Queue] = {}
        self.review_events: dict[str, asyncio.Event] = {}
        self.review_responses: dict[str, dict] = {}
    
    def create_workflow(self, project_id: str) -> None:
        self.workflows[project_id] = {
            "status": "idle",
            "phase": None,
            "progress": 0,
            "created_at": datetime.now().isoformat()
        }
        self.progress_queues[project_id] = asyncio.Queue()
        self.review_events[project_id] = asyncio.Event()
    
    async def send_progress(self, project_id: str, data: dict) -> None:
        if project_id in self.progress_queues:
            await self.progress_queues[project_id].put(data)
    
    async def wait_for_review(self, project_id: str) -> dict:
        """等待用户审核响应"""
        if project_id in self.review_events:
            self.review_events[project_id].clear()
            await self.review_events[project_id].wait()
            return self.review_responses.get(project_id, {})
        return {}

workflow_manager = WorkflowManager()

# ========== REST API 路由 ==========

@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {"status": "ok", "timestamp": datetime.now().isoformat()}

@app.post("/api/projects")
async def create_project(project: ProjectCreate):
    """创建新项目"""
    project_id = str(uuid.uuid4())[:8]
    workflow_manager.create_workflow(project_id)
    return {
        "project_id": project_id,
        "name": project.name,
        "status": "created"
    }

@app.get("/api/projects/{project_id}")
async def get_project(project_id: str):
    """获取项目详情"""
    if project_id not in workflow_manager.workflows:
        raise HTTPException(status_code=404, detail="Project not found")
    return workflow_manager.workflows[project_id]

@app.post("/api/projects/{project_id}/start")
async def start_workflow(
    project_id: str, 
    config: WorkflowConfig,
    background_tasks: BackgroundTasks
):
    """启动工作流（后台任务）"""
    if project_id not in workflow_manager.workflows:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 启动后台处理任务
    background_tasks.add_task(run_workflow, project_id, config)
    
    return {"status": "started", "project_id": project_id}

@app.post("/api/projects/{project_id}/review")
async def submit_review(project_id: str, review: ReviewSubmit):
    """提交审核结果"""
    if project_id not in workflow_manager.review_events:
        raise HTTPException(status_code=404, detail="No pending review")
    
    workflow_manager.review_responses[project_id] = review.model_dump()
    workflow_manager.review_events[project_id].set()
    
    return {"status": "submitted"}

@app.post("/api/projects/{project_id}/stop")
async def stop_workflow(project_id: str):
    """停止工作流"""
    if project_id in workflow_manager.workflows:
        workflow_manager.workflows[project_id]["status"] = "stopped"
    return {"status": "stopped"}

# ========== SSE 流式推送 ==========

@app.get("/stream/progress/{project_id}")
async def stream_progress(project_id: str):
    """SSE 进度流"""
    
    async def event_generator() -> AsyncGenerator[dict, None]:
        if project_id not in workflow_manager.progress_queues:
            workflow_manager.create_workflow(project_id)
        
        queue = workflow_manager.progress_queues[project_id]
        
        try:
            while True:
                # 等待新消息，超时后发送心跳
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield {
                        "event": data.get("type", "progress"),
                        "data": json.dumps(data, ensure_ascii=False)
                    }
                    
                    # 如果是完成或错误，结束流
                    if data.get("type") in ["complete", "error"]:
                        break
                        
                except asyncio.TimeoutError:
                    # 发送心跳保持连接
                    yield {
                        "event": "heartbeat",
                        "data": json.dumps({"timestamp": datetime.now().isoformat()})
                    }
        except asyncio.CancelledError:
            pass
    
    return EventSourceResponse(event_generator())

@app.get("/stream/logs/{project_id}")
async def stream_logs(project_id: str):
    """SSE 日志流"""
    
    async def log_generator() -> AsyncGenerator[dict, None]:
        # 模拟日志流
        while True:
            # 实际实现中从日志队列获取
            await asyncio.sleep(1)
            yield {
                "event": "log",
                "data": json.dumps({
                    "level": "info",
                    "message": "Processing...",
                    "timestamp": datetime.now().isoformat()
                })
            }
    
    return EventSourceResponse(log_generator())

# ========== WebSocket 双向通信 ==========

class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}
    
    async def connect(self, project_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[project_id] = websocket
    
    def disconnect(self, project_id: str):
        self.active_connections.pop(project_id, None)
    
    async def send_message(self, project_id: str, message: dict):
        if project_id in self.active_connections:
            await self.active_connections[project_id].send_json(message)
    
    async def broadcast(self, message: dict):
        for connection in self.active_connections.values():
            await connection.send_json(message)

ws_manager = ConnectionManager()

@app.websocket("/ws/{project_id}")
async def websocket_endpoint(websocket: WebSocket, project_id: str):
    """WebSocket 连接 - 用于审核交互和实时控制"""
    await ws_manager.connect(project_id, websocket)
    
    try:
        while True:
            # 接收客户端消息
            data = await websocket.receive_json()
            message_type = data.get("type")
            
            if message_type == "ping":
                # 心跳响应
                await websocket.send_json({"type": "pong", "timestamp": datetime.now().isoformat()})
            
            elif message_type == "review:submit":
                # 处理审核提交
                workflow_manager.review_responses[project_id] = data.get("payload", {})
                workflow_manager.review_events[project_id].set()
                await websocket.send_json({
                    "type": "review:ack",
                    "status": "received"
                })
            
            elif message_type == "command":
                # 处理控制命令
                command = data.get("command")
                if command == "pause":
                    workflow_manager.workflows[project_id]["status"] = "paused"
                elif command == "resume":
                    workflow_manager.workflows[project_id]["status"] = "running"
                elif command == "stop":
                    workflow_manager.workflows[project_id]["status"] = "stopped"
                
                await websocket.send_json({
                    "type": "command:ack",
                    "command": command,
                    "status": "executed"
                })
    
    except WebSocketDisconnect:
        ws_manager.disconnect(project_id)

# ========== 后台工作流任务 ==========

async def run_workflow(project_id: str, config: WorkflowConfig):
    """执行工作流的后台任务"""
    workflow = workflow_manager.workflows[project_id]
    workflow["status"] = "running"
    
    try:
        # 阶段1: 分析
        workflow["phase"] = "analysis"
        await workflow_manager.send_progress(project_id, {
            "type": "progress",
            "phase": "analysis",
            "progress": 0,
            "message": "开始分析小说..."
        })
        
        # 模拟处理过程
        for i in range(1, 101, 10):
            if workflow["status"] == "stopped":
                return
            
            await asyncio.sleep(0.5)
            await workflow_manager.send_progress(project_id, {
                "type": "progress",
                "phase": "analysis",
                "progress": i,
                "message": f"分析进度: {i}%"
            })
        
        # 发送审核请求 (通过 WebSocket)
        if project_id in ws_manager.active_connections:
            await ws_manager.send_message(project_id, {
                "type": "review:request",
                "reviewId": str(uuid.uuid4())[:8],
                "phase": "analysis",
                "data": {"chapters": 10, "characters": 5},
                "message": "分析完成，请审核结果"
            })
            
            # 等待用户审核
            review_result = await workflow_manager.wait_for_review(project_id)
            
            if review_result.get("action") == "reject":
                workflow["status"] = "cancelled"
                return
        
        # 阶段2: 剧本生成
        workflow["phase"] = "screenplay"
        # ... 类似的处理逻辑
        
        # 完成
        workflow["status"] = "completed"
        await workflow_manager.send_progress(project_id, {
            "type": "complete",
            "message": "工作流完成",
            "outputs": {
                "screenplay": f"/outputs/{project_id}/screenplay.json"
            }
        })
        
    except Exception as e:
        workflow["status"] = "error"
        await workflow_manager.send_progress(project_id, {
            "type": "error",
            "message": str(e)
        })

# ========== 启动服务 ==========

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8765)
```

### 5.4 前端通信服务层

```typescript
// src/services/api.ts

import axios, { AxiosInstance } from 'axios';

const API_BASE = 'http://127.0.0.1:8765';

// ========== REST API 客户端 ==========

class ApiService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: `${API_BASE}/api`,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });
  }

  // 项目管理
  async createProject(name: string, novelPath: string) {
    const { data } = await this.client.post('/projects', { name, novel_path: novelPath });
    return data;
  }

  async getProject(projectId: string) {
    const { data } = await this.client.get(`/projects/${projectId}`);
    return data;
  }

  async startWorkflow(projectId: string, config: WorkflowConfig) {
    const { data } = await this.client.post(`/projects/${projectId}/start`, config);
    return data;
  }

  async submitReview(projectId: string, review: ReviewSubmit) {
    const { data } = await this.client.post(`/projects/${projectId}/review`, review);
    return data;
  }

  async stopWorkflow(projectId: string) {
    const { data } = await this.client.post(`/projects/${projectId}/stop`);
    return data;
  }
}

export const api = new ApiService();

// ========== SSE 服务 ==========

export class SSEService {
  private eventSource: EventSource | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;

  connect(
    projectId: string,
    onProgress: (data: ProgressData) => void,
    onComplete: (data: CompleteData) => void,
    onError: (error: Error) => void
  ) {
    const url = `${API_BASE}/stream/progress/${projectId}`;
    this.eventSource = new EventSource(url);

    // 进度事件
    this.eventSource.addEventListener('progress', (event) => {
      const data = JSON.parse(event.data);
      onProgress(data);
    });

    // 完成事件
    this.eventSource.addEventListener('complete', (event) => {
      const data = JSON.parse(event.data);
      onComplete(data);
      this.disconnect();
    });

    // 错误事件
    this.eventSource.addEventListener('error', (event) => {
      const data = JSON.parse((event as MessageEvent).data || '{}');
      onError(new Error(data.message || 'SSE Error'));
    });

    // 心跳事件
    this.eventSource.addEventListener('heartbeat', () => {
      this.reconnectAttempts = 0; // 重置重连计数
    });

    // 连接错误处理
    this.eventSource.onerror = () => {
      if (this.reconnectAttempts < this.maxReconnectAttempts) {
        this.reconnectAttempts++;
        setTimeout(() => {
          this.connect(projectId, onProgress, onComplete, onError);
        }, 1000 * this.reconnectAttempts);
      } else {
        onError(new Error('SSE connection failed'));
      }
    };
  }

  disconnect() {
    if (this.eventSource) {
      this.eventSource.close();
      this.eventSource = null;
    }
  }
}

// ========== WebSocket 服务 ==========

export class WebSocketService {
  private ws: WebSocket | null = null;
  private messageHandlers: Map<string, (data: any) => void> = new Map();
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private heartbeatInterval: NodeJS.Timeout | null = null;

  connect(projectId: string): Promise<void> {
    return new Promise((resolve, reject) => {
      const url = `ws://127.0.0.1:8765/ws/${projectId}`;
      this.ws = new WebSocket(url);

      this.ws.onopen = () => {
        this.reconnectAttempts = 0;
        this.startHeartbeat();
        resolve();
      };

      this.ws.onmessage = (event) => {
        const message = JSON.parse(event.data);
        const handler = this.messageHandlers.get(message.type);
        if (handler) {
          handler(message);
        }
      };

      this.ws.onerror = (error) => {
        reject(error);
      };

      this.ws.onclose = () => {
        this.stopHeartbeat();
        this.attemptReconnect(projectId);
      };
    });
  }

  on(type: string, handler: (data: any) => void) {
    this.messageHandlers.set(type, handler);
    return () => this.messageHandlers.delete(type);
  }

  send(type: string, payload: any) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type, payload, timestamp: Date.now() }));
    }
  }

  // 发送审核结果
  submitReview(action: string, feedback?: string, editedData?: any) {
    this.send('review:submit', { action, feedback, editedData });
  }

  // 发送控制命令
  sendCommand(command: 'pause' | 'resume' | 'stop') {
    this.send('command', { command });
  }

  disconnect() {
    this.stopHeartbeat();
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }

  private startHeartbeat() {
    this.heartbeatInterval = setInterval(() => {
      this.send('ping', {});
    }, 30000);
  }

  private stopHeartbeat() {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval);
      this.heartbeatInterval = null;
    }
  }

  private attemptReconnect(projectId: string) {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++;
      setTimeout(() => {
        this.connect(projectId).catch(() => {});
      }, 1000 * this.reconnectAttempts);
    }
  }
}
```

### 5.5 React Hooks 封装

```typescript
// src/hooks/useWorkflow.ts

import { useState, useEffect, useCallback, useRef } from 'react';
import { api, SSEService, WebSocketService } from '../services/api';
import { useWorkflowStore } from '../stores/workflow.store';

export function useWorkflow(projectId: string | null) {
  const sseRef = useRef<SSEService | null>(null);
  const wsRef = useRef<WebSocketService | null>(null);
  
  const {
    status,
    progress,
    progressMessage,
    reviewRequest,
    setProgress,
    setReviewRequest,
    setStatus,
  } = useWorkflowStore();

  // 初始化连接
  useEffect(() => {
    if (!projectId) return;

    // 创建 SSE 连接（进度推送）
    sseRef.current = new SSEService();
    sseRef.current.connect(
      projectId,
      // 进度回调
      (data) => {
        setProgress(data.progress, data.message);
      },
      // 完成回调
      (data) => {
        setStatus('completed');
      },
      // 错误回调
      (error) => {
        setStatus('error');
        console.error('SSE Error:', error);
      }
    );

    // 创建 WebSocket 连接（交互通信）
    wsRef.current = new WebSocketService();
    wsRef.current.connect(projectId).then(() => {
      // 监听审核请求
      wsRef.current?.on('review:request', (message) => {
        setReviewRequest(message);
        setStatus('review');
      });

      // 监听命令确认
      wsRef.current?.on('command:ack', (message) => {
        console.log('Command acknowledged:', message);
      });
    });

    // 清理
    return () => {
      sseRef.current?.disconnect();
      wsRef.current?.disconnect();
    };
  }, [projectId]);

  // 启动工作流
  const startWorkflow = useCallback(async (config: WorkflowConfig) => {
    if (!projectId) return;
    
    setStatus('loading');
    try {
      await api.startWorkflow(projectId, config);
      setStatus('running');
    } catch (error) {
      setStatus('error');
      throw error;
    }
  }, [projectId]);

  // 提交审核
  const submitReview = useCallback((action: string, feedback?: string) => {
    wsRef.current?.submitReview(action, feedback);
    setReviewRequest(null);
    setStatus('running');
  }, []);

  // 暂停
  const pause = useCallback(() => {
    wsRef.current?.sendCommand('pause');
    setStatus('paused');
  }, []);

  // 继续
  const resume = useCallback(() => {
    wsRef.current?.sendCommand('resume');
    setStatus('running');
  }, []);

  // 停止
  const stop = useCallback(() => {
    wsRef.current?.sendCommand('stop');
    setStatus('idle');
  }, []);

  return {
    status,
    progress,
    progressMessage,
    reviewRequest,
    startWorkflow,
    submitReview,
    pause,
    resume,
    stop,
  };
}
```

### 5.6 WebSocket 消息协议

```typescript
// src/types/websocket.ts

// ========== 消息类型定义 ==========

// 基础消息结构
interface BaseMessage {
  id: string;           // 消息唯一ID
  timestamp: number;    // 时间戳
}

// ========== 客户端 → 服务端 ==========

// 启动工作流
interface StartWorkflowMessage extends BaseMessage {
  type: 'workflow:start';
  payload: {
    projectId: string;
    novelPath: string;
    config: {
      llmProvider: string;
      llmModel: string;
      outputDir: string;
      skipPhases?: string[];
    };
  };
}

// 提交审核反馈
interface SubmitReviewMessage extends BaseMessage {
  type: 'workflow:review:submit';
  payload: {
    projectId: string;
    reviewId: string;
    action: 'approve' | 'revise' | 'edit' | 'reject';
    feedback?: string;
    editedData?: any;
  };
}

// 控制命令
interface ControlMessage extends BaseMessage {
  type: 'workflow:pause' | 'workflow:resume' | 'workflow:stop';
  payload: {
    projectId: string;
  };
}

// ========== 服务端 → 客户端 ==========

// 进度更新
interface ProgressMessage extends BaseMessage {
  type: 'progress';
  payload: {
    projectId: string;
    phase: 'input' | 'analysis' | 'screenplay' | 'visual';
    step: string;
    progress: number;      // 0-100
    message: string;
    details?: {
      currentItem?: number;
      totalItems?: number;
      itemName?: string;
    };
  };
}

// 审核请求
interface ReviewRequestMessage extends BaseMessage {
  type: 'review:request';
  payload: {
    projectId: string;
    reviewId: string;
    phase: string;
    reviewType: 'analysis' | 'screenplay' | 'visual' | 'final';
    data: any;             // 待审核的数据
    options: string[];     // 可选操作
    message: string;
  };
}

// 阶段完成
interface PhaseCompleteMessage extends BaseMessage {
  type: 'phase:complete';
  payload: {
    projectId: string;
    phase: string;
    result: any;
    summary: {
      totalItems: number;
      duration: number;
      highlights: string[];
    };
  };
}

// 工作流完成
interface WorkflowCompleteMessage extends BaseMessage {
  type: 'workflow:complete';
  payload: {
    projectId: string;
    outputs: {
      chaptersDir: string;
      charactersFile: string;
      screenplayFile: string;
      storyboardsDir?: string;
      characterDesignsDir?: string;
    };
    summary: {
      totalChapters: number;
      totalCharacters: number;
      totalScenes: number;
      totalDuration: number;
    };
  };
}

// 错误消息
interface ErrorMessage extends BaseMessage {
  type: 'error';
  payload: {
    projectId?: string;
    code: string;
    message: string;
    details?: any;
    recoverable: boolean;
  };
}

// 日志消息
interface LogMessage extends BaseMessage {
  type: 'log';
  payload: {
    level: 'debug' | 'info' | 'warn' | 'error';
    source: string;
    message: string;
    data?: any;
  };
}

// 联合类型
type ClientMessage = 
  | StartWorkflowMessage 
  | SubmitReviewMessage 
  | ControlMessage;

type ServerMessage = 
  | ProgressMessage 
  | ReviewRequestMessage 
  | PhaseCompleteMessage
  | WorkflowCompleteMessage 
  | ErrorMessage 
  | LogMessage;
```

---

## 6. UI/UX 设计

### 6.0 项目管理理念

**核心概念：一个文件夹 = 一本小说项目**

```
项目目录结构 (每个项目是一个独立文件夹):
┌─────────────────────────────────────────────────────────────────────────────┐
│  ~/NovelProjects/                                                           │
│  ├── 三体/                         # 项目文件夹                              │
│  │   ├── manifest.json            # 项目配置文件                            │
│  │   ├── source/                  # 原始小说                                │
│  │   │   └── 三体.txt                                                       │
│  │   ├── phase1_analysis/         # 分析结果                                │
│  │   │   ├── chapters/                                                      │
│  │   │   ├── characters.json                                                │
│  │   │   └── worldbuilding.json                                             │
│  │   ├── phase2_screenplay/       # 剧本                                    │
│  │   └── phase3_visual/           # 视觉设计                                │
│  │                                                                          │
│  ├── 斗破苍穹/                     # 另一个项目                              │
│  │   └── ...                                                                │
│  │                                                                          │
│  └── 盗墓笔记/                     # 另一个项目                              │
│      └── ...                                                                │
└─────────────────────────────────────────────────────────────────────────────┘
```

**项目状态判断：**
- 文件夹存在 `manifest.json` → 加载已有项目数据
- 文件夹为空或无 `manifest.json` → 显示上传小说界面
- 用户可随时切换/打开不同项目文件夹

### 6.1 首页布局 (欢迎页)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ ● ● ●                                                               - □ ×  │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│      ┌──────┐                                                                │
│      │ 📖✨ │  小说影视化智能助手                                            │
│      └──────┘  将文字转化为画面，让创意照进现实                               │
│                                                                              │
│  ┌────────────────────────────────┐  ┌────────────────────────────────────┐ │
│  │                                │  │                                    │ │
│  │  开始                          │  │  最近项目                           │ │
│  │                                │  │                                    │ │
│  │  ┌──────────────────────────┐ │  │  ┌───────────────────────────────┐│ │
│  │  │ [+] 新建项目              │ │  │  │ 🔍 搜索项目...                 ││ │
│  │  │     创建新的小说影视化项目  │ │  │  └───────────────────────────────┘│ │
│  │  └──────────────────────────┘ │  │                                    │ │
│  │                                │  │  ┌───────────────────────────────┐│ │
│  │  ┌──────────────────────────┐ │  │  │ 📖  三体1126                   ││ │
│  │  │ [📁] 打开项目             │ │  │  │     📅 未知                    ││ │
│  │  │     打开已有的项目文件夹   │ │  │  └───────────────────────────────┘│ │
│  │  └──────────────────────────┘ │  │                                    │ │
│  │                                │  │  ┌───────────────────────────────┐│ │
│  │  ┌──────────────────────────┐ │  │  │ 📖  动漫地球往事               ││ │
│  │  │ [📄] 从模板创建           │ │  │  │     📅 未知                    ││ │
│  │  │     使用预设模板快速开始   │ │  │  └───────────────────────────────┘│ │
│  │  └──────────────────────────┘ │  │                                    │ │
│  │                                │  │  ┌───────────────────────────────┐│ │
│  │  ─────────────────────────    │  │  │ 📖  地球往事                   ││ │
│  │                                │  │  │     📅 未知                    ││ │
│  │  快捷键                        │  │  └───────────────────────────────┘│ │
│  │  新建项目          ⌘ N        │  │                                    │ │
│  │  打开项目          ⌘ O        │  │  ┌───────────────────────────────┐│ │
│  │  最近项目          ⌘ R        │  │  │ 📖  三体                       ││ │
│  │                                │  │  │     📅 未知                    ││ │
│  │                                │  │  └───────────────────────────────┘│ │
│  │                                │  │                                    │ │
│  └────────────────────────────────┘  └────────────────────────────────────┘ │
│                                                                              │
│                                                                              │
│   💡 提示：拖拽文件夹到此窗口可直接打开项目                                     │
│                                                                              │
├──────────────────────────────────────────────────────────────────────────────┤
│ ⚙️ 设置  │  NOVEL-ANIME STUDIO V1.0.0  • 3个任务运行中    工具已就绪 • 系统在线│
└──────────────────────────────────────────────────────────────────────────────┘
```

### 6.2 新建项目对话框

```
┌──────────────────────────────────────────────────────────────────┐
│  ✨ 新建项目                                              [×]    │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  项目名称                                                        │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ 三体改编项目                                                │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│  项目位置                                                        │
│  ┌────────────────────────────────────────────────┐ ┌────────┐ │
│  │ ~/NovelProjects/三体改编项目                     │ │ 浏览... │ │
│  └────────────────────────────────────────────────┘ └────────┘ │
│                                                                  │
│  小说来源 (可选，稍后添加)                                        │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │                                                            │ │
│  │     ╔════════════════════════════════════════════╗        │ │
│  │     ║                                            ║        │ │
│  │     ║    📂  拖拽小说文件到这里                   ║        │ │
│  │     ║        或点击选择文件                       ║        │ │
│  │     ║                                            ║        │ │
│  │     ║    支持: .txt .md .epub                   ║        │ │
│  │     ║                                            ║        │ │
│  │     ╚════════════════════════════════════════════╝        │ │
│  │                                                            │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│  ┌────────────────┐  ┌────────────────┐                        │
│  │    📋 粘贴文本   │  │   🔗 从URL导入  │                        │
│  └────────────────┘  └────────────────┘                        │
│                                                                  │
│                               ┌─────────┐  ┌──────────────────┐ │
│                               │  取消    │  │  ✨ 创建项目     │ │
│                               └─────────┘  └──────────────────┘ │
└──────────────────────────────────────────────────────────────────┘
```

### 6.3 项目工作区布局 (打开项目后)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ ● ● ●                                                               - □ ×  │
├──────────────────────────────────────────────────────────────────────────────┤
│  📖✨ 小说影视化智能助手     │ 📁 三体改编项目           [切换项目 ▼] [⚙️]   │
├───────┬──────────────────────────────────────────────────────────────────────┤
│       │                                                                      │
│  🏠   │  ┌─────────────────────────────────────────────────────────────┐   │
│  首页  │  │                      工作流进度                              │   │
│       │  │  ● 输入 ─── ● 分析 ─── ○ 剧本 ─── ○ 视觉 ─── ○ 输出       │   │
│  📊   │  │            [进行中]                                          │   │
│  分析  │  └─────────────────────────────────────────────────────────────┘   │
│       │                                                                      │
│  ✍️   │  ┌──────────────────────────────┬───────────────────────────────┐  │
│  剧本  │  │                              │                               │  │
│       │  │    📝 当前任务               │    📋 任务详情                │  │
│  🎨   │  │                              │                               │  │
│  视觉  │  │    正在提取角色信息...        │    角色: 叶文洁               │  │
│       │  │                              │    外貌: 四十多岁的女性...     │  │
│  📁   │  │    ████████████░░░░ 75%      │    性格: 冷静、理性...         │  │
│  文件  │  │                              │    关系: 罗辑的导师           │  │
│       │  │    已处理: 9/12 章           │                               │  │
│       │  │                              │                               │  │
│       │  └──────────────────────────────┴───────────────────────────────┘  │
│       │                                                                      │
│       │  ┌─────────────────────────────────────────────────────────────┐   │
│       │  │ 📜 日志                                             [清空]  │   │
│       │  │─────────────────────────────────────────────────────────────│   │
│       │  │ [14:32:05] INFO  正在分析第9章《红岸基地》                   │   │
│       │  │ [14:32:10] INFO  发现角色: 叶文洁                           │   │
│       │  │ [14:32:15] INFO  发现角色: 雷志成                           │   │
│       │  │ [14:32:18] INFO  提取角色外貌特征...                        │   │
│       │  └─────────────────────────────────────────────────────────────┘   │
│       │                                                                      │
├───────┴──────────────────────────────────────────────────────────────────────┤
│ ⚙️ 设置  │  NOVEL-ANIME STUDIO V1.0.0  • 1个任务运行中    工具已就绪 • 系统在线│
└──────────────────────────────────────────────────────────────────────────────┘
```

### 6.4 空项目状态 (等待上传小说)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ ● ● ●                                                               - □ ×  │
├──────────────────────────────────────────────────────────────────────────────┤
│  📖✨ 小说影视化智能助手     │ 📁 新项目                 [切换项目 ▼] [⚙️]   │
├───────┬──────────────────────────────────────────────────────────────────────┤
│       │                                                                      │
│  🏠   │                                                                      │
│  首页  │                                                                      │
│       │                                                                      │
│  📊   │       ┌────────────────────────────────────────────────────────┐    │
│  分析  │       │                                                        │    │
│       │       │                                                        │    │
│  ✍️   │       │         ╔════════════════════════════════════╗        │    │
│  剧本  │       │         ║                                    ║        │    │
│       │       │         ║    📂  项目为空                     ║        │    │
│  🎨   │       │         ║                                    ║        │    │
│  视觉  │       │         ║    请上传小说文件开始处理           ║        │    │
│       │       │         ║                                    ║        │    │
│  📁   │       │         ║    拖拽文件到这里                  ║        │    │
│  文件  │       │         ║    或点击下方按钮选择              ║        │    │
│       │       │         ║                                    ║        │    │
│       │       │         ║    支持: .txt .md .epub           ║        │    │
│       │       │         ║                                    ║        │    │
│       │       │         ╚════════════════════════════════════╝        │    │
│       │       │                                                        │    │
│       │       │        ┌────────────┐  ┌────────────┐  ┌──────────┐  │    │
│       │       │        │ 📁 选择文件 │  │ 📋 粘贴文本 │  │ 🔗 URL  │  │    │
│       │       │        └────────────┘  └────────────┘  └──────────┘  │    │
│       │       │                                                        │    │
│       │       └────────────────────────────────────────────────────────┘    │
│       │                                                                      │
├───────┴──────────────────────────────────────────────────────────────────────┤
│ ⚙️ 设置  │  NOVEL-ANIME STUDIO V1.0.0  • 0个任务运行中    工具已就绪 • 系统在线│
└──────────────────────────────────────────────────────────────────────────────┘
```

### 6.5 项目切换下拉菜单

```
                    ┌────────────────────────────────────┐
                    │ 📁 三体改编项目               ▼   │
                    ├────────────────────────────────────┤
                    │ 🔍 搜索项目...                      │
                    ├────────────────────────────────────┤
                    │ 📖 三体改编项目              ✓    │
                    │    ~/NovelProjects/三体改编项目    │
                    ├────────────────────────────────────┤
                    │ 📖 斗破苍穹                        │
                    │    ~/NovelProjects/斗破苍穹        │
                    ├────────────────────────────────────┤
                    │ 📖 盗墓笔记                        │
                    │    ~/NovelProjects/盗墓笔记        │
                    ├────────────────────────────────────┤
                    │ ────────────────────────────────  │
                    │ ➕ 新建项目                         │
                    │ 📂 打开其他项目...                  │
                    │ 📋 管理项目列表                     │
                    └────────────────────────────────────┘
```

### 6.6 主要页面设计

#### 分析结果页

```
┌─────────────────────────────────────────────────────────────────────────┐
│  📊 分析结果 - 《三体》                                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  [章节] [角色] [世界观] [叙事结构]                                       │
│  ═══════                                                                │
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────────┐ │
│  │                      📊 章节概览                                    │ │
│  │                                                                    │ │
│  │   总章节: 48   总字数: 450,000   平均章节: 9,375字                 │ │
│  │                                                                    │ │
│  │   章节分布图:                                                      │ │
│  │   ┌─────────────────────────────────────────────────────────┐    │ │
│  │   │ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░    │    │ │
│  │   │ 第一部: 地球往事 (24章)                                 │    │ │
│  │   │ ░░░░░░░░░░░░░░░▓▓▓▓▓▓▓▓▓▓▓▓░░░░░░░░░░░░░░░░░░░░░░░░    │    │ │
│  │   │ 第二部: 黑暗森林 (12章)                                 │    │ │
│  │   │ ░░░░░░░░░░░░░░░░░░░░░░░░░░░▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓    │    │ │
│  │   │ 第三部: 死神永生 (12章)                                 │    │ │
│  │   └─────────────────────────────────────────────────────────┘    │ │
│  │                                                                    │ │
│  └───────────────────────────────────────────────────────────────────┘ │
│                                                                         │
│  ┌──────────────────────────────────┬────────────────────────────────┐ │
│  │  📝 章节列表                      │  📖 内容预览                    │ │
│  │  ┌────────────────────────────┐  │                                │ │
│  │  │ ▶ 第一章 科学边界           │  │  第一章 科学边界               │ │
│  │  │   第二章 台球               │  │                                │ │
│  │  │   第三章 射手和农场主        │  │  汪淼觉得自己像一只蚂蚁,       │ │
│  │  │   第四章 宇宙闪烁           │  │  爬行在一个地球仪上面...       │ │
│  │  │   第五章 游戏               │  │                                │ │
│  │  │   ...                       │  │  出场角色: 汪淼, 申玉菲        │ │
│  │  └────────────────────────────┘  │  地点: 科学边界学会             │ │
│  │                                  │                                │ │
│  │  [ 合并章节 ] [ 拆分章节 ]       │  [ 编辑 ] [ 重新分析 ]         │ │
│  └──────────────────────────────────┴────────────────────────────────┘ │
│                                                                         │
│                              [ ✅ 确认并继续 ]                          │
└─────────────────────────────────────────────────────────────────────────┘
```

#### 角色关系图

```
┌─────────────────────────────────────────────────────────────────────────┐
│  👥 角色关系图 - 《三体》                                               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌────────────────────────────────────────────────────────────────────┐│
│  │                                                                    ││
│  │                         ┌───────────┐                              ││
│  │                         │   程心    │                              ││
│  │                         │   ♀ 主角  │                              ││
│  │                         └─────┬─────┘                              ││
│  │                     爱情 │         │ 同事                          ││
│  │              ┌───────────┴─────────┴───────────┐                   ││
│  │              │                                 │                   ││
│  │       ┌──────┴──────┐                  ┌───────┴──────┐            ││
│  │       │   云天明    │    救赎          │   艾AA      │            ││
│  │       │   ♂ 主角   │◄─────────────────│   ♀ 配角    │            ││
│  │       └─────────────┘                  └──────────────┘            ││
│  │                                                                    ││
│  │       ┌─────────────┐    敌对     ┌──────────────┐                ││
│  │       │   叶文洁    │◄───────────►│   大史       │                ││
│  │       │   ♀ 主角   │              │   ♂ 配角    │                ││
│  │       └─────────────┘              └──────────────┘                ││
│  │                                                                    ││
│  └────────────────────────────────────────────────────────────────────┘│
│                                                                         │
│  图例: ─── 同事  ═══ 亲属  ··· 敌对  ─── 爱情                          │
│                                                                         │
│  [ 🔍 缩放 ] [ 📷 导出图片 ] [ ⚙️ 筛选角色 ]                           │
└─────────────────────────────────────────────────────────────────────────┘
```

#### 审核对话框

```
┌─────────────────────────────────────────────────────────────────┐
│  ⏸️  审核请求 - 分析阶段完成                                    │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  📊 分析摘要                                                    │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                                                           │ │
│  │  ✅ 章节分割: 48 章                                        │ │
│  │  ✅ 角色提取: 32 个角色 (主角 5, 配角 12, 次要 15)         │ │
│  │  ✅ 世界观构建: 28 个设定元素                              │ │
│  │  ✅ 叙事结构: 3 条主线, 5 条支线                           │ │
│  │                                                           │ │
│  └───────────────────────────────────────────────────────────┘ │
│                                                                 │
│  📝 问题/建议                                                   │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │ ⚠️ 第23章和第24章内容连贯,建议合并                          │ │
│  │ ⚠️ 角色"大史"可能是"史强"的别名                            │ │
│  └───────────────────────────────────────────────────────────┘ │
│                                                                 │
│  💬 您的反馈 (可选)                                             │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                                                           │ │
│  │                                                           │ │
│  └───────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐              │
│  │ ✅ 确认通过  │ │ 🔄 返回修改  │ │ ✏️ 手动编辑  │              │
│  └─────────────┘ └─────────────┘ └─────────────┘              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 6.8 状态栏设计

状态栏位于窗口底部，显示系统状态和快捷操作：

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ ⚙️ 设置  │  NOVEL-ANIME STUDIO V1.0.0  • 3个任务运行中    工具已就绪 • 系统在线│
└──────────────────────────────────────────────────────────────────────────────┘

各部分说明:
┌─────────────┬─────────────────────┬──────────────────┬─────────────────────┐
│  ⚙️ 设置    │  版本号              │  任务状态         │  系统状态           │
│             │                     │                  │                     │
│  点击打开   │  VOLCVIDEO STUDIO   │  • 3个任务运行中  │  工具已就绪         │
│  设置面板   │  V1.0.0             │    (橙色圆点)     │  • 系统在线         │
│             │                     │                  │    (绿色圆点)       │
└─────────────┴─────────────────────┴──────────────────┴─────────────────────┘
```

**状态指示器颜色规范：**
- 🟢 绿色：系统在线、工具就绪、任务完成
- 🟠 橙色：任务运行中、处理中
- 🔴 红色：错误、离线
- ⚪ 灰色：空闲、未连接

### 6.9 左侧导航栏设计

```
┌───────┐
│       │
│  🏠   │  首页 - 返回项目概览
│  首页  │
│       │
│  📊   │  分析 - 查看分析结果
│  分析  │    • 章节列表
│       │    • 角色信息
│       │    • 世界观设定
│  ✍️   │  
│  剧本  │  剧本 - 编辑和预览剧本
│       │    • 场景列表
│       │    • 对白编辑
│       │
│  🎨   │  视觉 - 视觉设计
│  视觉  │    • 角色设计
│       │    • 场景设计
│       │    • 分镜图
│  📁   │
│  文件  │  文件 - 项目文件管理
│       │    • 输入文件
│       │    • 输出文件
│       │    • 导出
└───────┘

导航项状态:
- 默认: 图标灰色 + 文字灰色
- Hover: 背景色变浅 + 图标/文字变亮
- 选中: 左侧橙色边条 + 图标/文字高亮
- 禁用: 图标/文字更浅 + 不可点击
```

### 6.7 配色方案 (暗色主题)

```css
:root {
  /* 主色调 - 橙色品牌色 (参考截图) */
  --primary: #f97316;           /* 橙色主色 */
  --primary-hover: #ea580c;
  --primary-light: rgba(249, 115, 22, 0.15);
  
  /* 背景色 - 深灰色调 */
  --bg-primary: #1a1a1a;        /* 最深背景 (窗口背景) */
  --bg-secondary: #242424;      /* 次级背景 (内容区) */
  --bg-tertiary: #2d2d2d;       /* 卡片背景 */
  --bg-elevated: #363636;       /* 悬浮元素/hover */
  --bg-input: #1f1f1f;          /* 输入框背景 */
  
  /* 边框 */
  --border: rgba(255, 255, 255, 0.06);
  --border-hover: rgba(255, 255, 255, 0.12);
  --border-focus: rgba(249, 115, 22, 0.5);
  
  /* 文字 */
  --text-primary: #fafafa;      /* 主要文字 */
  --text-secondary: #a3a3a3;    /* 次要文字 */
  --text-muted: #737373;        /* 弱化文字 */
  --text-placeholder: #525252;  /* 占位符 */
  
  /* 状态色 */
  --success: #22c55e;           /* 绿色 - 成功/在线 */
  --warning: #f59e0b;           /* 黄色 - 警告 */
  --error: #ef4444;             /* 红色 - 错误 */
  --info: #3b82f6;              /* 蓝色 - 信息 */
  --running: #f97316;           /* 橙色 - 运行中 */
  
  /* 状态指示器 */
  --status-online: #22c55e;
  --status-offline: #6b7280;
  --status-busy: #f97316;
  
  /* 阴影 */
  --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.4);
  --shadow-md: 0 4px 8px rgba(0, 0, 0, 0.5);
  --shadow-lg: 0 10px 20px rgba(0, 0, 0, 0.6);
  --shadow-glow: 0 0 20px rgba(249, 115, 22, 0.3);
  
  /* 字体 */
  --font-sans: 'Inter', 'PingFang SC', 'Microsoft YaHei', system-ui, sans-serif;
  --font-mono: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
  
  /* 圆角 */
  --radius-sm: 4px;
  --radius-md: 8px;
  --radius-lg: 12px;
  --radius-xl: 16px;
  
  /* 间距 */
  --spacing-xs: 4px;
  --spacing-sm: 8px;
  --spacing-md: 16px;
  --spacing-lg: 24px;
  --spacing-xl: 32px;
}

/* 项目卡片样式 */
.project-card {
  background: var(--bg-tertiary);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: var(--spacing-md);
  transition: all 0.2s ease;
}

.project-card:hover {
  background: var(--bg-elevated);
  border-color: var(--border-hover);
}

/* 状态栏样式 */
.status-bar {
  background: var(--bg-primary);
  border-top: 1px solid var(--border);
  padding: var(--spacing-sm) var(--spacing-md);
  font-size: 12px;
  color: var(--text-muted);
  display: flex;
  justify-content: space-between;
}

.status-indicator {
  display: flex;
  align-items: center;
  gap: var(--spacing-xs);
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.status-dot.online { background: var(--status-online); }
.status-dot.offline { background: var(--status-offline); }
.status-dot.busy { background: var(--status-busy); }
```

---

## 7. 数据流设计

### 7.1 完整数据流图 (REST API + SSE + WebSocket)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                    数据流架构 (REST + SSE + WebSocket)                         │
└──────────────────────────────────────────────────────────────────────────────┘

用户操作              React 前端              FastAPI 后端           Agent 工作流
────────             ──────────             ────────────           ────────────

   │                      │                      │                      │
   │  1. 拖拽小说文件      │                      │                      │
   ├─────────────────────►│                      │                      │
   │                      │                      │                      │
   │                      │  2. 创建项目 (REST)   │                      │
   │                      ├─────────────────────►│                      │
   │                      │  POST /api/projects  │                      │
   │                      │◄─────────────────────┤                      │
   │                      │  { project_id: xxx } │                      │
   │                      │                      │                      │
   │                      │  3. 建立 SSE 连接     │                      │
   │                      ├─────────────────────►│                      │
   │                      │  GET /stream/progress│                      │
   │                      │  (持久连接)           │                      │
   │                      │                      │                      │
   │                      │  4. 建立 WebSocket    │                      │
   │                      ├─────────────────────►│                      │
   │                      │  WS /ws/{project_id} │                      │
   │                      │  (双向通道)           │                      │
   │                      │                      │                      │
   │◄─────────────────────┤  5. 更新 UI 状态      │                      │
   │   显示文件预览        │                      │                      │
   │                      │                      │                      │
   │  6. 点击"开始处理"    │                      │                      │
   ├─────────────────────►│                      │                      │
   │                      │                      │                      │
   │                      │  7. 启动工作流 (REST) │                      │
   │                      ├─────────────────────►│                      │
   │                      │  POST /api/.../start │                      │
   │                      │◄─────────────────────┤                      │
   │                      │  { status: started } │                      │
   │                      │                      │                      │
   │                      │                      │  8. 后台任务启动      │
   │                      │                      ├─────────────────────►│
   │                      │                      │  BackgroundTask      │
   │                      │                      │                      │
   │                      │  9. 进度推送 (SSE)    │◄─────────────────────┤
   │                      │◄─────────────────────┤   emit progress      │
   │◄─────────────────────┤  event: progress     │                      │
   │   更新进度条          │  data: {progress: N} │                      │
   │                      │                      │                      │
   │                      │  (循环推送进度...)     │                      │
   │                      │                      │                      │
   │                      │ 10. 审核请求 (WS)     │◄─────────────────────┤
   │                      │◄─────────────────────┤   need review        │
   │◄─────────────────────┤  type: review:request│                      │
   │   显示审核对话框       │                      │                      │
   │                      │                      │  (等待用户响应)        │
   │                      │                      │  await review_event  │
   │                      │                      │                      │
   │ 11. 用户审核通过      │                      │                      │
   ├─────────────────────►│                      │                      │
   │                      │ 12. 提交审核 (WS)     │                      │
   │                      ├─────────────────────►│                      │
   │                      │  type: review:submit │                      │
   │                      │◄─────────────────────┤                      │
   │                      │  type: review:ack    │  13. 继续执行         │
   │                      │                      ├─────────────────────►│
   │                      │                      │  review_event.set()  │
   │                      │                      │                      │
   │                      │ 14. 继续推送进度 (SSE)│◄─────────────────────┤
   │                      │◄─────────────────────┤                      │
   │◄─────────────────────┤                      │                      │
   │                      │                      │                      │
   │                      │ 15. 完成事件 (SSE)    │◄─────────────────────┤
   │                      │◄─────────────────────┤   complete           │
   │◄─────────────────────┤  event: complete     │                      │
   │   显示完成页面        │                      │                      │
   │                      │                      │                      │
   ▼                      ▼                      ▼                      ▼
```

### 7.2 通信协议分工

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              通信协议使用场景                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         REST API (/api/*)                            │   │
│  │  ────────────────────────────────────────────────────────────────── │   │
│  │  ✅ 项目 CRUD        POST /api/projects                             │   │
│  │  ✅ 启动工作流       POST /api/projects/{id}/start                  │   │
│  │  ✅ 停止工作流       POST /api/projects/{id}/stop                   │   │
│  │  ✅ 获取项目状态      GET /api/projects/{id}                        │   │
│  │  ✅ 文件上传         POST /api/upload                               │   │
│  │  ✅ 导出下载         GET /api/export/{id}                           │   │
│  │  ✅ 配置管理         GET/PUT /api/settings                          │   │
│  │                                                                     │   │
│  │  特点: 请求-响应模式, 无状态, 易于调试和缓存                           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      SSE (/stream/*)                                 │   │
│  │  ────────────────────────────────────────────────────────────────── │   │
│  │  ✅ 进度推送         /stream/progress/{project_id}                  │   │
│  │  ✅ 日志流           /stream/logs/{project_id}                      │   │
│  │  ✅ 状态更新         /stream/status/{project_id}                    │   │
│  │  ✅ 阶段完成通知     event: phase_complete                          │   │
│  │                                                                     │   │
│  │  特点: 服务端单向推送, 自动重连, 轻量级, 适合高频率更新               │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    WebSocket (/ws/*)                                 │   │
│  │  ────────────────────────────────────────────────────────────────── │   │
│  │  ✅ 审核交互         type: review:request / review:submit           │   │
│  │  ✅ 实时控制         type: command (pause/resume/stop)              │   │
│  │  ✅ 心跳保活         type: ping/pong                                │   │
│  │  ✅ 错误通知         type: error                                    │   │
│  │                                                                     │   │
│  │  特点: 双向实时通信, 需要用户交互响应的场景                           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 7.3 状态流转图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              项目状态流转                                    │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────┐
    │  IDLE    │  等待输入
    └────┬─────┘
         │ 上传文件
         ▼
    ┌──────────┐
    │  LOADED  │  文件已加载
    └────┬─────┘
         │ 开始处理
         ▼
    ┌──────────┐     审核请求    ┌───────────────┐
    │ RUNNING  │ ───────────────► │ REVIEW_PENDING │
    │          │ ◄─────────────── │               │
    └────┬─────┘     审核完成     └───────────────┘
         │                              │
         │ 处理完成                      │ 用户取消
         ▼                              │
    ┌──────────┐                        │
    │ COMPLETED│ ◄──────────────────────┘
    └────┬─────┘
         │ 导出 / 新建
         ▼
    ┌──────────┐
    │  IDLE    │
    └──────────┘

错误处理 (任意状态):
    ─────────────────────────────────────────────────────
    │ ERROR  │  可恢复错误 → 重试 → 原状态
    │        │  不可恢复错误 → IDLE
    ─────────────────────────────────────────────────────
```

---

## 8. IPC 通信协议

### 8.1 IPC 通道定义

```typescript
// electron/main/ipc/channels.ts

export const IPC_CHANNELS = {
  // ========== 文件操作 ==========
  FILE: {
    OPEN: 'file:open',
    OPEN_FOLDER: 'file:openFolder',
    SAVE: 'file:save',
    READ: 'file:read',
    WRITE: 'file:write',
    EXISTS: 'file:exists',
    WATCH: 'file:watch',
    UNWATCH: 'file:unwatch',
  },

  // ========== 项目管理 ==========
  PROJECT: {
    CREATE: 'project:create',
    OPEN: 'project:open',
    SAVE: 'project:save',
    CLOSE: 'project:close',
    DELETE: 'project:delete',
    GET_RECENT: 'project:getRecent',
    EXPORT: 'project:export',
  },

  // ========== 工作流 ==========
  WORKFLOW: {
    START: 'workflow:start',
    PAUSE: 'workflow:pause',
    RESUME: 'workflow:resume',
    STOP: 'workflow:stop',
    GET_STATUS: 'workflow:getStatus',
    
    // 事件 (Main → Renderer)
    PROGRESS: 'workflow:progress',
    REVIEW_REQUEST: 'workflow:review',
    PHASE_COMPLETE: 'workflow:phaseComplete',
    COMPLETE: 'workflow:complete',
    ERROR: 'workflow:error',
  },

  // ========== 设置 ==========
  SETTINGS: {
    GET: 'settings:get',
    SET: 'settings:set',
    GET_ALL: 'settings:getAll',
  },

  // ========== 窗口 ==========
  WINDOW: {
    MINIMIZE: 'window:minimize',
    MAXIMIZE: 'window:maximize',
    CLOSE: 'window:close',
    IS_MAXIMIZED: 'window:isMaximized',
  },

  // ========== Shell ==========
  SHELL: {
    OPEN_EXTERNAL: 'shell:openExternal',
    SHOW_IN_FOLDER: 'shell:showItemInFolder',
  },

  // ========== 日志 ==========
  LOG: 'log',
} as const;
```

### 8.2 IPC 处理器实现

```typescript
// electron/main/ipc/workflow.handler.ts

import { ipcMain, BrowserWindow } from 'electron';
import { IPC_CHANNELS } from './channels';
import PythonBridge from '../python-bridge';

export function setupWorkflowHandlers(
  mainWindow: BrowserWindow,
  pythonBridge: PythonBridge
) {
  // 启动工作流
  ipcMain.handle(IPC_CHANNELS.WORKFLOW.START, async (_, projectId, config) => {
    try {
      pythonBridge.send('workflow:start', {
        projectId,
        config
      });
      return { success: true };
    } catch (error) {
      return { success: false, error: error.message };
    }
  });

  // 暂停工作流
  ipcMain.handle(IPC_CHANNELS.WORKFLOW.PAUSE, async (_, projectId) => {
    pythonBridge.send('workflow:pause', { projectId });
    return { success: true };
  });

  // 恢复工作流
  ipcMain.handle(IPC_CHANNELS.WORKFLOW.RESUME, async (_, projectId, userInput) => {
    pythonBridge.send('workflow:resume', { projectId, userInput });
    return { success: true };
  });

  // 停止工作流
  ipcMain.handle(IPC_CHANNELS.WORKFLOW.STOP, async (_, projectId) => {
    pythonBridge.send('workflow:stop', { projectId });
    return { success: true };
  });

  // 获取状态
  ipcMain.handle(IPC_CHANNELS.WORKFLOW.GET_STATUS, async (_, projectId) => {
    return new Promise((resolve) => {
      const handler = (message) => {
        if (message.type === 'status' && message.payload.projectId === projectId) {
          pythonBridge.off('message', handler);
          resolve(message.payload);
        }
      };
      pythonBridge.on('message', handler);
      pythonBridge.send('workflow:getStatus', { projectId });
      
      // 超时处理
      setTimeout(() => {
        pythonBridge.off('message', handler);
        resolve(null);
      }, 5000);
    });
  });

  // 监听 Python 消息并转发到渲染进程
  pythonBridge.on('message', (message) => {
    switch (message.type) {
      case 'progress':
        mainWindow.webContents.send(IPC_CHANNELS.WORKFLOW.PROGRESS, message.payload);
        break;
      case 'review:request':
        mainWindow.webContents.send(IPC_CHANNELS.WORKFLOW.REVIEW_REQUEST, message.payload);
        break;
      case 'phase:complete':
        mainWindow.webContents.send(IPC_CHANNELS.WORKFLOW.PHASE_COMPLETE, message.payload);
        break;
      case 'workflow:complete':
        mainWindow.webContents.send(IPC_CHANNELS.WORKFLOW.COMPLETE, message.payload);
        break;
      case 'error':
        mainWindow.webContents.send(IPC_CHANNELS.WORKFLOW.ERROR, message.payload);
        break;
      case 'log':
        mainWindow.webContents.send(IPC_CHANNELS.LOG, message.payload);
        break;
    }
  });
}
```

---

## 9. 状态管理

### 9.1 Zustand Store 设计

```typescript
// src/stores/workflow.store.ts

import { create } from 'zustand';
import { devtools, persist } from 'zustand/middleware';

// 类型定义
interface WorkflowState {
  // 状态
  status: 'idle' | 'loading' | 'running' | 'paused' | 'review' | 'completed' | 'error';
  currentPhase: 'input' | 'analysis' | 'screenplay' | 'visual' | null;
  progress: number;
  progressMessage: string;
  
  // 审核
  reviewRequest: ReviewRequest | null;
  
  // 结果
  analysisResult: AnalysisResult | null;
  screenplayResult: ScreenplayResult | null;
  visualResult: VisualResult | null;
  
  // 日志
  logs: LogEntry[];
  
  // 错误
  error: Error | null;
}

interface WorkflowActions {
  // 工作流控制
  startWorkflow: (projectId: string, config: WorkflowConfig) => Promise<void>;
  pauseWorkflow: () => void;
  resumeWorkflow: (userInput?: string) => void;
  stopWorkflow: () => void;
  
  // 审核操作
  submitReview: (action: ReviewAction, feedback?: string) => void;
  
  // 状态更新
  setProgress: (progress: number, message: string) => void;
  setReviewRequest: (request: ReviewRequest | null) => void;
  setAnalysisResult: (result: AnalysisResult) => void;
  setScreenplayResult: (result: ScreenplayResult) => void;
  setVisualResult: (result: VisualResult) => void;
  
  // 日志
  addLog: (log: LogEntry) => void;
  clearLogs: () => void;
  
  // 重置
  reset: () => void;
}

type WorkflowStore = WorkflowState & WorkflowActions;

const initialState: WorkflowState = {
  status: 'idle',
  currentPhase: null,
  progress: 0,
  progressMessage: '',
  reviewRequest: null,
  analysisResult: null,
  screenplayResult: null,
  visualResult: null,
  logs: [],
  error: null,
};

export const useWorkflowStore = create<WorkflowStore>()(
  devtools(
    persist(
      (set, get) => ({
        ...initialState,

        startWorkflow: async (projectId, config) => {
          set({ status: 'loading', error: null });
          
          try {
            const result = await window.api.workflow.start(projectId, config);
            if (result.success) {
              set({ status: 'running', currentPhase: 'input' });
            } else {
              set({ status: 'error', error: new Error(result.error) });
            }
          } catch (error) {
            set({ status: 'error', error: error as Error });
          }
        },

        pauseWorkflow: () => {
          window.api.workflow.pause(get().projectId);
          set({ status: 'paused' });
        },

        resumeWorkflow: (userInput) => {
          window.api.workflow.resume(get().projectId, userInput);
          set({ status: 'running', reviewRequest: null });
        },

        stopWorkflow: () => {
          window.api.workflow.stop(get().projectId);
          set({ status: 'idle', currentPhase: null, progress: 0 });
        },

        submitReview: (action, feedback) => {
          const { reviewRequest } = get();
          if (reviewRequest) {
            window.api.workflow.resume(get().projectId, 
              JSON.stringify({ action, feedback })
            );
            set({ status: 'running', reviewRequest: null });
          }
        },

        setProgress: (progress, message) => {
          set({ progress, progressMessage: message });
        },

        setReviewRequest: (request) => {
          set({ 
            status: request ? 'review' : 'running',
            reviewRequest: request 
          });
        },

        setAnalysisResult: (result) => {
          set({ analysisResult: result });
        },

        setScreenplayResult: (result) => {
          set({ screenplayResult: result });
        },

        setVisualResult: (result) => {
          set({ visualResult: result });
        },

        addLog: (log) => {
          set((state) => ({
            logs: [...state.logs.slice(-999), log] // 保留最近1000条
          }));
        },

        clearLogs: () => {
          set({ logs: [] });
        },

        reset: () => {
          set(initialState);
        },
      }),
      {
        name: 'workflow-store',
        partialize: (state) => ({
          // 只持久化结果,不持久化状态
          analysisResult: state.analysisResult,
          screenplayResult: state.screenplayResult,
          visualResult: state.visualResult,
        }),
      }
    )
  )
);
```

### 9.2 React Query 数据获取

```typescript
// src/hooks/useProject.ts

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../services/api';

// 获取项目详情
export function useProject(projectId: string | null) {
  return useQuery({
    queryKey: ['project', projectId],
    queryFn: () => api.getProject(projectId!),
    enabled: !!projectId,
    refetchInterval: 5000, // 每5秒刷新状态
  });
}

// 创建项目
export function useCreateProject() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: ({ name, novelPath }: { name: string; novelPath: string }) =>
      api.createProject(name, novelPath),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] });
    },
  });
}

// 启动工作流
export function useStartWorkflow() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: ({ projectId, config }: { projectId: string; config: WorkflowConfig }) =>
      api.startWorkflow(projectId, config),
    onSuccess: (_, { projectId }) => {
      queryClient.invalidateQueries({ queryKey: ['project', projectId] });
    },
  });
}
```

### 9.3 SSE 进度监听 Hook

```typescript
// src/hooks/useProgressStream.ts

import { useEffect, useRef, useCallback } from 'react';
import { useWorkflowStore } from '../stores/workflow.store';

const API_BASE = 'http://127.0.0.1:8765';

export function useProgressStream(projectId: string | null) {
  const eventSourceRef = useRef<EventSource | null>(null);
  const { setProgress, setStatus, addLog } = useWorkflowStore();

  const connect = useCallback(() => {
    if (!projectId) return;

    // 创建 SSE 连接
    const url = `${API_BASE}/stream/progress/${projectId}`;
    eventSourceRef.current = new EventSource(url);

    // 进度事件
    eventSourceRef.current.addEventListener('progress', (event) => {
      const data = JSON.parse(event.data);
      setProgress(data.progress, data.message);
      addLog({
        level: 'info',
        message: data.message,
        timestamp: Date.now(),
      });
    });

    // 阶段完成事件
    eventSourceRef.current.addEventListener('phase_complete', (event) => {
      const data = JSON.parse(event.data);
      addLog({
        level: 'info',
        message: `阶段完成: ${data.phase}`,
        timestamp: Date.now(),
      });
    });

    // 完成事件
    eventSourceRef.current.addEventListener('complete', (event) => {
      const data = JSON.parse(event.data);
      setStatus('completed');
      addLog({
        level: 'info',
        message: '工作流完成',
        timestamp: Date.now(),
      });
      disconnect();
    });

    // 错误事件
    eventSourceRef.current.addEventListener('error', (event) => {
      try {
        const data = JSON.parse((event as MessageEvent).data);
        setStatus('error');
        addLog({
          level: 'error',
          message: data.message,
          timestamp: Date.now(),
        });
      } catch {
        // SSE 连接错误，尝试重连
        console.error('SSE connection error, reconnecting...');
      }
    });

    // 心跳
    eventSourceRef.current.addEventListener('heartbeat', () => {
      // 连接正常
    });

    eventSourceRef.current.onerror = () => {
      // 自动重连
      setTimeout(connect, 3000);
    };
  }, [projectId, setProgress, setStatus, addLog]);

  const disconnect = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
  }, []);

  useEffect(() => {
    connect();
    return disconnect;
  }, [connect, disconnect]);

  return { reconnect: connect, disconnect };
}
```

### 9.4 WebSocket 交互 Hook

```typescript
// src/hooks/useWebSocketInteraction.ts

import { useEffect, useRef, useCallback, useState } from 'react';
import { useWorkflowStore } from '../stores/workflow.store';

export function useWebSocketInteraction(projectId: string | null) {
  const wsRef = useRef<WebSocket | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const { setReviewRequest, setStatus } = useWorkflowStore();

  const connect = useCallback(() => {
    if (!projectId) return;

    const ws = new WebSocket(`ws://127.0.0.1:8765/ws/${projectId}`);
    wsRef.current = ws;

    ws.onopen = () => {
      setIsConnected(true);
      // 启动心跳
      const heartbeat = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: 'ping' }));
        }
      }, 30000);
      ws.addEventListener('close', () => clearInterval(heartbeat));
    };

    ws.onmessage = (event) => {
      const message = JSON.parse(event.data);
      
      switch (message.type) {
        case 'review:request':
          setReviewRequest(message);
          setStatus('review');
          break;
        case 'pong':
          // 心跳响应
          break;
        case 'command:ack':
          console.log('Command acknowledged:', message);
          break;
      }
    };

    ws.onclose = () => {
      setIsConnected(false);
      // 自动重连
      setTimeout(connect, 3000);
    };

    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
  }, [projectId, setReviewRequest, setStatus]);

  const disconnect = useCallback(() => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
  }, []);

  // 发送审核响应
  const submitReview = useCallback((action: string, feedback?: string, editedData?: any) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'review:submit',
        payload: { action, feedback, editedData },
      }));
      setReviewRequest(null);
      setStatus('running');
    }
  }, [setReviewRequest, setStatus]);

  // 发送控制命令
  const sendCommand = useCallback((command: 'pause' | 'resume' | 'stop') => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'command',
        command,
      }));
    }
  }, []);

  useEffect(() => {
    connect();
    return disconnect;
  }, [connect, disconnect]);

  return {
    isConnected,
    submitReview,
    sendCommand,
    reconnect: connect,
    disconnect,
  };
}
```

---

## 10. 部署与打包

### 10.1 打包配置

```typescript
// electron-builder.config.ts

import type { Configuration } from 'electron-builder';

const config: Configuration = {
  appId: 'com.novelanime.studio',
  productName: 'Novel to Anime Studio',
  copyright: 'Copyright © 2024',
  
  directories: {
    output: 'dist-electron',
    buildResources: 'resources',
  },
  
  files: [
    'out/**/*',
    'python-backend/**/*',
    '!python-backend/__pycache__/**',
    '!python-backend/**/*.pyc',
  ],
  
  // ========== macOS ==========
  mac: {
    target: ['dmg', 'zip'],
    icon: 'resources/icons/icon.icns',
    category: 'public.app-category.productivity',
    hardenedRuntime: true,
    gatekeeperAssess: false,
    entitlements: 'resources/entitlements.mac.plist',
    entitlementsInherit: 'resources/entitlements.mac.plist',
    extraResources: [
      {
        from: 'python-env-mac',
        to: 'python',
        filter: ['**/*'],
      },
    ],
  },
  dmg: {
    sign: false,
  },

  // ========== Windows ==========
  win: {
    target: ['nsis', 'zip'],
    icon: 'resources/icons/icon.ico',
    extraResources: [
      {
        from: 'python-env-win',
        to: 'python',
        filter: ['**/*'],
      },
    ],
  },
  nsis: {
    oneClick: false,
    perMachine: false,
    allowToChangeInstallationDirectory: true,
    installerIcon: 'resources/icons/icon.ico',
    uninstallerIcon: 'resources/icons/icon.ico',
    license: 'LICENSE',
  },

  // ========== Linux ==========
  linux: {
    target: ['AppImage', 'deb'],
    icon: 'resources/icons',
    category: 'Office',
    extraResources: [
      {
        from: 'python-env-linux',
        to: 'python',
        filter: ['**/*'],
      },
    ],
  },

  // ========== 发布配置 ==========
  publish: {
    provider: 'github',
    owner: 'your-org',
    repo: 'novel-to-anime-studio',
  },
};

export default config;
```

### 10.2 Python 环境打包

```bash
# scripts/bundle-python.sh

#!/bin/bash

# 使用 PyInstaller 打包 Python 环境
# 或使用 conda-pack / pyenv

# 方案1: PyInstaller (推荐)
pyinstaller \
  --name python-backend \
  --onedir \
  --noconfirm \
  --add-data "agents:agents" \
  --add-data "schemas:schemas" \
  --hidden-import=langchain \
  --hidden-import=langgraph \
  python-backend/server.py

# 方案2: conda-pack
conda pack -n novel-anime-env -o python-env.tar.gz

# 方案3: 使用 embedded Python (Windows)
# 下载 Python embeddable package
# 安装依赖到 Lib/site-packages
```

### 10.3 自动更新配置

```typescript
// electron/main/updater.ts

import { autoUpdater } from 'electron-updater';
import { BrowserWindow } from 'electron';

export function setupAutoUpdater(mainWindow: BrowserWindow) {
  autoUpdater.autoDownload = false;
  autoUpdater.autoInstallOnAppQuit = true;

  autoUpdater.on('checking-for-update', () => {
    mainWindow.webContents.send('update:checking');
  });

  autoUpdater.on('update-available', (info) => {
    mainWindow.webContents.send('update:available', info);
  });

  autoUpdater.on('update-not-available', () => {
    mainWindow.webContents.send('update:not-available');
  });

  autoUpdater.on('download-progress', (progress) => {
    mainWindow.webContents.send('update:progress', progress);
  });

  autoUpdater.on('update-downloaded', () => {
    mainWindow.webContents.send('update:downloaded');
  });

  autoUpdater.on('error', (error) => {
    mainWindow.webContents.send('update:error', error.message);
  });

  // 检查更新
  autoUpdater.checkForUpdates();
}
```

---

## 附录 A: 快捷键设计

| 快捷键 | 功能 |
|--------|------|
| `Cmd/Ctrl + N` | 新建项目 |
| `Cmd/Ctrl + O` | 打开项目 |
| `Cmd/Ctrl + S` | 保存项目 |
| `Cmd/Ctrl + Shift + S` | 另存为 |
| `Cmd/Ctrl + E` | 导出 |
| `Cmd/Ctrl + Enter` | 开始处理 |
| `Cmd/Ctrl + P` | 暂停/继续 |
| `Cmd/Ctrl + .` | 停止处理 |
| `Cmd/Ctrl + ,` | 设置 |
| `Cmd/Ctrl + 1-4` | 切换标签页 |
| `F5` | 刷新视图 |
| `Cmd/Ctrl + Shift + I` | 开发者工具 |

---

## 附录 B: 性能优化建议

### B.1 前端优化

1. **虚拟滚动**: 章节列表、日志使用虚拟滚动
2. **懒加载**: 分析结果、图片按需加载
3. **防抖节流**: 搜索、滚动事件处理
4. **Web Workers**: 大文本处理、数据转换
5. **状态分片**: 避免全局状态过大

### B.2 后端优化

1. **流式处理**: 大文件分块读取
2. **并行处理**: 多章节并行分析
3. **缓存**: 分析结果缓存
4. **增量更新**: 只传输变化的数据

### B.3 内存管理

1. **及时清理**: 完成阶段后清理中间数据
2. **限制历史**: 日志、历史记录限制条数
3. **图片压缩**: 预览图使用缩略图

---

## 附录 C: 安全考虑

1. **进程隔离**: 渲染进程禁用 Node 集成
2. **上下文隔离**: 使用 contextBridge 暴露 API
3. **内容安全策略**: 限制外部资源加载
4. **输入验证**: 所有用户输入进行验证
5. **API 密钥**: 敏感信息存储在主进程

---

## 附录 D: 项目文件夹结构

### D.1 manifest.json 项目配置文件

每个项目文件夹的根目录包含 `manifest.json` 配置文件：

```json
{
  "version": "1.0",
  "name": "三体改编项目",
  "created_at": "2024-12-26T10:30:00Z",
  "updated_at": "2024-12-26T15:45:00Z",
  "source": {
    "type": "file",
    "filename": "三体.txt",
    "encoding": "utf-8",
    "size": 450000,
    "hash": "sha256:abc123..."
  },
  "status": {
    "phase": "analysis",
    "progress": 75,
    "last_step": "character_extraction"
  },
  "config": {
    "llm_provider": "openrouter",
    "llm_model": "deepseek/deepseek-chat",
    "language": "zh-CN"
  },
  "phases": {
    "input": { "completed": true, "timestamp": "2024-12-26T10:35:00Z" },
    "analysis": { "completed": false, "progress": 75 },
    "screenplay": { "completed": false },
    "visual": { "completed": false }
  },
  "statistics": {
    "chapters": 48,
    "characters": 32,
    "scenes": 0,
    "word_count": 450000
  }
}
```

### D.2 项目判断逻辑

```python
# services/project_service.py

from pathlib import Path
import json
from typing import Optional
from pydantic import BaseModel

class ProjectStatus(BaseModel):
    exists: bool
    has_manifest: bool
    has_source: bool
    phase: Optional[str] = None
    progress: int = 0

def check_project_folder(folder_path: str) -> ProjectStatus:
    """检查项目文件夹状态"""
    path = Path(folder_path)
    
    if not path.exists():
        return ProjectStatus(exists=False, has_manifest=False, has_source=False)
    
    manifest_path = path / "manifest.json"
    source_path = path / "source"
    
    has_manifest = manifest_path.exists()
    has_source = source_path.exists() and any(source_path.iterdir())
    
    if has_manifest:
        with open(manifest_path) as f:
            manifest = json.load(f)
            return ProjectStatus(
                exists=True,
                has_manifest=True,
                has_source=has_source,
                phase=manifest.get("status", {}).get("phase"),
                progress=manifest.get("status", {}).get("progress", 0)
            )
    
    return ProjectStatus(
        exists=True,
        has_manifest=False,
        has_source=has_source
    )
```

## 附录 E: FastAPI 路由完整清单

### E.1 REST API 路由

| 方法 | 路径 | 描述 | 请求体 | 响应 |
|------|------|------|--------|------|
| `GET` | `/api/health` | 健康检查 | - | `{ status, timestamp }` |
| `POST` | `/api/projects` | 创建项目文件夹 | `{ name, path }` | `{ project_path, status }` |
| `GET` | `/api/projects/recent` | 获取最近项目列表 | - | `Project[]` |
| `POST` | `/api/projects/open` | 打开项目文件夹 | `{ path }` | `Project` |
| `GET` | `/api/projects/check` | 检查文件夹状态 | `?path=xxx` | `ProjectStatus` |
| `POST` | `/api/projects/{path}/upload` | 上传小说到项目 | `multipart/form-data` | `{ file_path }` |
| `POST` | `/api/projects/{path}/start` | 启动工作流 | `WorkflowConfig` | `{ status }` |
| `POST` | `/api/projects/{path}/stop` | 停止工作流 | - | `{ status }` |
| `POST` | `/api/projects/{path}/review` | 提交审核 | `ReviewSubmit` | `{ status }` |
| `GET` | `/api/projects/{path}/export` | 导出结果 | `?format=xxx` | `StreamingResponse` |
| `GET` | `/api/settings` | 获取全局设置 | - | `Settings` |
| `PUT` | `/api/settings` | 更新全局设置 | `Settings` | `Settings` |

### E.2 SSE 流端点

| 路径 | 描述 | 事件类型 |
|------|------|---------|
| `/stream/progress/{project_path}` | 进度流 | `progress`, `phase_complete`, `complete`, `error`, `heartbeat` |
| `/stream/logs/{project_path}` | 日志流 | `log`, `heartbeat` |

### E.3 WebSocket 端点

| 路径 | 描述 |
|------|------|
| `/ws/{project_path}` | 双向通信通道 (使用项目路径作为标识) |

**客户端消息类型:**
- `ping` - 心跳
- `review:submit` - 提交审核
- `command` - 控制命令 (pause/resume/stop)

**服务端消息类型:**
- `pong` - 心跳响应
- `review:request` - 审核请求
- `review:ack` - 审核确认
- `command:ack` - 命令确认
- `error` - 错误通知

---

## 附录 F: React 组件示例

### F.1 首页组件 (参考截图设计)

```tsx
// src/pages/Home/index.tsx

import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FolderPlus, FolderOpen, FileText, Search } from 'lucide-react';
import { useRecentProjects } from '../../hooks/useRecentProjects';
import { api } from '../../services/api';

export function HomePage() {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const { projects, isLoading } = useRecentProjects();

  const filteredProjects = projects.filter((p) =>
    p.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const handleNewProject = async () => {
    // 打开新建项目对话框
    window.api.project.showNewDialog();
  };

  const handleOpenProject = async () => {
    const result = await window.api.file.openFolder();
    if (result) {
      navigate(`/workspace?path=${encodeURIComponent(result)}`);
    }
  };

  const handleOpenRecentProject = (path: string) => {
    navigate(`/workspace?path=${encodeURIComponent(path)}`);
  };

  return (
    <div className="h-full flex flex-col bg-bg-primary">
      {/* 头部 Logo */}
      <div className="pt-12 pb-8 px-12">
        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-xl bg-gradient-to-br from-orange-400 to-orange-600 flex items-center justify-center">
            <span className="text-2xl">📖✨</span>
          </div>
          <div>
            <h1 className="text-2xl font-bold text-text-primary">小说影视化智能助手</h1>
            <p className="text-text-secondary">将文字转化为画面，让创意照进现实</p>
          </div>
        </div>
      </div>

      {/* 主内容区 */}
      <div className="flex-1 px-12 pb-8 flex gap-12">
        {/* 左侧: 开始区域 */}
        <div className="w-80 flex-shrink-0">
          <h2 className="text-sm font-medium text-text-secondary mb-4">开始</h2>
          
          <div className="space-y-2">
            <ActionButton
              icon={<FolderPlus size={20} />}
              title="新建项目"
              description="创建新的小说影视化项目"
              onClick={handleNewProject}
            />
            <ActionButton
              icon={<FolderOpen size={20} />}
              title="打开项目"
              description="打开已有的项目文件夹"
              onClick={handleOpenProject}
            />
            <ActionButton
              icon={<FileText size={20} />}
              title="从模板创建"
              description="使用预设模板快速开始"
              onClick={() => {}}
            />
          </div>

          {/* 快捷键 */}
          <div className="mt-8 pt-6 border-t border-border">
            <h3 className="text-sm text-text-secondary mb-3">快捷键</h3>
            <div className="space-y-2 text-sm">
              <ShortcutItem label="新建项目" keys={['⌘', 'N']} />
              <ShortcutItem label="打开项目" keys={['⌘', 'O']} />
              <ShortcutItem label="最近项目" keys={['⌘', 'R']} />
            </div>
          </div>
        </div>

        {/* 右侧: 最近项目 */}
        <div className="flex-1">
          <h2 className="text-sm font-medium text-text-secondary mb-4">最近项目</h2>
          
          {/* 搜索框 */}
          <div className="relative mb-4">
            <Search
              className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted"
              size={16}
            />
            <input
              type="text"
              placeholder="搜索项目..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 bg-bg-input border border-border rounded-lg text-text-primary placeholder:text-text-placeholder focus:outline-none focus:border-border-focus"
            />
          </div>

          {/* 项目列表 */}
          <div className="space-y-2">
            {filteredProjects.map((project) => (
              <ProjectCard
                key={project.path}
                name={project.name}
                date={project.updatedAt}
                onClick={() => handleOpenRecentProject(project.path)}
              />
            ))}
            
            {filteredProjects.length === 0 && !isLoading && (
              <div className="text-center py-12 text-text-muted">
                暂无最近项目
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 底部提示 */}
      <div className="px-12 py-4 text-center text-text-muted text-sm">
        💡 提示：拖拽文件夹到此窗口可直接打开项目
      </div>
    </div>
  );
}

// 操作按钮组件
function ActionButton({ icon, title, description, onClick }) {
  return (
    <button
      onClick={onClick}
      className="w-full flex items-center gap-4 p-4 rounded-lg hover:bg-bg-elevated transition-colors text-left group"
    >
      <div className="w-10 h-10 rounded-lg bg-bg-tertiary flex items-center justify-center text-text-secondary group-hover:text-text-primary transition-colors">
        {icon}
      </div>
      <div>
        <div className="font-medium text-text-primary">{title}</div>
        <div className="text-sm text-text-muted">{description}</div>
      </div>
    </button>
  );
}

// 快捷键显示组件
function ShortcutItem({ label, keys }) {
  return (
    <div className="flex justify-between items-center text-text-muted">
      <span>{label}</span>
      <div className="flex gap-1">
        {keys.map((key, i) => (
          <kbd
            key={i}
            className="px-2 py-0.5 bg-bg-tertiary rounded text-xs"
          >
            {key}
          </kbd>
        ))}
      </div>
    </div>
  );
}

// 项目卡片组件
function ProjectCard({ name, date, onClick }) {
  return (
    <button
      onClick={onClick}
      className="w-full flex items-center gap-4 p-4 rounded-lg bg-bg-secondary hover:bg-bg-elevated border border-border transition-colors text-left"
    >
      <div className="w-10 h-10 rounded-lg bg-bg-tertiary flex items-center justify-center">
        📖
      </div>
      <div className="flex-1 min-w-0">
        <div className="font-medium text-text-primary truncate">{name}</div>
        <div className="text-sm text-text-muted flex items-center gap-1">
          <span>📅</span>
          <span>{date || '未知'}</span>
        </div>
      </div>
    </button>
  );
}
```

### F.2 状态栏组件

```tsx
// src/components/StatusBar/index.tsx

import React from 'react';
import { Settings } from 'lucide-react';
import { useSystemStatus } from '../../hooks/useSystemStatus';

export function StatusBar() {
  const { taskCount, toolsReady, systemOnline } = useSystemStatus();

  return (
    <div className="h-8 bg-bg-primary border-t border-border flex items-center justify-between px-4 text-xs text-text-muted">
      {/* 左侧: 设置 */}
      <button className="flex items-center gap-1.5 hover:text-text-secondary transition-colors">
        <Settings size={14} />
        <span>设置</span>
      </button>

      {/* 中间: 版本和任务 */}
      <div className="flex items-center gap-4">
        <span>NOVEL-ANIME STUDIO V1.0.0</span>
        <span className="flex items-center gap-1.5">
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              taskCount > 0 ? 'bg-orange-500' : 'bg-gray-500'
            }`}
          />
          <span>{taskCount}个任务运行中</span>
        </span>
      </div>

      {/* 右侧: 状态指示 */}
      <div className="flex items-center gap-4">
        <span className="flex items-center gap-1.5">
          <span className={`w-1.5 h-1.5 rounded-full ${toolsReady ? 'bg-green-500' : 'bg-gray-500'}`} />
          <span>工具{toolsReady ? '已就绪' : '未就绪'}</span>
        </span>
        <span className="flex items-center gap-1.5">
          <span className={`w-1.5 h-1.5 rounded-full ${systemOnline ? 'bg-green-500' : 'bg-red-500'}`} />
          <span>系统{systemOnline ? '在线' : '离线'}</span>
        </span>
      </div>
    </div>
  );
}
```

### F.3 工作流进度组件

```tsx
// src/components/WorkflowProgress.tsx

import React from 'react';
import { useWorkflowStore } from '../stores/workflow.store';
import { Progress } from '@radix-ui/react-progress';
import { cn } from '../utils/cn';

const phases = [
  { key: 'input', label: '输入', icon: '📂' },
  { key: 'analysis', label: '分析', icon: '📊' },
  { key: 'screenplay', label: '剧本', icon: '✍️' },
  { key: 'visual', label: '视觉', icon: '🎨' },
  { key: 'complete', label: '完成', icon: '✅' },
];

export function WorkflowProgress() {
  const { status, currentPhase, progress, progressMessage } = useWorkflowStore();

  const currentIndex = phases.findIndex((p) => p.key === currentPhase);

  return (
    <div className="bg-bg-tertiary rounded-lg p-6">
      <h3 className="text-lg font-semibold mb-4">工作流进度</h3>
      
      {/* 阶段指示器 */}
      <div className="flex items-center justify-between mb-6">
        {phases.map((phase, index) => (
          <React.Fragment key={phase.key}>
            <div className="flex flex-col items-center">
              <div
                className={cn(
                  'w-10 h-10 rounded-full flex items-center justify-center text-lg',
                  index < currentIndex && 'bg-success text-white',
                  index === currentIndex && 'bg-primary text-white animate-pulse',
                  index > currentIndex && 'bg-bg-elevated text-text-muted'
                )}
              >
                {phase.icon}
              </div>
              <span className="text-xs mt-2 text-text-secondary">{phase.label}</span>
            </div>
            {index < phases.length - 1 && (
              <div
                className={cn(
                  'flex-1 h-0.5 mx-2',
                  index < currentIndex ? 'bg-success' : 'bg-bg-elevated'
                )}
              />
            )}
          </React.Fragment>
        ))}
      </div>

      {/* 进度条 */}
      <div className="space-y-2">
        <div className="flex justify-between text-sm">
          <span className="text-text-secondary">{progressMessage}</span>
          <span className="text-text-primary font-mono">{progress}%</span>
        </div>
        <Progress.Root
          className="h-2 bg-bg-elevated rounded-full overflow-hidden"
          value={progress}
        >
          <Progress.Indicator
            className="h-full bg-gradient-to-r from-primary to-purple-500 transition-all duration-300"
            style={{ width: `${progress}%` }}
          />
        </Progress.Root>
      </div>

      {/* 状态标签 */}
      <div className="mt-4 flex items-center gap-2">
        <span
          className={cn(
            'px-2 py-1 rounded-full text-xs font-medium',
            status === 'running' && 'bg-info/20 text-info',
            status === 'paused' && 'bg-warning/20 text-warning',
            status === 'completed' && 'bg-success/20 text-success',
            status === 'error' && 'bg-error/20 text-error',
            status === 'review' && 'bg-purple-500/20 text-purple-400'
          )}
        >
          {status === 'running' && '运行中'}
          {status === 'paused' && '已暂停'}
          {status === 'completed' && '已完成'}
          {status === 'error' && '错误'}
          {status === 'review' && '等待审核'}
        </span>
      </div>
    </div>
  );
}
```

### F.4 审核对话框组件

```tsx
// src/components/ReviewDialog.tsx

import React, { useState } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { useWorkflowStore } from '../stores/workflow.store';
import { useWebSocketInteraction } from '../hooks/useWebSocketInteraction';
import { motion, AnimatePresence } from 'framer-motion';

export function ReviewDialog({ projectId }: { projectId: string }) {
  const { reviewRequest } = useWorkflowStore();
  const { submitReview } = useWebSocketInteraction(projectId);
  const [feedback, setFeedback] = useState('');

  if (!reviewRequest) return null;

  const handleSubmit = (action: string) => {
    submitReview(action, feedback);
    setFeedback('');
  };

  return (
    <Dialog.Root open={!!reviewRequest}>
      <AnimatePresence>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 bg-black/50 backdrop-blur-sm" />
          <Dialog.Content asChild>
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 20 }}
              className="fixed top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-full max-w-lg bg-bg-secondary rounded-xl shadow-xl p-6"
            >
              {/* 标题 */}
              <Dialog.Title className="text-xl font-semibold flex items-center gap-2">
                ⏸️ 审核请求 - {reviewRequest.phase}阶段完成
              </Dialog.Title>

              {/* 内容 */}
              <div className="mt-4 space-y-4">
                <Dialog.Description className="text-text-secondary">
                  {reviewRequest.message}
                </Dialog.Description>

                {/* 数据预览 */}
                <div className="bg-bg-tertiary rounded-lg p-4 max-h-60 overflow-auto">
                  <pre className="text-sm font-mono text-text-primary">
                    {JSON.stringify(reviewRequest.data, null, 2)}
                  </pre>
                </div>

                {/* 反馈输入 */}
                <div>
                  <label className="text-sm text-text-secondary">
                    您的反馈 (可选)
                  </label>
                  <textarea
                    value={feedback}
                    onChange={(e) => setFeedback(e.target.value)}
                    className="w-full mt-1 p-3 bg-bg-tertiary rounded-lg border border-border focus:border-primary outline-none resize-none"
                    rows={3}
                    placeholder="输入您的反馈或修改建议..."
                  />
                </div>
              </div>

              {/* 操作按钮 */}
              <div className="mt-6 flex gap-3 justify-end">
                <button
                  onClick={() => handleSubmit('reject')}
                  className="px-4 py-2 rounded-lg bg-error/20 text-error hover:bg-error/30 transition"
                >
                  ❌ 拒绝
                </button>
                <button
                  onClick={() => handleSubmit('revise')}
                  className="px-4 py-2 rounded-lg bg-warning/20 text-warning hover:bg-warning/30 transition"
                >
                  🔄 返回修改
                </button>
                <button
                  onClick={() => handleSubmit('edit')}
                  className="px-4 py-2 rounded-lg bg-info/20 text-info hover:bg-info/30 transition"
                >
                  ✏️ 手动编辑
                </button>
                <button
                  onClick={() => handleSubmit('approve')}
                  className="px-4 py-2 rounded-lg bg-success text-white hover:bg-success/90 transition"
                >
                  ✅ 确认通过
                </button>
              </div>
            </motion.div>
          </Dialog.Content>
        </Dialog.Portal>
      </AnimatePresence>
    </Dialog.Root>
  );
}
```

### F.5 日志查看器组件

```tsx
// src/components/LogViewer.tsx

import React, { useRef, useEffect } from 'react';
import { useWorkflowStore } from '../stores/workflow.store';
import { cn } from '../utils/cn';
import { useVirtualizer } from '@tanstack/react-virtual';

const levelColors = {
  debug: 'text-text-muted',
  info: 'text-info',
  warn: 'text-warning',
  error: 'text-error',
};

export function LogViewer() {
  const { logs, clearLogs } = useWorkflowStore();
  const parentRef = useRef<HTMLDivElement>(null);

  // 虚拟滚动（性能优化）
  const virtualizer = useVirtualizer({
    count: logs.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => 24,
    overscan: 5,
  });

  // 自动滚动到底部
  useEffect(() => {
    if (parentRef.current) {
      parentRef.current.scrollTop = parentRef.current.scrollHeight;
    }
  }, [logs.length]);

  return (
    <div className="bg-bg-tertiary rounded-lg overflow-hidden">
      <div className="flex items-center justify-between px-4 py-2 border-b border-border">
        <h3 className="text-sm font-medium">📜 日志</h3>
        <button
          onClick={clearLogs}
          className="text-xs text-text-muted hover:text-text-secondary"
        >
          清空
        </button>
      </div>
      
      <div
        ref={parentRef}
        className="h-48 overflow-auto font-mono text-xs p-2"
      >
        <div
          style={{ height: `${virtualizer.getTotalSize()}px`, position: 'relative' }}
        >
          {virtualizer.getVirtualItems().map((virtualItem) => {
            const log = logs[virtualItem.index];
            const time = new Date(log.timestamp).toLocaleTimeString();
            
            return (
              <div
                key={virtualItem.key}
                style={{
                  position: 'absolute',
                  top: 0,
                  left: 0,
                  width: '100%',
                  height: `${virtualItem.size}px`,
                  transform: `translateY(${virtualItem.start}px)`,
                }}
                className="flex items-center gap-2 px-2 hover:bg-bg-elevated"
              >
                <span className="text-text-muted">[{time}]</span>
                <span className={cn('uppercase w-12', levelColors[log.level])}>
                  {log.level}
                </span>
                <span className="text-text-primary truncate">{log.message}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
```

---

## 附录 G: 依赖清单

### G.1 前端 package.json

```json
{
  "name": "novel-to-anime-studio",
  "version": "1.0.0",
  "main": "out/main/index.js",
  "scripts": {
    "dev": "electron-vite dev",
    "build": "electron-vite build",
    "preview": "electron-vite preview",
    "package": "electron-builder"
  },
  "dependencies": {
    "@radix-ui/react-dialog": "^1.0.5",
    "@radix-ui/react-progress": "^1.0.3",
    "@radix-ui/react-tabs": "^1.0.4",
    "@tanstack/react-query": "^5.17.0",
    "@tanstack/react-virtual": "^3.0.0",
    "axios": "^1.6.5",
    "framer-motion": "^10.18.0",
    "lucide-react": "^0.309.0",
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "react-dropzone": "^14.2.3",
    "react-hook-form": "^7.49.3",
    "react-router-dom": "^6.21.2",
    "reactflow": "^11.10.2",
    "zod": "^3.22.4",
    "zustand": "^4.4.7"
  },
  "devDependencies": {
    "@types/react": "^18.2.48",
    "@types/react-dom": "^18.2.18",
    "autoprefixer": "^10.4.17",
    "electron": "^29.0.0",
    "electron-builder": "^24.9.1",
    "electron-vite": "^2.0.0",
    "postcss": "^8.4.33",
    "tailwindcss": "^3.4.1",
    "typescript": "^5.3.3",
    "vite": "^5.0.12"
  }
}
```

### G.2 后端 requirements.txt

```txt
# Web 框架
fastapi>=0.109.0
uvicorn[standard]>=0.27.0
python-multipart>=0.0.6
sse-starlette>=2.0.0
websockets>=12.0
orjson>=3.9.12

# 数据验证
pydantic>=2.5.3

# 异步支持
aiofiles>=23.2.1
httpx>=0.26.0

# AI/Agent
langchain>=0.1.1
langgraph>=0.0.20
langchain-openai>=0.0.3
langchain-community>=0.0.12

# 工具库
python-dotenv>=1.0.0
rich>=13.7.0
tenacity>=8.2.3

# 图像生成
replicate>=0.22.0
pillow>=10.2.0

# 开发工具
pytest>=7.4.4
pytest-asyncio>=0.23.3
black>=24.1.0
ruff>=0.1.13
```

---

*本架构设计文档持续更新中*

