"""
[TOOL] Agent 工具定义 (简化版)

直接包装 extractor 方法为 LangChain tools
"""

import json
from typing import TYPE_CHECKING, Any

from langchain_core.tools import tool

if TYPE_CHECKING:
    from .agent import ProjectSummaryAgent


def create_agent_tools(agent: "ProjectSummaryAgent"):
    """创建 Agent 工具集"""
    
    ext = agent.extractor
    
    def json_result(result: Any) -> str:
        """将结果转换为 JSON 字符串"""
        if isinstance(result, str):
            return result
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 项目加载
    # ========================================================================
    
    @tool
    def load_project(project_id: str) -> str:
        """
        加载项目
        
        通过项目ID从数据库加载项目及其 source_content。
        
        Args:
            project_id: 项目的 UUID
        """
        return json_result(ext.load_project(project_id))
    
    @tool
    def load_content(content: str) -> str:
        """
        直接加载小说/剧本内容
        
        不从数据库加载，直接传入内容进行分析。
        
        Args:
            content: 小说/剧本的文本内容
        """
        return json_result(ext.load_content(content))
    
    # ========================================================================
    # 分析功能
    # ========================================================================
    
    @tool
    def extract() -> str:
        """
        提取项目信息和元数据 ⭐
        
        一次性完成内容分析，生成：
        - 项目信息（名称、描述）
        - 元数据（题材、受众、基调、时代、世界观、概要、主题标签）
        """
        return json_result(ext.extract())
    
    @tool
    def extract_project_info() -> str:
        """单独提取项目基本信息（名称和描述）"""
        return json_result(ext.extract_project_info())
    
    @tool
    def extract_project_meta() -> str:
        """单独提取元数据（题材、受众、基调、时代、世界观、概要、主题标签）"""
        return json_result(ext.extract_project_meta())
    
    # ========================================================================
    # 保存功能
    # ========================================================================
    
    @tool
    def save_to_database() -> str:
        """将提取的项目信息和元数据保存到数据库的 Project 和 ProjectMeta 表"""
        return json_result(ext.save_to_database())
    
    @tool
    def save_using_db_tools() -> str:
        """使用 db_tools 工具函数保存"""
        return json_result(ext.save_using_tools())
    
    # ========================================================================
    # 查询功能
    # ========================================================================
    
    @tool
    def get_result() -> str:
        """获取完整提取结果"""
        return json_result(ext.get_result())
    
    @tool
    def get_formatted_output() -> str:
        """以用户友好的格式输出提取结果"""
        return ext.get_formatted_output() or "尚未进行分析，请先调用 extract"
    
    @tool
    def get_project_info() -> str:
        """获取项目信息"""
        if ext.state.is_extracted:
            return json_result({
                "name": ext.state.name,
                "description": ext.state.description,
            })
        return json_result({"error": "尚未提取信息"})
    
    @tool
    def get_project_meta() -> str:
        """获取元数据"""
        if ext.state.is_extracted:
            return json_result({
                "genre": ext.state.genre,
                "target_audience": ext.state.target_audience,
                "tone": ext.state.tone,
                "era": ext.state.era,
                "world_setting": ext.state.world_setting,
                "synopsis": ext.state.synopsis,
                "themes": ext.state.themes,
            })
        return json_result({"error": "尚未提取信息"})
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    @tool
    def run_full_extraction(project_id: str) -> str:
        """
        执行完整的项目概要提取流程
        
        自动执行: 加载项目 -> 提取信息 -> 保存数据库 -> 输出结果
        
        Args:
            project_id: 项目的 UUID
        """
        # Step 1: 加载
        load_result = ext.load_project(project_id)
        if not load_result.get("success"):
            return json_result({"error": f"加载失败: {load_result.get('error')}"})
        
        # Step 2: 提取
        extract_result = ext.extract()
        if not extract_result.get("success"):
            return json_result({"error": f"提取失败: {extract_result.get('error')}"})
        
        # Step 3: 保存
        save_result = ext.save_to_database()
        
        # Step 4: 格式化输出
        formatted = ext.get_formatted_output()
        
        return json_result({
            "success": True,
            "project": extract_result.get("project"),
            "meta": extract_result.get("meta"),
            "saved": save_result.get("success", False),
            "formatted_output": formatted,
        })
    
    # ========================================================================
    # db_tools 集成
    # ========================================================================
    
    @tool
    def get_current_project_context() -> str:
        """获取当前项目上下文（项目 ID 和数据库 ID）"""
        from backend.db_tools import get_project_context
        
        ctx = get_project_context()
        if ctx:
            return json_result({
                "project_id": ctx.project_id,
                "db_id": ctx.db_id,
                "name": ctx.name,
            })
        return json_result({"error": "未设置项目上下文"})
    
    @tool
    def set_current_project(project_id: str) -> str:
        """
        设置当前项目上下文
        
        Args:
            project_id: 项目的 UUID
        """
        from backend.db_tools import set_project_context
        
        if set_project_context(project_id):
            return json_result({"success": True, "message": f"已设置当前项目: {project_id}"})
        return json_result({"success": False, "error": f"项目不存在: {project_id}"})
    
    # 返回所有工具
    return [
        # 项目加载
        load_project,
        load_content,
        # 分析功能
        extract,
        extract_project_info,
        extract_project_meta,
        # 保存功能
        save_to_database,
        save_using_db_tools,
        # 查询功能
        get_result,
        get_formatted_output,
        get_project_info,
        get_project_meta,
        # 完整流程
        run_full_extraction,
        # db_tools 集成
        get_current_project_context,
        set_current_project,
    ]
