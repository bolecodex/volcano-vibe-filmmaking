# -*- coding: utf-8 -*-
"""
Checkpointer 服务

提供持久化的 LangGraph checkpointer，用于保存对话历史。
使用 SQLite 存储，支持跨 Agent 实例保持对话上下文。
"""

import os
from pathlib import Path
from typing import Optional

# 数据库路径
_DB_PATH = Path(__file__).parent.parent.parent / "data" / "checkpoints.db"

# 全局 checkpointer 实例
_checkpointer = None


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
    
    # 确保目录存在
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        # 尝试使用 SQLite checkpointer
        from langgraph.checkpoint.sqlite import SqliteSaver
        import sqlite3
        
        # 创建连接
        conn = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
        _checkpointer = SqliteSaver(conn)
        
        print(f"✅ 已启用 SQLite Checkpointer: {_DB_PATH}")
        return _checkpointer
        
    except ImportError:
        # 如果没有安装 langgraph-checkpoint-sqlite，回退到内存模式
        print("⚠️ langgraph-checkpoint-sqlite 未安装，回退到内存模式")
        from langgraph.checkpoint.memory import InMemorySaver
        _checkpointer = InMemorySaver()
        return _checkpointer
    except Exception as e:
        print(f"⚠️ SQLite Checkpointer 初始化失败: {e}，回退到内存模式")
        from langgraph.checkpoint.memory import InMemorySaver
        _checkpointer = InMemorySaver()
        return _checkpointer


def reset_checkpointer():
    """重置 checkpointer（用于测试）"""
    global _checkpointer
    _checkpointer = None
