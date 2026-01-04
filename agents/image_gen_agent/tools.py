"""
🎨 ImageGenAgent 工具函数

提供 Agent 使用的 LangChain 工具：
- 上下文工具：加载镜头信息、获取角色图片
- 提示词工具：生成提示词、优化提示词、翻译提示词
- 图像生成工具：文生图、图生图、保存图片
"""

import json
import uuid
from typing import Dict, Any, List, Optional, TYPE_CHECKING
from pathlib import Path
from datetime import datetime

from langchain_core.tools import tool

if TYPE_CHECKING:
    from .agent import ImageGenAgent

from .state import ImageGenState, GenerationRecord, GenerationMode
from .prompts import (
    PROMPT_GENERATION_TEMPLATE,
    PROMPT_REFINEMENT_TEMPLATE,
    PROMPT_TRANSLATION_TEMPLATE,
)

# 全局 agent 引用
_agent: Optional["ImageGenAgent"] = None
_current_session_id: Optional[str] = None


def set_agent(agent: "ImageGenAgent"):
    """设置全局 agent 引用"""
    global _agent
    _agent = agent


def get_agent() -> "ImageGenAgent":
    """获取全局 agent 引用"""
    if _agent is None:
        raise RuntimeError("Agent 未初始化，请先调用 set_agent()")
    return _agent


def set_current_session(session_id: str):
    """设置当前会话ID"""
    global _current_session_id
    _current_session_id = session_id


def get_current_session_id() -> str:
    """获取当前会话ID"""
    if _current_session_id is None:
        raise RuntimeError("当前会话未设置")
    return _current_session_id


def get_current_state() -> ImageGenState:
    """获取当前会话状态"""
    agent = get_agent()
    session_id = get_current_session_id()
    state = agent.session_manager.get_session(session_id)
    if not state:
        raise RuntimeError(f"会话不存在: {session_id}")
    return state


# ============================================================================
# 上下文工具
# ============================================================================

@tool
def load_shot_context() -> Dict[str, Any]:
    """
    加载当前镜头的完整上下文信息。
    
    包括：镜头数据、场景信息、角色列表、当前图片状态。
    这是生图前了解绘图需求的必要步骤。
    
    Returns:
        镜头上下文信息，包含:
        - shot_data: 镜头数据（景别、构图等）
        - scene_data: 场景信息（环境、氛围等）
        - characters: 角色列表
        - has_image: 是否已有图片
        - current_image_url: 当前图片URL
    """
    state = get_current_state()
    
    return {
        "success": True,
        "shot_id": state.shot_id,
        "shot_data": state.shot_data,
        "scene_data": state.scene_data,
        "characters": state.characters_in_shot,
        "has_image": state.has_image,
        "current_image_url": state.current_image_url,
        "base_image_prompt": state.base_image_prompt,
        "style_prompt": state.style_prompt,
    }


@tool
def get_character_reference_images() -> Dict[str, Any]:
    """
    获取镜头中所有角色的参考图片URL。
    
    用于文生图时作为角色一致性参考。
    Seedream 4.5 支持最多 14 张参考图片。
    
    Returns:
        角色参考图片信息:
        - characters: 角色名列表
        - reference_images: {角色名: 图片URL} 映射
        - available_count: 可用参考图数量
    """
    state = get_current_state()
    
    # 筛选有图片的角色
    available_refs = {
        name: url 
        for name, url in state.character_reference_images.items()
        if url
    }
    
    return {
        "success": True,
        "characters": state.characters_in_shot,
        "reference_images": available_refs,
        "available_count": len(available_refs),
    }


@tool
def get_current_image() -> Dict[str, Any]:
    """
    获取镜头当前的图片URL/路径。
    
    如果镜头已有图片，返回图片信息，用于图生图改图。
    如果没有图片，返回 has_image=False，应使用文生图。
    
    Returns:
        当前图片信息:
        - has_image: 是否有图片
        - image_url: 图片URL
        - image_path: 本地路径
    """
    state = get_current_state()
    
    # 刷新镜头图片状态
    agent = get_agent()
    image_info = agent.context_loader.get_current_shot_image(state.shot_id)
    
    if image_info:
        state.current_image_url = image_info.get("image_url")
        state.current_image_path = image_info.get("image_path")
        state.has_image = True
    
    return {
        "success": True,
        "has_image": state.has_image,
        "image_url": state.current_image_url,
        "image_path": state.current_image_path,
    }


# ============================================================================
# 提示词工具
# ============================================================================

@tool
def generate_image_prompt(
    user_requirements: str = "",
    focus_elements: str = ""
) -> Dict[str, Any]:
    """
    生成图像绘制提示词。
    
    结合镜头的 image_prompt、用户要求、角色描述、场景氛围，
    生成完整的 Seedream 4.5 绘图提示词（英文）。
    
    Args:
        user_requirements: 用户的具体要求（如"更暗的光线"）
        focus_elements: 需要强调的元素（如"表情"、"动作"）
        
    Returns:
        生成的提示词:
        - prompt: 英文提示词
        - prompt_cn: 中文参考（用于记录）
    """
    state = get_current_state()
    agent = get_agent()
    
    # 构建角色信息
    characters_info = ""
    for char_name in state.characters_in_shot:
        characters_info += f"- {char_name}\n"
    if not characters_info:
        characters_info = "（无角色）"
    
    # 构建对白信息
    dialogues = ""
    shot_dialogues = state.shot_data.get("dialogues", [])
    for d in shot_dialogues:
        speaker = d.get("speaker", "")
        text = d.get("text", "")
        dialogues += f"- 【{speaker}】{text}\n"
    if not dialogues:
        dialogues = "（无对白）"
    
    # 构建风格上下文
    style_context = state.style_prompt or "anime style, high quality illustration"
    
    # 填充模板
    prompt_input = PROMPT_GENERATION_TEMPLATE.format(
        shot_number=state.shot_data.get("shot_number", ""),
        shot_type=state.shot_data.get("shot_type", "中景"),
        camera_angle=state.shot_data.get("camera_angle", "平视"),
        camera_movement=state.shot_data.get("camera_movement", "静止"),
        composition=state.shot_data.get("composition", ""),
        scene_name=state.scene_data.get("scene_name", ""),
        location=state.scene_data.get("location", ""),
        time_of_day=state.scene_data.get("time_of_day", ""),
        atmosphere=state.scene_data.get("atmosphere", ""),
        characters_info=characters_info,
        dialogues=dialogues,
        base_image_prompt=state.base_image_prompt or "",
        user_requirements=user_requirements or "无特殊要求",
        style_context=style_context,
    )
    
    # 调用 LLM 生成提示词
    from langchain_core.messages import HumanMessage
    
    response = agent.llm.invoke([HumanMessage(content=prompt_input)])
    generated_prompt = response.content.strip()
    
    # 更新状态
    state.current_prompt = generated_prompt
    state.updated_at = datetime.now()
    
    return {
        "success": True,
        "prompt": generated_prompt,
        "prompt_length": len(generated_prompt),
    }


@tool
def refine_prompt(
    modification_request: str
) -> Dict[str, Any]:
    """
    根据用户反馈优化提示词。
    
    用于多轮对话中，根据用户对上一次生成结果的反馈，
    调整提示词以生成更符合期望的图像。
    
    Args:
        modification_request: 用户的修改要求（如"光线更暗"、"表情更凶"）
        
    Returns:
        优化后的提示词:
        - prompt: 新的英文提示词
        - changes: 主要修改说明
    """
    state = get_current_state()
    agent = get_agent()
    
    # 获取当前提示词
    current_prompt = state.current_prompt
    if not current_prompt:
        # 如果没有当前提示词，先生成一个基础的
        current_prompt = state.base_image_prompt or ""
    
    # 构建优化请求
    prompt_input = PROMPT_REFINEMENT_TEMPLATE.format(
        current_prompt=current_prompt,
        modification_request=modification_request,
        shot_type=state.shot_data.get("shot_type", ""),
        camera_angle=state.shot_data.get("camera_angle", ""),
        scene_name=state.scene_data.get("scene_name", ""),
        characters=", ".join(state.characters_in_shot) or "无",
    )
    
    # 调用 LLM
    from langchain_core.messages import HumanMessage
    
    response = agent.llm.invoke([HumanMessage(content=prompt_input)])
    refined_prompt = response.content.strip()
    
    # 更新状态
    state.current_prompt = refined_prompt
    state.updated_at = datetime.now()
    
    return {
        "success": True,
        "prompt": refined_prompt,
        "original_prompt": current_prompt[:100] + "..." if len(current_prompt) > 100 else current_prompt,
        "modification": modification_request,
    }


@tool
def translate_prompt_to_english(prompt_cn: str) -> Dict[str, Any]:
    """
    将中文提示词翻译为英文。
    
    Seedream 4.5 使用英文提示词效果更好，
    此工具用于将中文描述转换为英文提示词。
    
    Args:
        prompt_cn: 中文提示词/描述
        
    Returns:
        翻译结果:
        - prompt_en: 英文提示词
        - original_cn: 原始中文
    """
    agent = get_agent()
    state = get_current_state()
    
    prompt_input = PROMPT_TRANSLATION_TEMPLATE.format(
        chinese_prompt=prompt_cn
    )
    
    from langchain_core.messages import HumanMessage
    
    response = agent.llm.invoke([HumanMessage(content=prompt_input)])
    prompt_en = response.content.strip()
    
    # 记录中文版本
    state.current_prompt_cn = prompt_cn
    state.current_prompt = prompt_en
    
    return {
        "success": True,
        "prompt_en": prompt_en,
        "original_cn": prompt_cn,
    }


# ============================================================================
# 图像生成工具
# ============================================================================

@tool
def text_to_image(
    prompt: str,
    use_character_reference: bool = True,
    size: str = "2K",
    aspect_ratio: str = "16:9"
) -> Dict[str, Any]:
    """
    文生图 - 根据提示词生成新图像。
    
    适用场景：
    - 镜头还没有图片
    - 需要完全重新生成
    
    如果 use_character_reference=True，会自动提取镜头中
    角色的参考图片作为 image_input，保证角色一致性。
    
    Args:
        prompt: 英文绘图提示词
        use_character_reference: 是否使用角色参考图（默认True）
        size: 图像分辨率 "2K" 或 "4K"
        aspect_ratio: 宽高比 "16:9"/"9:16"/"1:1"/"4:3"/"3:4"
        
    Returns:
        生成结果:
        - success: 是否成功
        - image_url: 生成的图片URL
        - mode: "text_to_image"
    """
    state = get_current_state()
    agent = get_agent()
    
    # 准备参考图片
    reference_images = []
    if use_character_reference:
        for char_name, image_url in state.character_reference_images.items():
            if image_url and char_name in state.characters_in_shot:
                reference_images.append(image_url)
        # Seedream 最多支持 14 张参考图
        reference_images = reference_images[:14]
    
    # 调用图像生成
    from agents.image_tools import _generate_image_core, _generate_image_edit_core, _normalize_size
    
    if reference_images:
        # 有参考图片时使用图生图模式
        result = _generate_image_edit_core(
            prompt=prompt,
            image_urls=reference_images,
            image_size=_normalize_size(size),
            aspect_ratio=aspect_ratio,
        )
    else:
        # 无参考图片时使用文生图模式
        result = _generate_image_core(
            prompt=prompt,
            image_size=_normalize_size(size),
            aspect_ratio=aspect_ratio,
        )
    
    if not result.get("success"):
        return {
            "success": False,
            "error": result.get("error", "图像生成失败"),
            "mode": "text_to_image",
        }
    
    # 获取生成的图片URL
    urls = result.get("urls", [])
    if not urls:
        return {
            "success": False,
            "error": "未获取到生成的图片",
            "mode": "text_to_image",
        }
    
    image_url = urls[0]
    
    # 创建生成记录
    record = GenerationRecord(
        record_id=str(uuid.uuid4()),
        mode=GenerationMode.TEXT_TO_IMAGE,
        prompt=prompt,
        prompt_cn=state.current_prompt_cn or "",
        reference_images=reference_images,
        image_url=image_url,
        size=size,
        aspect_ratio=aspect_ratio,
        user_request="文生图",
    )
    state.add_generation_record(record)
    
    # 更新当前图片 URL（用于 API 返回）
    state.current_image_url = image_url
    state.has_image = True
    
    return {
        "success": True,
        "image_url": image_url,
        "mode": "text_to_image",
        "used_references": len(reference_images),
        "prompt_preview": prompt[:100] + "..." if len(prompt) > 100 else prompt,
    }


@tool
def image_to_image(
    prompt: str,
    reference_image: str = "",
    size: str = "2K",
    aspect_ratio: str = "match_input_image"
) -> Dict[str, Any]:
    """
    图生图 - 基于现有图片进行修改。
    
    适用场景：
    - 镜头已有图片，需要调整
    - 用户要求"改一下"、"调整"等
    
    如果不指定 reference_image，自动使用当前镜头图片。
    优先使用本地路径（image_path），因为图片URL会过期。
    
    Args:
        prompt: 修改后的绘图提示词
        reference_image: 参考图片路径或URL（可选，默认使用当前镜头图片）
        size: 图像分辨率
        aspect_ratio: 宽高比，默认保持原图比例
        
    Returns:
        生成结果:
        - success: 是否成功
        - image_url: 生成的图片URL
        - mode: "image_to_image"
    """
    state = get_current_state()
    agent = get_agent()
    
    # 确定参考图片（优先使用本地路径，因为URL会过期）
    ref_image = reference_image
    if not ref_image:
        # 从数据库获取最新的当前图片（支持版本回滚后的更新）
        image_info = agent.context_loader.get_current_shot_image(state.shot_id)
        if image_info:
            # 优先使用本地路径
            ref_image = image_info.get("image_path") or image_info.get("image_url")
            # 同步更新会话状态
            state.current_image_url = image_info.get("image_url")
            state.current_image_path = image_info.get("image_path")
            state.has_image = True
        else:
            # 回退到会话状态中的图片（优先本地路径）
            ref_image = state.current_image_path or state.current_image_url
    
    if not ref_image:
        return {
            "success": False,
            "error": "没有可用的参考图片，请先使用 text_to_image 生成图片",
            "mode": "image_to_image",
        }
    
    # 调用图像生成（图生图模式）
    from agents.image_tools import _generate_image_edit_core, _normalize_size
    
    result = _generate_image_edit_core(
        prompt=prompt,
        image_urls=[ref_image],
        image_size=_normalize_size(size),
        aspect_ratio=aspect_ratio if aspect_ratio != "match_input_image" else None,
    )
    
    if not result.get("success"):
        return {
            "success": False,
            "error": result.get("error", "图像生成失败"),
            "mode": "image_to_image",
        }
    
    urls = result.get("urls", [])
    if not urls:
        return {
            "success": False,
            "error": "未获取到生成的图片",
            "mode": "image_to_image",
        }
    
    image_url = urls[0]
    
    # 创建生成记录
    record = GenerationRecord(
        record_id=str(uuid.uuid4()),
        mode=GenerationMode.IMAGE_TO_IMAGE,
        prompt=prompt,
        prompt_cn=state.current_prompt_cn or "",
        reference_images=[ref_image],
        image_url=image_url,
        size=size,
        aspect_ratio=aspect_ratio,
        user_request="图生图",
    )
    state.add_generation_record(record)
    
    # 更新当前图片 URL（用于 API 返回）
    state.current_image_url = image_url
    state.has_image = True
    
    return {
        "success": True,
        "image_url": image_url,
        "mode": "image_to_image",
        "reference_used": ref_image[:50] + "..." if len(ref_image) > 50 else ref_image,
        "prompt_preview": prompt[:100] + "..." if len(prompt) > 100 else prompt,
    }


@tool
def save_generated_image(
    image_url: str,
    set_as_current: bool = True
) -> Dict[str, Any]:
    """
    保存生成的图片并更新镜头记录。
    
    - 下载图片到本地存储
    - 更新数据库中镜头的 image_url 和 image_path
    - 记录到图片历史版本
    
    Args:
        image_url: 要保存的图片URL
        set_as_current: 是否设为当前镜头图片（默认True）
        
    Returns:
        保存结果:
        - success: 是否成功
        - image_path: 本地保存路径
        - version: 版本号
    """
    state = get_current_state()
    agent = get_agent()
    
    # 下载图片到本地
    import requests
    from pathlib import Path
    
    # 确定保存路径
    save_dir = Path(agent.output_dir) / "shot_images" / state.analysis_id
    save_dir.mkdir(parents=True, exist_ok=True)
    
    # 生成文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"shot_{state.shot_id}_{timestamp}.png"
    save_path = save_dir / filename
    
    try:
        # 下载图片
        response = requests.get(image_url, timeout=60)
        response.raise_for_status()
        
        with open(save_path, "wb") as f:
            f.write(response.content)
        
        image_path = str(save_path)
        
    except Exception as e:
        return {
            "success": False,
            "error": f"下载图片失败: {str(e)}",
        }
    
    # 更新数据库
    if set_as_current:
        success = agent.context_loader.update_shot_image(
            shot_id=state.shot_id,
            image_url=image_url,
            image_path=image_path,
            status="completed"
        )
        
        if success:
            # 更新状态
            state.current_image_url = image_url
            state.current_image_path = image_path
            state.has_image = True
    
    # 添加历史记录
    agent.context_loader.add_image_history(
        shot_id=state.shot_id,
        image_url=image_url,
        image_path=image_path,
        prompt=state.current_prompt or "",
        generation_params={
            "mode": state.generation_history[-1].mode.value if state.generation_history else "unknown",
            "timestamp": timestamp,
        }
    )
    
    # 保存会话
    agent.session_manager.save_session(state)
    
    return {
        "success": True,
        "image_url": image_url,
        "image_path": image_path,
        "set_as_current": set_as_current,
    }


# ============================================================================
# 工具列表
# ============================================================================

# 上下文工具
CONTEXT_TOOLS = [
    load_shot_context,
    get_character_reference_images,
    get_current_image,
]

# 提示词工具
PROMPT_TOOLS = [
    generate_image_prompt,
    refine_prompt,
    translate_prompt_to_english,
]

# 图像生成工具
IMAGE_TOOLS = [
    text_to_image,
    image_to_image,
    save_generated_image,
]

# 所有工具
IMAGE_GEN_TOOLS = CONTEXT_TOOLS + PROMPT_TOOLS + IMAGE_TOOLS


def create_agent_tools(agent: "ImageGenAgent"):
    """
    创建绑定到指定 agent 的工具列表
    
    Args:
        agent: ImageGenAgent 实例
        
    Returns:
        工具列表
    """
    set_agent(agent)
    return IMAGE_GEN_TOOLS

