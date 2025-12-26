"""
🎬 StoryboardAgent 工具函数

提供 Agent 使用的工具函数：
- 加载输入数据
- 生成分镜
- 验证分镜
- 保存结果
"""

from typing import Dict, Any, Optional, TYPE_CHECKING
from langchain_core.tools import tool

if TYPE_CHECKING:
    from .agent import StoryboardAgent

# 全局 agent 引用
_agent: Optional["StoryboardAgent"] = None


def set_agent(agent: "StoryboardAgent"):
    """设置全局 agent 引用"""
    global _agent
    _agent = agent


def get_agent() -> "StoryboardAgent":
    """获取全局 agent 引用"""
    if _agent is None:
        raise RuntimeError("Agent 未初始化，请先调用 set_agent()")
    return _agent


# ============================================================================
# 工具函数定义
# ============================================================================

@tool
def load_inputs() -> Dict[str, Any]:
    """
    加载输入文件，包括剧本、角色信息和风格锚点。
    
    这是分镜设计的第一步，必须先执行。
    
    Returns:
        加载结果，包含:
        - episodes_count: 集数
        - scenes_count: 场景总数
        - has_characters: 是否有角色信息
        - has_style_anchor: 是否有风格锚点
    """
    agent = get_agent()
    return agent.generator.load_inputs()


@tool
def get_episode_list() -> Dict[str, Any]:
    """
    获取已加载的集数列表。
    
    Returns:
        集数列表信息
    """
    agent = get_agent()
    state = agent.generator.state
    
    episodes = []
    for ep in state.episodes_data:
        episodes.append({
            "episode_number": ep.get("episode_number"),
            "title": ep.get("title", ""),
            "scene_count": len(ep.get("scenes", [])),
        })
    
    return {
        "total_episodes": len(episodes),
        "episodes": episodes,
    }


@tool
def generate_episode_storyboard(episode_number: int) -> Dict[str, Any]:
    """
    为指定集生成分镜脚本。
    
    Args:
        episode_number: 集数
        
    Returns:
        生成结果，包含:
        - success: 是否成功
        - scene_count: 场景数
        - frame_count: 帧数
        - total_duration: 总时长
    """
    import asyncio
    
    agent = get_agent()
    state = agent.generator.state
    
    # 查找指定集的数据
    episode_data = None
    for ep in state.episodes_data:
        if ep.get("episode_number") == episode_number:
            episode_data = ep
            break
    
    if not episode_data:
        return {"success": False, "error": f"未找到第 {episode_number} 集的数据"}
    
    # 运行异步生成
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    result = loop.run_until_complete(
        agent.generator.generate_episode_storyboard(episode_data)
    )
    
    # 添加到结果列表
    state.episode_storyboards.append(result)
    
    return {
        "success": True,
        "episode_number": result.episode_number,
        "scene_count": len(result.scenes),
        "frame_count": result.total_frames,
        "total_duration": result.total_duration,
    }


@tool
def generate_all_storyboards() -> Dict[str, Any]:
    """
    并发生成所有集的分镜脚本。
    
    Returns:
        生成结果，包含:
        - success: 是否成功
        - episodes_count: 生成的集数
        - total_frames: 总帧数
    """
    import asyncio
    
    agent = get_agent()
    
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    loop.run_until_complete(agent.generator.generate_all_storyboards())
    
    state = agent.generator.state
    
    return {
        "success": True,
        "episodes_count": len(state.episode_storyboards),
        "total_frames": state.total_frames,
        "total_scenes": state.processed_scenes,
    }


@tool
def validate_storyboard() -> Dict[str, Any]:
    """
    验证已生成的分镜脚本。
    
    Returns:
        验证结果，包含:
        - is_valid: 是否通过验证
        - errors: 错误列表
        - warnings: 警告列表
        - suggestions: 建议列表
    """
    from .validator import validate_storyboard as _validate
    
    agent = get_agent()
    state = agent.generator.state
    
    if not state.episode_storyboards:
        return {"error": "没有可验证的分镜数据，请先生成分镜"}
    
    return _validate(state.episode_storyboards, state.config)


@tool
def save_storyboard() -> Dict[str, Any]:
    """
    保存分镜脚本到文件。
    
    输出文件：
    - episodes/episode_XX.json: 分集分镜
    - storyboard.json: 完整分镜
    - 分镜脚本.md: Markdown 文档
    
    Returns:
        保存结果，包含:
        - success: 是否成功
        - files: 保存的文件列表
    """
    agent = get_agent()
    return agent.generator.save_storyboard()


@tool
def get_processing_status() -> Dict[str, Any]:
    """
    获取当前处理状态。
    
    Returns:
        处理状态，包含:
        - total_episodes: 总集数
        - processed_episodes: 已处理集数
        - total_scenes: 总场景数
        - processed_scenes: 已处理场景数
        - total_frames: 总帧数
    """
    agent = get_agent()
    return agent.generator.state.get_summary()


@tool
def get_scene_storyboard(episode_number: int, scene_number: int) -> Dict[str, Any]:
    """
    获取指定场景的分镜脚本。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        
    Returns:
        场景分镜数据
    """
    agent = get_agent()
    state = agent.generator.state
    
    # 查找指定集
    for ep in state.episode_storyboards:
        if ep.episode_number == episode_number:
            # 查找指定场景
            for scene in ep.scenes:
                if scene.scene_number == scene_number:
                    return {
                        "success": True,
                        "scene": scene.to_dict(),
                    }
            return {"error": f"未找到场景 {scene_number}"}
    
    return {"error": f"未找到第 {episode_number} 集的分镜数据"}


# ============================================================================
# 工具列表
# ============================================================================

STORYBOARD_TOOLS = [
    load_inputs,
    get_episode_list,
    generate_episode_storyboard,
    generate_all_storyboards,
    validate_storyboard,
    save_storyboard,
    get_processing_status,
    get_scene_storyboard,
]


def create_agent_tools(agent: "StoryboardAgent"):
    """
    创建绑定到指定 agent 的工具列表
    
    Args:
        agent: StoryboardAgent 实例
        
    Returns:
        工具列表
    """
    set_agent(agent)
    return STORYBOARD_TOOLS

