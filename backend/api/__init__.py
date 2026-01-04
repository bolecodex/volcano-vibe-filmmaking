"""
API 路由模块
"""
from fastapi import APIRouter

from .projects import router as projects_router
from .characters import router as characters_router
# from .narrative import router as narrative_router  # TODO: agents.narrative_agent 不存在
# from .worldbuilding import router as worldbuilding_router  # TODO: agents.worldbuilding_agent 不存在
# from .screenplay import router as screenplay_router  # TODO: agents.screenplay_agent 不存在
from .storyboard import router as storyboard_router
# from .style_anchor import router as style_anchor_router  # TODO: agents.style_anchor_agent 不存在
# from .character_visual import router as character_visual_router  # TODO: agents.character_visual_agent 不存在
from .tasks import router as tasks_router
from .novel_analyzer import router as novel_analyzer_router
from .analysis_storage import router as analysis_storage_router
from .image_gen import router as image_gen_router
from .character_library import router as character_library_router
from .llm_settings import router as llm_settings_router, init_llm_config
from .assets import router as assets_router
from .character_creator import router as character_creator_router
from .novel_project import router as novel_project_router

# 创建主路由
api_router = APIRouter()

# 注册子路由
api_router.include_router(projects_router, prefix="/projects", tags=["项目管理"])
api_router.include_router(characters_router, prefix="/characters", tags=["角色管理"])
# api_router.include_router(narrative_router, prefix="/narrative", tags=["叙事分析"])  # TODO: agents.narrative_agent 不存在
# api_router.include_router(worldbuilding_router, prefix="/worldbuilding", tags=["世界观构建"])  # TODO: agents.worldbuilding_agent 不存在
# api_router.include_router(screenplay_router, prefix="/screenplay", tags=["剧本管理"])  # TODO: agents.screenplay_agent 不存在
api_router.include_router(storyboard_router, prefix="/storyboard", tags=["分镜管理"])
# api_router.include_router(style_anchor_router, prefix="/style-anchor", tags=["风格锚点"])  # TODO: agents.style_anchor_agent 不存在
# api_router.include_router(character_visual_router, prefix="/character-visual", tags=["角色视觉"])  # TODO: agents.character_visual_agent 不存在
api_router.include_router(tasks_router, prefix="/tasks", tags=["异步任务"])
api_router.include_router(novel_analyzer_router, prefix="/novel-analyzer", tags=["小说分析"])
api_router.include_router(analysis_storage_router, prefix="/analysis", tags=["分析结果存储"])
api_router.include_router(image_gen_router, prefix="/image-gen", tags=["图像生成对话"])
api_router.include_router(character_library_router, prefix="/character-library", tags=["角色库"])
api_router.include_router(llm_settings_router, prefix="/llm", tags=["LLM 设置"])
api_router.include_router(assets_router, prefix="/assets", tags=["统一素材中心"])
api_router.include_router(character_creator_router, prefix="/character-creator", tags=["角色创建助手"])
api_router.include_router(novel_project_router, prefix="/novel-project", tags=["小说项目助手"])

# 初始化 LLM 配置
init_llm_config()

__all__ = ["api_router"]
