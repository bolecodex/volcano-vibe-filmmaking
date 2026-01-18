#!/bin/bash

# Novel-to-Anime 后端服务重启脚本
# 使用方式: ./restart.sh [--reload] [--port PORT]

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 默认配置
PORT=${PORT:-8765}
HOST=${HOST:-127.0.0.1}
RELOAD=""
RELOAD_MODE="false"

# 脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# 解析命令行参数
while [[ $# -gt 0 ]]; do
    case $1 in
        --reload)
            RELOAD="--reload"
            RELOAD_MODE="true"
            shift
            ;;
        --port)
            PORT="$2"
            shift 2
            ;;
        --host)
            HOST="$2"
            shift 2
            ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --reload      启用热重载模式"
            echo "  --port PORT   指定端口 (默认: 8765)"
            echo "  --host HOST   指定主机 (默认: 127.0.0.1)"
            echo "  -h, --help    显示帮助信息"
            exit 0
            ;;
        *)
            echo -e "${RED}未知参数: $1${NC}"
            exit 1
            ;;
    esac
done

echo -e "${BLUE}╔══════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║         Novel-to-Anime 后端服务重启脚本                      ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════════════════════════╝${NC}"
echo ""

# 停止现有进程
stop_existing() {
    echo -e "${YELLOW}🔍 正在查找运行中的后端进程...${NC}"
    
    # 查找占用指定端口的进程
    local pids=$(lsof -ti :$PORT 2>/dev/null || true)
    
    if [ -n "$pids" ]; then
        echo -e "${YELLOW}📌 发现进程占用端口 $PORT: $pids${NC}"
        for pid in $pids; do
            echo -e "${YELLOW}   正在终止进程 PID: $pid${NC}"
            kill -9 $pid 2>/dev/null || true
        done
        sleep 1
        echo -e "${GREEN}✅ 旧进程已终止${NC}"
    else
        echo -e "${GREEN}✅ 没有发现占用端口 $PORT 的进程${NC}"
    fi
    
    # 额外检查 uvicorn 进程
    local uvicorn_pids=$(pgrep -f "uvicorn backend.server" 2>/dev/null || true)
    if [ -n "$uvicorn_pids" ]; then
        echo -e "${YELLOW}📌 发现 uvicorn 进程: $uvicorn_pids${NC}"
        for pid in $uvicorn_pids; do
            echo -e "${YELLOW}   正在终止进程 PID: $pid${NC}"
            kill -9 $pid 2>/dev/null || true
        done
        sleep 1
    fi
}

# 启动后端服务
start_server() {
    echo ""
    echo -e "${BLUE}🚀 正在启动后端服务...${NC}"
    echo -e "${BLUE}   项目目录: $PROJECT_ROOT${NC}"
    echo -e "${BLUE}   地址: http://$HOST:$PORT${NC}"
    echo -e "${BLUE}   文档: http://$HOST:$PORT/docs${NC}"
    
    if [ -n "$RELOAD" ]; then
        echo -e "${BLUE}   模式: 热重载${NC}"
        # 标记为热重载，供服务在关闭时使用快速关闭逻辑
        export RELOAD_MODE="$RELOAD_MODE"
    fi
    echo ""
    
    # 切换到项目根目录
    cd "$PROJECT_ROOT"
    
    # 启动服务
    # --timeout-graceful-shutdown 2: reload 时最多等待 2 秒关闭连接
    if [ -n "$RELOAD" ]; then
        uvicorn backend.server:app --host $HOST --port $PORT $RELOAD --timeout-graceful-shutdown 2
    else
        uvicorn backend.server:app --host $HOST --port $PORT
    fi
}

# 主流程
main() {
    stop_existing
    start_server
}

# 捕获 Ctrl+C
trap 'echo -e "\n${YELLOW}👋 正在关闭服务...${NC}"; exit 0' INT TERM

# 执行主流程
main

