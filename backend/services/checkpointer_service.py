# -*- coding: utf-8 -*-
"""
Checkpointer 服务

提供持久化的 LangGraph checkpointer，用于保存对话历史。
使用 SQLite 存储，支持跨 Agent 实例保持对话上下文。
"""

import os
import sys
from pathlib import Path
from typing import Optional

# 全局 checkpointer 实例
_checkpointer = None


def _get_checkpoints_db_path() -> Path:
    """
    获取 checkpoints 数据库路径
    
    支持以下优先级:
    1. 环境变量 DATA_DIR
    2. 打包环境: 当前工作目录下的 data
    3. 开发环境: 项目根目录下的 data
    """
    # 优先使用环境变量
    data_dir = os.environ.get('DATA_DIR')
    if data_dir:
        return Path(data_dir) / "checkpoints.db"
    
    # 检查是否是打包环境
    is_frozen = getattr(sys, 'frozen', False)
    
    if is_frozen:
        # 打包环境：使用当前工作目录
        return Path.cwd() / "data" / "checkpoints.db"
    else:
        # 开发环境：使用项目根目录
        return Path(__file__).parent.parent.parent / "data" / "checkpoints.db"


def get_checkpointer():
    """
    获取全局 SQLite checkpointer 实例
    
    使用 SQLite 持久化对话状态，支持：
    - 跨 Agent 实例保持对话历史
    - 服务重启后恢复对话上下文
    
    Returns:
        SqliteSaver 实例
    """
    global _checkpointer
    
    if _checkpointer is not None:
        return _checkpointer
    
    # 获取数据库路径
    db_path = _get_checkpoints_db_path()
    
    # 确保目录存在
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        # 尝试使用 SQLite checkpointer
        from langgraph.checkpoint.sqlite import SqliteSaver
        import sqlite3
        
        # 创建连接
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
        _checkpointer = SqliteSaver(conn)
        
        print(f"[OK] 已启用 SQLite Checkpointer: {db_path}")
        return _checkpointer
        
    except ImportError:
        # 如果没有安装 langgraph-checkpoint-sqlite，回退到内存模式
        print("[WARN] langgraph-checkpoint-sqlite 未安装，回退到内存模式")
        from langgraph.checkpoint.memory import InMemorySaver
        _checkpointer = InMemorySaver()
        return _checkpointer
    except Exception as e:
        print(f"[WARN] SQLite Checkpointer 初始化失败: {e}，回退到内存模式")
        from langgraph.checkpoint.memory import InMemorySaver
        _checkpointer = InMemorySaver()
        return _checkpointer


def reset_checkpointer():
    """重置 checkpointer（用于测试）"""
    global _checkpointer
    _checkpointer = None
