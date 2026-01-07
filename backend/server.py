"""
Novel-to-Anime FastAPI 后端服务

启动方式:
    python -m backend.server
    
    或使用 uvicorn:
    uvicorn backend.server:app --reload --port 8765
"""
import os
import sys
from pathlib import Path
from datetime import datetime
from contextlib import asynccontextmanager

# 确保父目录在路径中
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.api import api_router
from backend.services.image_worker import start_image_worker, stop_image_worker


# ============ Pydantic 模型 ============

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    timestamp: str
    version: str
    python_backend: bool = True


# ============ 生命周期管理 ============

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    print("🚀 Novel-to-Anime Backend 启动中...")
    print(f"   工作目录: {os.getcwd()}")
    print(f"   Python 版本: {sys.version}")
    
    # 启动图片生成 Worker
    worker_enabled = os.environ.get("IMAGE_WORKER_ENABLED", "true").lower() == "true"
    worker_concurrency = int(os.environ.get("IMAGE_WORKER_CONCURRENCY", "3"))
    
    if worker_enabled:
        print(f"   🖼️ 图片生成 Worker 启动中 (并发数: {worker_concurrency})...")
        start_image_worker(max_workers=worker_concurrency)
    else:
        print("   ⚠️ 图片生成 Worker 已禁用 (IMAGE_WORKER_ENABLED=false)")
    
    yield
    
    # 关闭时
    if worker_enabled:
        print("   🛑 停止图片生成 Worker...")
        stop_image_worker()
    
    print("👋 Novel-to-Anime Backend 关闭")


# ============ 创建应用 ============

app = FastAPI(
    title="Novel-to-Anime API",
    description="""
## 小说影视化智能助手 API

将小说转化为动漫剧本的后端服务。

### 功能模块

- **项目管理**: 创建、打开、管理小说项目
- **章节切割**: 自动切割小说章节
- **章节查询**: 获取章节列表和内容
- **角色管理**: 查询、修改、删除角色信息和关系
- **叙事分析**: 分析叙事结构、幕结构、冲突、情节节点、故事线、人物弧光
- **世界观构建**: 分析世界观设定、时代、地理、社会体系、力量体系、势力组织

### 通信方式

- REST API: `/api/*` - 标准请求/响应
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# ============ 中间件配置 ============

# CORS 配置（允许 Electron 应用访问）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Electron 应用
    # 注意：如果 allow_origins 使用 "*"，则不能同时启用 allow_credentials，否则会生成不符合规范的响应头组合
    # （Access-Control-Allow-Origin: * + Access-Control-Allow-Credentials: true），导致部分浏览器/Electron SSE 连接无法正常接收消息。
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 请求日志中间件
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """记录请求日志"""
    start_time = datetime.now()
    
    response = await call_next(request)
    
    duration = (datetime.now() - start_time).total_seconds() * 1000
    print(f"[{request.method}] {request.url.path} - {response.status_code} ({duration:.1f}ms)")
    
    return response


# ============ 路由注册 ============

# 静态文件服务 - 挂载 output 目录用于提供本地图片
output_path = Path(__file__).parent.parent / "output"
if output_path.exists():
    app.mount("/static/output", StaticFiles(directory=str(output_path)), name="output_files")
    print(f"   静态文件目录: {output_path}")

# 静态文件服务 - 挂载 data 目录用于提供风格预览图等
data_path = Path(__file__).parent.parent / "data"
if data_path.exists():
    app.mount("/static/data", StaticFiles(directory=str(data_path)), name="data_files")
    print(f"   数据文件目录: {data_path}")

# 健康检查
@app.get("/api/health", response_model=HealthResponse, tags=["系统"])
async def health_check():
    """
    健康检查接口
    
    用于验证服务是否正常运行
    """
    return HealthResponse(
        status="ok",
        timestamp=datetime.now().isoformat(),
        version="1.0.0",
        python_backend=True
    )


# 注册 API 路由
app.include_router(api_router, prefix="/api")


# ============ 异常处理 ============

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理"""
    print(f"❌ 错误: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": str(exc),
            "detail": "服务器内部错误"
        }
    )


# ============ 启动入口 ============

def main():
    """主入口函数"""
    import uvicorn
    
    port = int(os.environ.get("PORT", 8765))
    host = os.environ.get("HOST", "127.0.0.1")
    reload = os.environ.get("RELOAD", "false").lower() == "true"
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║           Novel-to-Anime Backend Server                      ║
╠══════════════════════════════════════════════════════════════╣
║  地址: http://{host}:{port}                                   
║  文档: http://{host}:{port}/docs                              
║  健康: http://{host}:{port}/api/health                        
╚══════════════════════════════════════════════════════════════╝
    """)
    
    uvicorn.run(
        "backend.server:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


if __name__ == "__main__":
    main()

