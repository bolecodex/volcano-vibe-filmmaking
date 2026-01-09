#!/bin/bash

# Novel-to-Anime 项目启动脚本
# 使用方式: ./start.sh [--reload] [--port PORT]

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# 默认配置
BACKEND_PORT=${BACKEND_PORT:-8765}
BACKEND_HOST=${BACKEND_HOST:-127.0.0.1}
RELOAD=""

# 脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 解析命令行参数
while [[ $# -gt 0 ]]; do
    case $1 in
        --reload)
            RELOAD="--reload"
            shift
            ;;
        --port)
            BACKEND_PORT="$2"
            shift 2
            ;;
        --host)
            BACKEND_HOST="$2"
            shift 2
            ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --reload      启用后端热重载模式"
            echo "  --port PORT   指定后端端口 (默认: 8765)"
            echo "  --host HOST   指定后端主机 (默认: 127.0.0.1)"
            echo "  -h, --help    显示帮助信息"
            exit 0
            ;;
        *)
            echo -e "${RED}未知参数: $1${NC}"
            exit 1
            ;;
    esac
done

echo -e "${CYAN}╔══════════════════════════════════════════════════════════════╗${NC}"
echo -e "${CYAN}║         Novel-to-Anime 项目启动脚本                          ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════════════════════════════╝${NC}"
echo ""

# 停止现有进程
stop_existing() {
    echo -e "${YELLOW}🔍 正在查找运行中的进程...${NC}"
    
    # 停止后端进程
    local backend_pids=$(lsof -ti :$BACKEND_PORT 2>/dev/null || true)
    if [ -n "$backend_pids" ]; then
        echo -e "${YELLOW}📌 发现后端进程占用端口 $BACKEND_PORT: $backend_pids${NC}"
        for pid in $backend_pids; do
            echo -e "${YELLOW}   正在终止进程 PID: $pid${NC}"
            kill -9 $pid 2>/dev/null || true
        done
        sleep 1
        echo -e "${GREEN}✅ 后端旧进程已终止${NC}"
    else
        echo -e "${GREEN}✅ 没有发现占用端口 $BACKEND_PORT 的进程${NC}"
    fi
    
    # 停止 uvicorn 进程
    local uvicorn_pids=$(pgrep -f "uvicorn backend.server" 2>/dev/null || true)
    if [ -n "$uvicorn_pids" ]; then
        echo -e "${YELLOW}📌 发现 uvicorn 进程: $uvicorn_pids${NC}"
        for pid in $uvicorn_pids; do
            kill -9 $pid 2>/dev/null || true
        done
        sleep 1
    fi
    
    # 停止 Electron 进程
    local electron_pids=$(pgrep -f "electron-vite" 2>/dev/null || true)
    if [ -n "$electron_pids" ]; then
        echo -e "${YELLOW}📌 发现 Electron 进程: $electron_pids${NC}"
        for pid in $electron_pids; do
            kill -9 $pid 2>/dev/null || true
        done
        sleep 1
        echo -e "${GREEN}✅ 前端旧进程已终止${NC}"
    fi
}

# 启动后端服务
start_backend() {
    echo ""
    echo -e "${BLUE}╭─────────────────────────────────────────────────────────────╮${NC}"
    echo -e "${BLUE}│ 🚀 启动后端服务                                             │${NC}"
    echo -e "${BLUE}╰─────────────────────────────────────────────────────────────╯${NC}"
    echo -e "${BLUE}   地址: http://$BACKEND_HOST:$BACKEND_PORT${NC}"
    echo -e "${BLUE}   文档: http://$BACKEND_HOST:$BACKEND_PORT/docs${NC}"
    
    if [ -n "$RELOAD" ]; then
        echo -e "${BLUE}   模式: 热重载${NC}"
    fi
    echo ""
    
    cd "$SCRIPT_DIR"
    
    # 使用 pdm 运行后端服务
    pdm run uvicorn backend.server:app --host $BACKEND_HOST --port $BACKEND_PORT $RELOAD &
    BACKEND_PID=$!
    
    echo -e "${GREEN}✅ 后端服务已启动 (PID: $BACKEND_PID)${NC}"
    echo ""
    
    # 等待后端启动
    sleep 2
}

# 启动前端服务
start_frontend() {
    echo -e "${MAGENTA}╭─────────────────────────────────────────────────────────────╮${NC}"
    echo -e "${MAGENTA}│ 🎨 启动前端服务 (Electron)                                  │${NC}"
    echo -e "${MAGENTA}╰─────────────────────────────────────────────────────────────╯${NC}"
    echo ""
    
    cd "$SCRIPT_DIR/frontend"
    
    # 启动前端开发服务器
    npm run dev &
    FRONTEND_PID=$!
    
    echo -e "${GREEN}✅ 前端服务已启动 (PID: $FRONTEND_PID)${NC}"
    echo ""
}

# 显示状态
show_status() {
    echo ""
    echo -e "${CYAN}╔══════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${CYAN}║ ✨ 所有服务已启动                                            ║${NC}"
    echo -e "${CYAN}╚══════════════════════════════════════════════════════════════╝${NC}"
    echo ""
    echo -e "${GREEN}📊 服务状态:${NC}"
    echo -e "${GREEN}   • 后端服务: http://$BACKEND_HOST:$BACKEND_PORT${NC}"
    echo -e "${GREEN}   • API 文档: http://$BACKEND_HOST:$BACKEND_PORT/docs${NC}"
    echo -e "${GREEN}   • 前端应用: Electron 窗口${NC}"
    echo ""
    echo -e "${YELLOW}💡 提示:${NC}"
    echo -e "${YELLOW}   • 按 Ctrl+C 停止所有服务${NC}"
    echo -e "${YELLOW}   • 查看日志请查看终端输出${NC}"
    echo ""
}

# 清理函数
cleanup() {
    echo ""
    echo -e "${YELLOW}👋 正在关闭所有服务...${NC}"
    
    # 终止后端进程
    if [ -n "$BACKEND_PID" ]; then
        kill -9 $BACKEND_PID 2>/dev/null || true
        echo -e "${GREEN}✅ 后端服务已停止${NC}"
    fi
    
    # 终止前端进程
    if [ -n "$FRONTEND_PID" ]; then
        kill -9 $FRONTEND_PID 2>/dev/null || true
        echo -e "${GREEN}✅ 前端服务已停止${NC}"
    fi
    
    # 清理所有相关进程
    pkill -f "uvicorn backend.server" 2>/dev/null || true
    pkill -f "electron-vite" 2>/dev/null || true
    
    echo -e "${CYAN}👋 再见!${NC}"
    exit 0
}

# 主流程
main() {
    stop_existing
    start_backend
    start_frontend
    show_status
    
    # 等待进程
    wait
}

# 捕获 Ctrl+C
trap cleanup INT TERM

# 执行主流程
main
