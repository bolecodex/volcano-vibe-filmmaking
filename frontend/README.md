# Volcano Vibe Filmmaking 前端应用

基于 Electron + React + TypeScript 的桌面应用前端。

## 技术栈

- **Electron 29**: 桌面应用框架
- **React 18**: UI 框架
- **TypeScript**: 类型安全
- **Vite**: 构建工具
- **Tailwind CSS**: 样式框架
- **React Query**: 数据获取和缓存
- **React Router**: 路由管理

## 项目结构

```
frontend/
├── electron/          # Electron 主进程和预加载脚本
│   ├── main/         # 主进程代码
│   └── preload/      # 预加载脚本
├── src/              # React 前端代码
│   ├── components/   # UI 组件
│   ├── pages/        # 页面组件
│   ├── services/     # API 服务
│   ├── types/        # TypeScript 类型定义
│   └── styles/       # 样式文件
└── resources/        # 资源文件
```

## 开发

### 安装依赖

```bash
cd frontend
npm install
```

### 启动开发服务器

```bash
npm run dev
```

### 构建

```bash
npm run build
```

### 打包

```bash
npm run package
```

## API 接口

前端通过 HTTP REST API 与后端通信，默认后端地址：`http://127.0.0.1:8765`

主要接口：
- `POST /api/projects/open` - 打开项目
- `GET /api/projects/current` - 获取当前项目
- `GET /api/projects/recent` - 获取最近项目列表

## 注意事项

1. 确保后端服务已启动（`python -m backend.server`）
2. 开发时使用 `npm run dev` 启动，会自动连接后端
3. 打包前需要先构建后端 Python 环境
