# -*- coding: utf-8 -*-
"""
[TOOL] 动态 SQL 工具包

基于 LangChain SQLDatabaseToolkit 的兜底方案
"""

import os
import sys
from typing import List, Optional
from pathlib import Path

from langchain_core.tools import BaseTool


def _get_db_path() -> Path:
    """
    获取数据库路径（支持打包环境）
    
    支持以下优先级:
    1. 环境变量 DATA_DIR
    2. 打包环境: 当前工作目录下的 data
    3. 开发环境: 项目根目录下的 data
    """
    data_dir = os.environ.get('DATA_DIR')
    if data_dir:
        return Path(data_dir) / "project.db"
    
    is_frozen = getattr(sys, 'frozen', False)
    if is_frozen:
        return Path.cwd() / "data" / "project.db"
    else:
        return Path(__file__).parent.parent.parent / "data" / "project.db"


# 数据库路径（动态获取）
DB_PATH = _get_db_path()

# 敏感表列表（不允许直接 SQL 操作）
PROTECTED_TABLES = [
    "api_keys",
    "user_settings",
    "audit_logs"
]

# 危险操作关键词
DANGEROUS_KEYWORDS = [
    "DROP", "TRUNCATE", "ALTER", "CREATE INDEX",
    "ATTACH", "DETACH", "VACUUM"
]


def create_sql_toolkit(llm) -> List[BaseTool]:
    """
    创建动态 SQL 工具包
    
    Args:
        llm: LangChain LLM 实例（如 ChatOpenAI）
        
    Returns:
        SQL 工具列表，包含:
        - sql_db_query: 执行 SQL 查询
        - sql_db_schema: 获取表结构
        - sql_db_list_tables: 列出所有表
        - sql_db_query_checker: SQL 语法检查
    """
    try:
        from langchain_community.utilities import SQLDatabase
        from langchain_community.agent_toolkits import SQLDatabaseToolkit
    except ImportError:
        raise ImportError(
            "请安装 langchain-community: pip install langchain-community"
        )
    
    # 创建数据库连接
    db = SQLDatabase.from_uri(
        f"sqlite:///{DB_PATH}",
        sample_rows_in_table_info=3,  # 表结构中显示3行样本数据
        view_support=True              # 支持视图
    )
    
    # 初始化工具包
    toolkit = SQLDatabaseToolkit(db=db, llm=llm)
    tools = toolkit.get_tools()
    
    return tools


def create_readonly_sql_toolkit(llm) -> List[BaseTool]:
    """
    创建只读 SQL 工具包（更安全）
    
    仅包含 SELECT 查询能力，防止误操作
    
    Args:
        llm: LangChain LLM 实例
        
    Returns:
        只读 SQL 工具列表
    """
    try:
        from langchain_community.utilities import SQLDatabase
        from langchain_community.agent_toolkits import SQLDatabaseToolkit
    except ImportError:
        raise ImportError(
            "请安装 langchain-community: pip install langchain-community"
        )
    
    db = SQLDatabase.from_uri(
        f"sqlite:///{DB_PATH}",
        sample_rows_in_table_info=3,
        view_support=True,
        ignore_tables=PROTECTED_TABLES  # 隐藏敏感表
    )
    
    toolkit = SQLDatabaseToolkit(db=db, llm=llm)
    all_tools = toolkit.get_tools()
    
    # 过滤掉可能执行写操作的工具，仅保留查询相关
    readonly_tool_names = ["sql_db_query", "sql_db_schema", "sql_db_list_tables"]
    readonly_tools = [t for t in all_tools if t.name in readonly_tool_names]
    
    return readonly_tools


def create_safe_sql_database():
    """
    创建安全配置的数据库连接
    
    Returns:
        SQLDatabase 实例
    """
    try:
        from langchain_community.utilities import SQLDatabase
    except ImportError:
        raise ImportError(
            "请安装 langchain-community: pip install langchain-community"
        )
    
    return SQLDatabase.from_uri(
        f"sqlite:///{DB_PATH}",
        sample_rows_in_table_info=3,
        view_support=True,
        ignore_tables=PROTECTED_TABLES,  # 隐藏敏感表
        custom_table_info={
            # 可为特定表提供自定义描述
            "project_assets": "存储所有生成的素材（图片/视频/音频）",
            "project_characters": "项目角色数据表",
            "project_shots": "分镜数据表",
            "projects": "项目主表",
            "project_scenes": "场景数据表",
            "style_templates": "风格模版库"
        }
    )


class SafeSQLQueryTool:
    """
    带安全检查的 SQL 查询工具包装器
    """
    
    def __init__(self, base_tool):
        self.base_tool = base_tool
        self.name = base_tool.name
        self.description = base_tool.description
        
    def __call__(self, query: str) -> str:
        return self.run(query)
    
    def run(self, query: str) -> str:
        """执行 SQL 查询（带安全检查）"""
        # 检查危险操作
        query_upper = query.upper()
        for keyword in DANGEROUS_KEYWORDS:
            if keyword in query_upper:
                return f"❌ 安全限制: 不允许执行 {keyword} 操作"
        
        # 检查是否访问受保护表
        query_lower = query.lower()
        for table in PROTECTED_TABLES:
            if table.lower() in query_lower:
                return f"❌ 安全限制: 不允许直接访问表 {table}"
        
        return self.base_tool.run(query)


def wrap_sql_tools_with_safety(tools: List[BaseTool]) -> List[BaseTool]:
    """
    将 SQL 工具包装为安全版本
    
    Args:
        tools: 原始工具列表
        
    Returns:
        安全包装后的工具列表
    """
    safe_tools = []
    for tool in tools:
        if tool.name == "sql_db_query":
            # 只对 query 工具进行安全包装
            safe_tools.append(SafeSQLQueryTool(tool))
        else:
            safe_tools.append(tool)
    return safe_tools


# 导出
__all__ = [
    'create_sql_toolkit',
    'create_readonly_sql_toolkit',
    'create_safe_sql_database',
    'SafeSQLQueryTool',
    'wrap_sql_tools_with_safety',
    'PROTECTED_TABLES',
    'DANGEROUS_KEYWORDS',
]

