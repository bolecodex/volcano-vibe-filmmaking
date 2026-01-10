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
from backend.services.media_worker import start_media_worker, stop_media_worker, get_media_worker
from backend.services.download_worker import get_download_worker

# 保留旧导入以兼容其他可能使用的地方
from backend.services.image_worker import start_image_worker, stop_image_worker


# ============ Pydantic 模型 ============

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    timestamp: str
    version: str
    python_backend: bool = True


class WorkerStatsResponse(BaseModel):
    """Worker 统计响应"""
    running: bool
    max_workers: int
    task_types: list
    active_tasks_count: int
    active_by_type: dict
    registered_handlers: list


# ============ 生命周期管理 ============

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    print("🚀 Novel-to-Anime Backend 启动中...")
    print(f"   工作目录: {os.getcwd()}")
    print(f"   Python 版本: {sys.version}")
    
    # 启动统一媒体 Worker
    worker_enabled = os.environ.get("MEDIA_WORKER_ENABLED", "true").lower() == "true"
    worker_concurrency = int(os.environ.get("MEDIA_WORKER_CONCURRENCY", "3"))
    
    # 支持通过环境变量配置要处理的任务类型
    # 例如: MEDIA_WORKER_TYPES=image,video
    worker_types_str = os.environ.get("MEDIA_WORKER_TYPES", "image,video")
    worker_types = [t.strip() for t in worker_types_str.split(",") if t.strip()]
    
    # 下载 Worker
    download_worker = None
    download_worker_enabled = os.environ.get("DOWNLOAD_WORKER_ENABLED", "true").lower() == "true"
    
    if worker_enabled:
        types_display = ", ".join(worker_types)
        print(f"   🎬 统一媒体 Worker 启动中 (并发数: {worker_concurrency}, 类型: [{types_display}])...")
        start_media_worker(
            max_workers=worker_concurrency,
            task_types=worker_types,
        )
    else:
        print("   ⚠️ 媒体 Worker 已禁用 (MEDIA_WORKER_ENABLED=false)")
    
    # 启动下载 Worker（使用数据库队列模式）
    if download_worker_enabled:
        print("   📥 下载 Worker 启动中...")
        download_worker = get_download_worker(use_db_queue=True)
        download_worker.start()
    else:
        print("   ⚠️ 下载 Worker 已禁用 (DOWNLOAD_WORKER_ENABLED=false)")
    
    yield
    
    # 关闭时
    if download_worker_enabled and download_worker:
        print("   🛑 停止下载 Worker...")
        download_worker.stop()
    
    if worker_enabled:
        print("   🛑 停止媒体 Worker...")
        stop_media_worker()
    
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

def mount_static_files(app: FastAPI):
    """
    挂载静态文件服务
    
    支持以下优先级:
    1. 环境变量 OUTPUT_DIR / DATA_DIR
    2. 开发环境: 项目根目录下的 output / data
    3. 打包环境: 当前工作目录下的 output / data
    """
    # 检查是否是打包环境
    is_frozen = getattr(sys, 'frozen', False)
    
    print(f"   打包环境: {is_frozen}")
    if is_frozen and hasattr(sys, '_MEIPASS'):
        print(f"   PyInstaller 临时目录: {sys._MEIPASS}")
    
    # 获取 output 目录路径
    output_dir = os.environ.get('OUTPUT_DIR')
    if output_dir:
        output_path = Path(output_dir)
        print(f"   OUTPUT_DIR 环境变量: {output_dir}")
    elif is_frozen:
        # 打包环境：使用当前工作目录
        output_path = Path.cwd() / "output"
    else:
        # 开发环境：使用项目根目录
        output_path = Path(__file__).parent.parent / "output"
    
    # 获取 data 目录路径
    data_dir = os.environ.get('DATA_DIR')
    if data_dir:
        data_path = Path(data_dir)
        print(f"   DATA_DIR 环境变量: {data_dir}")
    elif is_frozen:
        # 打包环境：优先使用打包内的 data
        frozen_data = Path(sys._MEIPASS) / "data" if hasattr(sys, '_MEIPASS') else None
        if frozen_data and frozen_data.exists():
            data_path = frozen_data
        else:
            data_path = Path.cwd() / "data"
    else:
        # 开发环境
        data_path = Path(__file__).parent.parent / "data"
    
    # 挂载 output 目录
    print(f"   检查 output 目录: {output_path} (存在: {output_path.exists()})")
    if output_path.exists():
        try:
            app.mount("/static/output", StaticFiles(directory=str(output_path)), name="output_files")
            print(f"   ✅ 静态文件目录: {output_path}")
        except Exception as e:
            print(f"   ❌ 挂载 output 失败: {e}")
    else:
        # 尝试创建 output 目录
        try:
            output_path.mkdir(parents=True, exist_ok=True)
            app.mount("/static/output", StaticFiles(directory=str(output_path)), name="output_files")
            print(f"   ✅ 静态文件目录(已创建): {output_path}")
        except Exception as e:
            print(f"   ⚠️ 无法创建静态文件目录: {output_path} ({e})")
    
    # 挂载 data 目录
    print(f"   检查 data 目录: {data_path} (存在: {data_path.exists()})")
    if data_path.exists():
        try:
            app.mount("/static/data", StaticFiles(directory=str(data_path)), name="data_files")
            print(f"   ✅ 数据文件目录: {data_path}")
        except Exception as e:
            print(f"   ❌ 挂载 data 失败: {e}")

# 挂载静态文件服务（模块加载时执行）
print("📁 初始化静态文件服务...")
mount_static_files(app)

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


@app.get("/api/debug/paths", tags=["系统"])
async def debug_paths():
    """调试端点：查看路径信息"""
    is_frozen = getattr(sys, 'frozen', False)
    meipass = getattr(sys, '_MEIPASS', None)
    
    # 计算路径
    cwd = Path.cwd()
    output_cwd = cwd / "output"
    data_cwd = cwd / "data"
    
    output_file = Path(__file__).parent.parent / "output"
    data_file = Path(__file__).parent.parent / "data"
    
    return {
        "is_frozen": is_frozen,
        "_MEIPASS": str(meipass) if meipass else None,
        "cwd": str(cwd),
        "__file__": str(Path(__file__)),
        "paths": {
            "output_from_cwd": str(output_cwd),
            "output_from_cwd_exists": output_cwd.exists(),
            "output_from_file": str(output_file),
            "output_from_file_exists": output_file.exists(),
            "data_from_cwd": str(data_cwd),
            "data_from_cwd_exists": data_cwd.exists(),
            "data_from_file": str(data_file),
            "data_from_file_exists": data_file.exists(),
        },
        "env": {
            "OUTPUT_DIR": os.environ.get("OUTPUT_DIR"),
            "DATA_DIR": os.environ.get("DATA_DIR"),
        },
        "mounted_routes": [r.path for r in app.routes if hasattr(r, 'path')]
    }


# Worker 状态查询
@app.get("/api/worker/stats", response_model=WorkerStatsResponse, tags=["系统"])
async def get_worker_stats():
    """
    获取 MediaWorker 统计信息
    
    返回当前 Worker 的运行状态、活跃任务数等信息
    """
    worker = get_media_worker()
    stats = worker.get_stats()
    return WorkerStatsResponse(**stats)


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

