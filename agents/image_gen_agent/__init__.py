"""
🎨 ImageGenAgent - 图像生成 Agent

支持多轮对话的交互式图像生成助手。
根据分镜头数据和用户要求，智能决策生图/改图。

主要功能：
- 多轮对话：持续优化图像生成
- 智能决策：自动判断文生图/图生图
- 上下文感知：结合分镜头数据生成
- 角色一致性：使用角色参考图

使用示例：
    from agents.image_gen_agent import ImageGenAgent
    
    # 创建 Agent
    agent = ImageGenAgent()
    
    # 启动会话
    session = agent.start_session(
        analysis_id="xxx-xxx", 
        scene_id=1, 
        shot_id=3
    )
    
    # 多轮对话
    response = agent.chat(session.session_id, "生成这个镜头的图片")
    response = agent.chat(session.session_id, "把光线调暗一些")
    response = agent.chat(session.session_id, "角色的表情更凶狠一点")
"""

from .agent import (
    ImageGenAgent,
    create_image_gen_agent,
    quick_generate,
)

from .state import (
    ImageGenState,
    GenerationRecord,
    GenerationMode,
    ConversationMessage,
)

from .session import SessionManager
from .context_loader import ContextLoader

from .tools import (
    IMAGE_GEN_TOOLS,
    CONTEXT_TOOLS,
    PROMPT_TOOLS,
    IMAGE_TOOLS,
    create_agent_tools,
)

from .prompts import (
    AGENT_SYSTEM_PROMPT,
    PROMPT_GENERATION_TEMPLATE,
    PROMPT_REFINEMENT_TEMPLATE,
)

__all__ = [
    # Agent
    "ImageGenAgent",
    "create_image_gen_agent",
    "quick_generate",
    
    # State
    "ImageGenState",
    "GenerationRecord",
    "GenerationMode",
    "ConversationMessage",
    
    # Session
    "SessionManager",
    
    # Context
    "ContextLoader",
    
    # Tools
    "IMAGE_GEN_TOOLS",
    "CONTEXT_TOOLS",
    "PROMPT_TOOLS",
    "IMAGE_TOOLS",
    "create_agent_tools",
    
    # Prompts
    "AGENT_SYSTEM_PROMPT",
    "PROMPT_GENERATION_TEMPLATE",
    "PROMPT_REFINEMENT_TEMPLATE",
]

