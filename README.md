# Novel-to-Anime Studio (Volcano 分支)

将小说/网文自动转化为动漫风格视觉内容的桌面工作站。本分支已全面适配**火山引擎方舟（Ark）API**，使用豆包系列模型完成文本生成、图片生成和视频生成。

## 模型配置

| 能力 | 模型 | 说明 |
|------|------|------|
| 文本生成 (LLM) | `doubao-seed-1-8-251215` | 豆包大模型 1.8，用于角色提取、剧本改编、分镜生成等 |
| 图片生成 | `doubao-seedream-4-5-251128` | Seedream 4.5，支持文生图 / 图生图 |
| 视频生成 | `doubao-seedance-1-5-pro-251215` | Seedance 1.5 Pro，支持文生视频 / 图生视频 |

## 快速开始

### 1. 环境要求

- Python >= 3.11
- Node.js >= 18
- ffmpeg（视频处理需要）

### 2. 配置环境变量

在项目根目录创建 `.env` 文件：

```env
ARK_API_KEY=你的火山引擎方舟API密钥
```

> API 密钥获取方式：登录 [火山引擎控制台](https://console.volcengine.com) → 方舟大模型服务平台 → API Key 管理

### 3. 安装依赖

```bash
# 创建 Python 虚拟环境并安装依赖
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt  # 或使用 pdm install

# 安装前端依赖
cd frontend
npm install
```

### 4. 启动应用

```bash
cd frontend
npm run dev
```

启动后会自动拉起后端服务（端口 8765）和 Electron 桌面应用。

## 技术架构

```
novel_split/
├── backend/                 # FastAPI 后端服务
│   ├── api/                 # REST API 路由
│   ├── services/            # 业务逻辑
│   │   ├── media/           # 媒体生成（图片/视频）
│   │   │   └── providers/   # 供应商实现
│   │   │       ├── fal_image/   # 图片生成 (Seedream)
│   │   │       └── seedance/    # 视频生成 (Seedance)
│   │   ├── media_worker.py  # 媒体任务调度器
│   │   └── download_worker.py # 资源下载器
│   └── models/              # 数据模型
├── core/                    # 核心配置
│   └── config/
│       ├── api_config.py    # API 地址 & 密钥管理
│       └── llm_config.py    # LLM 模型配置
├── frontend/                # Electron + React 前端
│   ├── electron/            # Electron 主进程
│   └── src/                 # React 应用
├── agents/                  # LangChain/LangGraph Agent
└── .env                     # 环境变量（不提交到 Git）
```

## 火山引擎 API 说明

本分支使用火山引擎方舟的 OpenAI 兼容接口：

- **API 地址**：`https://ark.cn-beijing.volces.com/api/v3`
- **图片生成**：`POST /images/generations`（同步，直接返回图片 URL）
- **视频生成**：`POST /contents/generations/tasks`（异步，需轮询任务状态）
- **文本生成**：`POST /chat/completions`（OpenAI 兼容格式）

### 相关文档

- [Seedream 4.0-4.5 教程](https://www.volcengine.com/docs/82379/1824121)
- [Seedance 视频生成](https://www.volcengine.com/docs/82379/1366799)
- [方舟模型列表](https://www.volcengine.com/docs/82379/1330310)
- [方舟模型价格](https://www.volcengine.com/docs/82379/1544106)

## 与 main 分支的主要差异

1. **API 供应商**：从第三方代理切换为火山引擎方舟直连
2. **图片生成**：Seedream 4.5，已关闭水印（`"watermark": false`）
3. **视频生成**：Seedance 1.5 Pro，异步任务轮询
4. **Bug 修复**：
   - 修复 media_worker 同步 API 结果丢失（跳过无效轮询）
   - 修复 download_worker `path_service` 变量作用域导致 SSE 广播失败
5. **模型列表**：仅保留火山引擎豆包模型

## License

Private
